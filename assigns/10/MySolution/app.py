"""HTTP routing and error translation; business rules live in database.py."""
import json
import math
import os
import time
from pathlib import Path
from urllib.parse import urlsplit
from threading import BoundedSemaphore

from flask import Flask, jsonify, request, g
from werkzeug.exceptions import HTTPException

from .database import Database
from .errors import ApiError, invalid
from .validation import BODY_BYTES, query
from .auth import Auth
from .storage import SQLiteStore
from .Assig07.rpc import dispatch
from .Assig07.service import LanguageService


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def reject_constant(value):
    raise ValueError("nonfinite JSON number")


def finite_float(value):
    result = float(value)
    if not math.isfinite(result):
        raise ValueError('nonfinite JSON number')
    return result


def read_body():
    if request.mimetype != "application/json":
        raise ApiError(415, "invalid_request", "Content-Type must be application/json.")
    try:
        return json.loads(request.get_data().decode("utf-8"), object_pairs_hook=unique_object,
                          parse_constant=reject_constant, parse_float=finite_float)
    except (ValueError, UnicodeError, RecursionError):
        invalid("Body must be valid UTF-8 JSON without duplicate keys or nonfinite numbers.")


def record_response(kind, record, status=200):
    response = jsonify({"program" if kind == "programs" else "collection": record})
    response.status_code = status
    response.headers["ETag"] = f'"{record["revision"]}"'
    if status == 201 and request.path.endswith(("/programs", "/collections")):
        response.headers["Location"] = f'/api/v1/{kind}/{record["id"]}'
    return response


