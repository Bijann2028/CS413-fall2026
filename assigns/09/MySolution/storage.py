"""Replaceable transactional mapping interface and its in-memory backend."""
from contextlib import AbstractContextManager
from copy import deepcopy
from threading import RLock
from typing import Protocol
from uuid import uuid4

from .errors import invalid


class Store(Protocol):
    """Mappings may only be accessed inside transaction(); return values are copies.

    A replacement backend must provide serializable transactions and the same
    process-lifetime snapshot semantics. Business rules live in Database.
    """
    def transaction(self) -> AbstractContextManager: ...
    def table(self, kind: str) -> dict: ...
    def page(self, kind: str, limit: int | None, cursor: str | None) -> dict: ...


class MemoryStore:
    def __init__(self):
        self._lock = RLock()
        self._tables = {"programs": {}, "collections": {}}
        self._cursors = {}

    def transaction(self):
        return self._lock

    def table(self, kind):
        return self._tables[kind]

    def page(self, kind, limit, cursor):
        with self.transaction():
            if cursor is None:
                size = 50 if limit is None else limit
                snapshot = deepcopy(sorted(self.table(kind).values(),
                                           key=lambda item: (item["created_at"], item["id"])))
                offset = 0
            else:
                saved = self._cursors.get(cursor)
                if saved is None or saved[0] != kind:
                    invalid("Unknown cursor or cursor belongs to another resource kind.")
                _, snapshot, offset, size, next_token = saved
                if limit is not None and limit != size:
                    invalid("Continuation limit must match the first page.")
                return {"items": deepcopy(snapshot[offset:offset + size]), "next_cursor": next_token}

            # Install the entire immutable chain once; replay returns the same
            # continuation token and representation, with no new allocations.
            positions = list(range(size, len(snapshot), size))
            tokens = [uuid4().hex for _ in positions]
            for index, position in enumerate(positions):
                next_token = tokens[index + 1] if index + 1 < len(tokens) else None
                self._cursors[tokens[index]] = (kind, snapshot, position, size, next_token)
            return {"items": deepcopy(snapshot[:size]), "next_cursor": tokens[0] if tokens else None}
