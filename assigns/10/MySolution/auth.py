"""Password, server session, anonymous CSRF, and throttle policy, without HTTP."""
from collections import defaultdict, deque
from datetime import datetime, timezone
import hashlib
import hmac
import re
import secrets
import sqlite3
from threading import RLock
import time
import unicodedata
from uuid import uuid4

from argon2 import PasswordHasher, Type
from argon2.exceptions import VerificationError, InvalidHashError
from .errors import ApiError, invalid

HASHER = PasswordHasher(time_cost=2, memory_cost=19456, parallelism=1, type=Type.ID)
BLOCKLIST = {'passwordpassword', '123456789012345', 'qwertyuiopasdfgh',
             'correct horse battery staple', 'lambda-studio-password', 'cs413fall2026password'}


def digest(raw):
    return hashlib.sha256(raw.encode('utf-8')).hexdigest()


def username(value):
    if not isinstance(value, str):
        invalid('Username must be a string.')
    value = value.strip()
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{2,31}', value):
        invalid('Username needs 3–32 ASCII letters, digits, underscores or hyphens; start with a letter or digit.')
    return value, value.lower()


def password(value, *, policy=False, handle=''):
    if not isinstance(value, str) or len(value) > 256:
        invalid('Password must be a string of at most 256 Unicode code points.')
    value = unicodedata.normalize('NFC', value)
    if len(value) > 256 or any(unicodedata.category(c) in ('Cc', 'Cs') for c in value):
        invalid('Password must contain printable Unicode characters.')
    if policy:
        if len(value) < 15:
            invalid('Use at least 15 Unicode characters after NFC normalization.')
        if value.casefold() in BLOCKLIST or value.casefold() == handle.casefold():
            invalid('That password is common or related to this application. Choose a different passphrase.')
    return value


def required():
    raise ApiError(401, 'authentication_required', 'Sign in to continue.')