def create_app(config=None):
    app = Flask(__name__, static_url_path="/static")
    app.config["MAX_CONTENT_LENGTH"] = BODY_BYTES
    app.config.update(ORIGIN=os.environ.get('STUDIO_ORIGIN', 'http://127.0.0.1:8010'),
                      DATABASE=os.environ.get('STUDIO_DATABASE', str(Path.home() / '.lambda-studio/library.sqlite')),
                      IDLE_SECONDS=1800, ABSOLUTE_SECONDS=43200)
    if config:
        app.config.update(config)
    origin = app.config['ORIGIN']
    parsed = urlsplit(origin)
    secure = parsed.scheme == 'https'
    if (parsed.scheme not in ('http', 'https') or not parsed.hostname or parsed.username
            or parsed.path or parsed.query or parsed.fragment
            or (not secure and parsed.hostname not in ('localhost', '127.0.0.1', '::1'))):
        raise ValueError('ORIGIN must be an exact HTTPS origin, or loopback HTTP origin.')
    cookie = '__Host-studio' if secure else 'studio_local'
    anon_cookie = '__Host-studio-csrf' if secure else 'studio_local_csrf'
    root = SQLiteStore(app.config['DATABASE'])
    auth = Auth(root, clock=app.config.get('CLOCK', time.time),
                idle=app.config['IDLE_SECONDS'], absolute=app.config['ABSOLUTE_SECONDS'])
    app.extensions.update(store=root, auth=auth, cookie_name=cookie, anon_cookie=anon_cookie)
    rpc_slots = BoundedSemaphore(2)

    def set_cookie(response, name, value, max_age):
        response.set_cookie(name, value, max_age=max_age, secure=secure,
                            httponly=True, samesite='Lax', path='/')

    def check_origin(bootstrap=False):
        supplied = request.headers.get('Origin')
        # Browsers omit Origin on same-origin GET. Require an exact-origin
        # Referer AND Fetch Metadata AND a custom header on that one bootstrap.
        referer = urlsplit(request.headers.get('Referer', ''))
        browser_get = (bootstrap and supplied is None
                       and f'{referer.scheme}://{referer.netloc}' == origin
                       and request.headers.get('Sec-Fetch-Site') == 'same-origin'
                       and request.headers.get('X-CSRF-Bootstrap') == '1')
        if supplied != origin and not browser_get:
            raise ApiError(403, 'origin_failed', 'Request origin is not allowed.')

    def network():
        # Only honor the client header from a trusted loopback proxy. Both the
        # local Cloudflare tunnel and Azure nginx must overwrite this header.
        if secure and request.remote_addr in ('127.0.0.1', '::1'):
            return request.headers.get('CF-Connecting-IP', request.remote_addr)[:128]
        return request.remote_addr or 'unknown'

    @app.before_request
    def request_rules():
        if request.host != parsed.netloc and not app.testing:
            raise ApiError(400, 'invalid_host', 'Host is not configured for this application.')
        if request.path.startswith("/api/"):
            public = {'/api/v1/health', '/api/v1/auth/csrf', '/api/v1/auth/register', '/api/v1/auth/login'}
            if request.path not in public:
                g.identity = auth.session(request.cookies.get(cookie))['user']
                g.db = Database(root.scoped(g.identity['id']),
                                max_records=app.config.get('MAX_RECORDS', 1000),
                                max_cases=app.config.get('MAX_CASES', 100))
            if request.method not in ('GET', 'HEAD', 'OPTIONS'):
                check_origin()
                auth.csrf(request.cookies.get(cookie), request.cookies.get(anon_cookie),
                          request.headers.get('X-CSRF-Token'))
            if request.content_length is not None and request.content_length > BODY_BYTES:
                raise ApiError(413, "invalid_request", "HTTP body exceeds 262144 bytes.")
            if request.method in ("GET", "HEAD", "DELETE") and request.get_data():
                invalid("This method accepts no request body.")

    @app.after_request
    def no_cache(response):
        response.headers["Cache-Control"] = "no-store"
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['Referrer-Policy'] = 'no-referrer'
        response.headers['Content-Security-Policy'] = "default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
        if secure:
            response.headers['Strict-Transport-Security'] = 'max-age=31536000'
        if response.status_code == 429:
            response.headers['Retry-After'] = '60'
        return response

    @app.errorhandler(ApiError)
    def api_error(error):
        return jsonify(error.body), error.status

    @app.errorhandler(HTTPException)
    def http_error(error):
        code = "record_not_found" if error.code == 404 else "invalid_request"
        if error.code >= 500:
            code = "internal_error"
        response = jsonify({"error": {"code": code, "message": error.name}})
        response.status_code = error.code
        if error.code == 405:
            response.headers["Allow"] = ", ".join(error.valid_methods or [])
        return response

    @app.errorhandler(Exception)
    def unexpected(error):
        app.logger.error("Request failed internally")
        return jsonify({"error": {"code": "internal_error", "message": "Internal server error."}}), 500

    @app.get("/")
    @app.get('/signin')
    @app.get('/register')
    @app.get('/studio/')
    def studio():
        return app.send_static_file("index.html")

    @app.get('/api/v1/auth/csrf')
    def csrf_bootstrap():
        query(request.args, False)
        check_origin(bootstrap=True)
        anonymous, token = auth.bootstrap(request.cookies.get(cookie), request.cookies.get(anon_cookie))
        response = jsonify(csrf_token=token)
        if anonymous:
            set_cookie(response, anon_cookie, anonymous, 600)
        return response

    @app.post('/api/v1/auth/register')
    def register():
        query(request.args, False)
        return jsonify(auth.register(read_body(), network())), 202

    @app.post('/api/v1/auth/login')
    def login():
        query(request.args, False)
        user, raw, token = auth.login(read_body(), network(), request.cookies.get(cookie), request.cookies.get(anon_cookie))
        response = jsonify(user=user, csrf_token=token)
        set_cookie(response, cookie, raw, auth.absolute)
        response.delete_cookie(anon_cookie, path='/', secure=secure, httponly=True, samesite='Lax')
        return response

    @app.post('/api/v1/auth/logout')
    def logout():
        query(request.args, False)
        auth.logout(request.cookies.get(cookie))
        response = app.response_class(status=204)
        response.delete_cookie(cookie, path='/', secure=secure, httponly=True, samesite='Lax')
        return response

    @app.get('/api/v1/auth/me')
    def me():
        query(request.args, False)
        return jsonify(user=g.identity)

    @app.put('/api/v1/auth/password')
    def change_password():
        query(request.args, False)
        raw, token = auth.change(request.cookies.get(cookie), read_body(), network())
        response = jsonify(user=g.identity, csrf_token=token)
        set_cookie(response, cookie, raw, auth.absolute)
        return response

    class BoundedLanguage(LanguageService):
        def call(self, method, params):
            # Bound parsing, checking, compiling AND interpreting in killable workers.
            from .Assig07.service import validate_params, METHODS
            from .Assig07.errors import RpcError
            if method not in METHODS:
                raise RpcError(-32601, 'Method not found')
            validate_params(method, params, self.max_source_bytes)
            if method == 'service.health':
                return {'status': 'ok', 'version': '1.0'}
            from .Assig07.worker import run_operation
            return run_operation(method, params, self.timeout_seconds)

    @app.post('/rpc')
    def rpc():
        if request.mimetype != 'application/json':
            raise ApiError(415, 'invalid_request', 'Content-Type must be application/json.')
        # Public execution endpoint has no reference to account or library objects.
        auth.throttle('rpc', network(), network())
        try:
            payload = read_body()
        except ApiError:
            from .Assig07.rpc import error_response
            from .Assig07.errors import RpcError
            return jsonify(error_response(None, RpcError(-32700, 'Parse error')))
        if isinstance(payload, list) and len(payload) > 10:
            raise ApiError(413, 'invalid_request', 'RPC batches are limited to ten calls.')
        if not rpc_slots.acquire(blocking=False):
            raise ApiError(429, 'rate_limited', 'Language workers are busy. Retry later.')
        try:
            response = dispatch(payload, BoundedLanguage(timeout_seconds=3))
            return ('', 204) if response is None else jsonify(response)
        finally:
            rpc_slots.release()

    @app.get("/api/v1/health")
    def health():
        query(request.args, False)
        return jsonify(status="ok", version="1.0")

    def resource_list(kind):
        db = g.db
        limit, cursor = query(request.args, request.method in ("GET", "HEAD"))
        if request.method in ("GET", "HEAD"):
            return jsonify(db.list(kind, limit, cursor))
        return record_response(kind, db.create(kind, read_body()), 201)

    def resource_record(kind, record_id):
        db = g.db
        query(request.args, False)
        if request.method in ("GET", "HEAD"):
            return record_response(kind, db.get(kind, record_id))
        match = request.headers.get("If-Match")
        if request.method == "DELETE":
            db.delete(kind, record_id, match)
            return "", 204
        return record_response(kind, db.update(kind, record_id, read_body(), match))

    for kind in ("programs", "collections"):
        # Bind kind in the default parameter, avoiding closure late binding.
        app.add_url_rule(f"/api/v1/{kind}", f"{kind}_list",
                         lambda kind=kind: resource_list(kind), methods=["GET", "POST"])
        app.add_url_rule(f"/api/v1/{kind}/<record_id>", f"{kind}_record",
                         lambda record_id, kind=kind: resource_record(kind, record_id),
                         methods=["GET", "PUT", "DELETE"])

    def cases(collection_id, case_id=None):
        db = g.db
        query(request.args, False)
        body = None if request.method == "DELETE" else read_body()
        record = db.mutate_case(collection_id, case_id, request.method, body,
                                request.headers.get("If-Match"))
        return record_response("collections", record, 201 if request.method == "POST" else 200)

    app.add_url_rule("/api/v1/collections/<collection_id>/cases", "case_add", cases, methods=["POST"])
    app.add_url_rule("/api/v1/collections/<collection_id>/cases/<case_id>", "case_change", cases,
                     methods=["PUT", "DELETE"])
    return app
