"""SQLite aggregate storage. Each account gets a transaction-scoped mapping.

Collections embed ordered cases in one JSON aggregate, making revision and case
changes a single atomic row replacement. SQLite owns persistence, not the cache.
"""
from contextlib import contextmanager
from copy import deepcopy
import json
from pathlib import Path
import sqlite3
from threading import RLock
import time
from uuid import uuid4

from .errors import ApiError, invalid


class SQLiteStore:
    def __init__(self, path):
        self.path = str(Path(path).resolve())
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self.lock = RLock()
        self.cursors = {}
        self.fault = None  # Test-only callable at before_commit/after_commit.
        with self.connect() as conn:
            version = conn.execute('PRAGMA user_version').fetchone()[0]
            if version not in (0, 1):
                raise RuntimeError('Unsupported schema version')
            conn.executescript('''
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS accounts (
                    id TEXT PRIMARY KEY, username TEXT NOT NULL,
                    username_key TEXT NOT NULL UNIQUE, verifier TEXT NOT NULL,
                    created_at TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS records (
                    id TEXT PRIMARY KEY, owner_id TEXT NOT NULL REFERENCES accounts(id),
                    kind TEXT NOT NULL CHECK(kind IN ('programs','collections')),
                    name TEXT NOT NULL, payload TEXT NOT NULL CHECK(json_valid(payload)),
                    UNIQUE(owner_id, kind, name));
                CREATE INDEX IF NOT EXISTS records_owner ON records(owner_id,kind);
                PRAGMA user_version=1;
            ''')

    @contextmanager
    def connect(self):
        conn = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute('PRAGMA foreign_keys=ON')
        conn.execute('PRAGMA synchronous=FULL')
        try:
            yield conn
        finally:
            conn.close()

    def scoped(self, owner):
        return ScopedStore(self, owner)


class ScopedStore:
    def __init__(self, root, owner):
        self.root, self.owner = root, owner
        self.tables = None

    @contextmanager
    def transaction(self):
        with self.root.lock, self.root.connect() as conn:
            conn.execute('BEGIN IMMEDIATE')
            try:
                rows = conn.execute('SELECT kind,id,payload FROM records WHERE owner_id=?',
                                    (self.owner,)).fetchall()
                original = {row['id']: row['payload'] for row in rows}
                self.tables = {'programs': {}, 'collections': {}}
                for row in rows:
                    self.tables[row['kind']][row['id']] = json.loads(row['payload'])
                yield
                live = set()
                for kind, records in self.tables.items():
                    for record_id, record in records.items():
                        live.add(record_id)
                        payload = json.dumps(record, ensure_ascii=True, separators=(',', ':'))
                        if original.get(record_id) != payload:
                            conn.execute('''INSERT INTO records(id,owner_id,kind,name,payload)
                                VALUES(?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET
                                name=excluded.name,payload=excluded.payload
                                WHERE records.owner_id=excluded.owner_id''',
                                (record_id, self.owner, kind, record['name'], payload))
                for removed in original.keys() - live:
                    conn.execute('DELETE FROM records WHERE id=? AND owner_id=?', (removed, self.owner))
                if self.root.fault:
                    self.root.fault('before_commit')
                conn.commit()
                if self.root.fault:
                    self.root.fault('after_commit')
            except BaseException:
                conn.rollback()
                raise
            finally:
                self.tables = None

    def table(self, kind):
        if self.tables is None:
            raise RuntimeError('Mapping access outside transaction')
        return self.tables[kind]

    def page(self, kind, limit, cursor):
        with self.root.lock:
            stamp = time.monotonic()
            self.root.cursors = {k: v for k, v in self.root.cursors.items() if v[0] > stamp}
            if cursor:
                saved = self.root.cursors.get(cursor)
                if not saved or saved[1:3] != (self.owner, kind):
                    invalid('Unknown, expired, or incorrectly scoped cursor.')
                _, _, _, snapshot, offset, size, next_token = saved
                if limit is not None and limit != size:
                    invalid('Continuation limit must match the first page.')
                return {'items': deepcopy(snapshot[offset:offset+size]), 'next_cursor': next_token}
            size = 50 if limit is None else limit
            with self.transaction():
                snapshot = deepcopy(sorted(self.table(kind).values(),
                                           key=lambda r: (r['created_at'], r['id'])))
            positions = list(range(size, len(snapshot), size))
            unique = {id(value[3]): value[3] for value in self.root.cursors.values()}
            retained_bytes = sum(len(json.dumps(value).encode('utf-8')) for value in unique.values())
            new_bytes = len(json.dumps(snapshot).encode('utf-8')) if positions else 0
            # Bound snapshot memory without silently evicting valid cursors.
            if positions and (len(self.root.cursors) + len(positions) > 2000 or retained_bytes+new_bytes > 32*1024*1024):
                raise ApiError(429, 'snapshot_limit', 'Too many active snapshots. Retry in ten minutes.')
            tokens = [uuid4().hex for _ in positions]
            for i, offset in enumerate(positions):
                self.root.cursors[tokens[i]] = (stamp+600, self.owner, kind, snapshot, offset,
                                               size, tokens[i+1] if i+1 < len(tokens) else None)
            return {'items': deepcopy(snapshot[:size]), 'next_cursor': tokens[0] if tokens else None}