class Auth:
    def __init__(self, store, *, clock=time.time, idle=1800, absolute=43200):
        self.store, self.clock = store, clock
        self.idle, self.absolute = idle, absolute
        self.sessions, self.anonymous = {}, {}
        self.attempts = defaultdict(deque)
        self.lock = RLock()
        self.dummy = HASHER.hash(secrets.token_urlsafe(32))

    def _prune(self):
        now = self.clock()
        self.sessions = {k: v for k, v in self.sessions.items()
                         if now-v['last'] < self.idle and now < v['expires']}
        self.anonymous = {k: v for k, v in self.anonymous.items() if v['expires'] > now}
        for key in list(self.attempts):
            while self.attempts[key] and now-self.attempts[key][0] >= 60:
                self.attempts[key].popleft()
            if not self.attempts[key]:
                del self.attempts[key]

    def throttle(self, operation, key, network):
        with self.lock:
            self._prune()
            keys = [(operation, 'account', key), (operation, 'network', network)]
            for item, maximum in zip(keys, (10, 40)):
                if len(self.attempts[item]) >= maximum:
                    raise ApiError(429, 'rate_limited', 'Too many attempts. Retry after 60 seconds.')
            if len(self.attempts) > 10000:
                raise ApiError(429, 'rate_limited', 'Authentication is busy. Retry after 60 seconds.')
            for item in keys:
                self.attempts[item].append(self.clock())

    def session(self, raw, *, touch=True):
        with self.lock:
            self._prune()
            if not isinstance(raw, str) or len(raw) > 128:
                required()
            found = self.sessions.get(digest(raw))
            if not found:
                required()
            if touch:
                found['last'] = self.clock()
            return dict(found)

    def bootstrap(self, raw_session, raw_anon):
        with self.lock:
            self._prune()
            if raw_session and digest(raw_session) in self.sessions:
                session = self.sessions[digest(raw_session)]
                return None, session['csrf']
            if raw_anon:
                self.anonymous.pop(digest(raw_anon), None)
            if len(self.anonymous) >= 2000:
                raise ApiError(429, 'rate_limited', 'Too many anonymous contexts. Retry later.')
            raw, token = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
            self.anonymous[digest(raw)] = {'csrf': token, 'expires': self.clock()+600}
            return raw, token

    def csrf(self, raw_session, raw_anon, token):
        with self.lock:
            self._prune()
            context = self.sessions.get(digest(raw_session)) if raw_session else None
            if context is None and raw_anon:
                context = self.anonymous.get(digest(raw_anon))
            if not context or not isinstance(token, str) or not hmac.compare_digest(context['csrf'], token):
                raise ApiError(403, 'csrf_failed', 'Refresh the sign-in context and retry.')

    def register(self, body, network):
        self.fields(body, {'username', 'password'})
        display, key = username(body['username'])
        self.throttle('register', key, network)
        secret = password(body['password'], policy=True, handle=key)
        verifier = HASHER.hash(secret)  # Also hash duplicate registrations, avoiding a cheap existence branch.
        with self.lock, self.store.connect() as conn:
            try:
                conn.execute('INSERT INTO accounts VALUES(?,?,?,?,?)',
                             (uuid4().hex, display, key, verifier, datetime.now(timezone.utc).isoformat()))
            except sqlite3.IntegrityError:
                pass
        return {'message': 'Registration processed. Try signing in; if unsuccessful, choose another username.'}

    @staticmethod
    def fields(body, expected):
        if not isinstance(body, dict) or set(body) != expected:
            invalid('Body must contain exactly: ' + ', '.join(sorted(expected)))

    def _verify(self, verifier, secret):
        if not isinstance(verifier, str) or not verifier.startswith('$argon2id$'):
            return False
        try:
            return HASHER.verify(verifier, secret)
        except (VerificationError, InvalidHashError, TypeError):
            return False

    def _new_session(self, user):
        self._prune()
        if len(self.sessions) >= 2000:
            raise ApiError(429, 'rate_limited', 'Too many active sessions. Retry later.')
        raw, csrf = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        now = self.clock()
        self.sessions[digest(raw)] = dict(user=user, created=now, last=now,
                                        expires=now+self.absolute, csrf=csrf, revoked=False)
        return raw, csrf

    def login(self, body, network, old=None, anonymous=None):
        self.fields(body, {'username', 'password'})
        # Unknown and malformed handles share the credential failure envelope.
        key = body['username'].strip().lower() if isinstance(body['username'], str) else ''
        self.throttle('login', key[:256], network)
        secret = password(body['password'])
        with self.lock, self.store.connect() as conn:
            row = conn.execute('SELECT * FROM accounts WHERE username_key=?', (key,)).fetchone()
            valid = self._verify(row['verifier'] if row else self.dummy, secret)
            if not row or not valid:
                raise ApiError(401, 'invalid_credentials', 'Username or password is incorrect.')
            if HASHER.check_needs_rehash(row['verifier']):
                conn.execute('UPDATE accounts SET verifier=? WHERE id=?', (HASHER.hash(secret), row['id']))
            user = {'id': row['id'], 'username': row['username']}
            raw, token = self._new_session(user)
            if old:
                self.sessions.pop(digest(old), None)
            if anonymous:
                self.anonymous.pop(digest(anonymous), None)
            return user, raw, token

    def logout(self, raw):
        with self.lock:
            self.sessions.pop(digest(raw), None)

    def change(self, raw, body, network):
        self.fields(body, {'current_password', 'new_password'})
        with self.lock:
            session = self.session(raw)
            user = session['user']
            self.throttle('password', user['id'], network)
            current = password(body['current_password'])
            new = password(body['new_password'], policy=True, handle=user['username'])
            with self.store.connect() as conn:
                row = conn.execute('SELECT verifier FROM accounts WHERE id=?', (user['id'],)).fetchone()
                if not row or not self._verify(row['verifier'], current):
                    raise ApiError(401, 'invalid_credentials', 'Username or password is incorrect.')
                conn.execute('UPDATE accounts SET verifier=? WHERE id=?', (HASHER.hash(new), user['id']))
            self.sessions = {k: v for k, v in self.sessions.items() if v['user']['id'] != user['id']}
            return self._new_session(user)
