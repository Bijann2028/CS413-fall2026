"""Atomic business operations; no HTTP or language execution dependencies."""
from copy import deepcopy
from datetime import datetime, timezone
from uuid import uuid4

from .errors import ApiError, missing
from .storage import MemoryStore, Store
from .validation import MAX_CASES, MAX_RECORDS, fields, identifier, precondition


def now():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")


class Database:
    def __init__(self, store: Store | None = None, *, max_records=MAX_RECORDS, max_cases=MAX_CASES):
        self.store = store if store is not None else MemoryStore()
        self.max_records = max_records
        self.max_cases = max_cases

    def _record(self, kind, record_id):
        identifier(record_id)
        record = self.store.table(kind).get(record_id)
        if record is None:
            missing()
        return record

    @staticmethod
    def _unique(records, name, excluding=None):
        if any(record["name"] == name and record["id"] != excluding for record in records):
            raise ApiError(409, "duplicate_name", "A record with that trimmed name already exists.")

    def _capacity(self):
        total = len(self.store.table("programs")) + len(self.store.table("collections"))
        total += sum(len(c["cases"]) for c in self.store.table("collections").values())
        if total >= self.max_records:
            raise ApiError(409, "capacity_limit", "Total live-record limit reached.")

    @staticmethod
    def _advance(record):
        record["revision"] += 1
        record["updated_at"] = now()

    def create(self, kind, body):
        data = fields(body, kind)
        with self.store.transaction():
            table = self.store.table(kind)
            self._unique(table.values(), data["name"])
            self._capacity()
            stamp = now()
            record = dict(data, id=uuid4().hex, created_at=stamp, updated_at=stamp, revision=1)
            if kind == "collections":
                record["cases"] = []
            table[record["id"]] = record
            return deepcopy(record)

    def get(self, kind, record_id):
        with self.store.transaction():
            return deepcopy(self._record(kind, record_id))

    def list(self, kind, limit=None, cursor=None):
        return self.store.page(kind, limit, cursor)

    def update(self, kind, record_id, body, match):
        with self.store.transaction():
            current = self._record(kind, record_id)
            precondition(match, current["revision"])
            data = fields(body, kind)
            self._unique(self.store.table(kind).values(), data["name"], record_id)
            replacement = deepcopy(current)
            replacement.update(data)
            self._advance(replacement)
            self.store.table(kind)[record_id] = replacement
            return deepcopy(replacement)

    def delete(self, kind, record_id, match):
        with self.store.transaction():
            current = self._record(kind, record_id)
            precondition(match, current["revision"])
            del self.store.table(kind)[record_id]

    def mutate_case(self, collection_id, case_id, method, body, match):
        with self.store.transaction():
            current = self._record("collections", collection_id)
            index = None
            if case_id is not None:
                identifier(case_id)
                index = next((i for i, case in enumerate(current["cases"]) if case["id"] == case_id), None)
                if index is None:
                    missing()
            precondition(match, current["revision"])
            data = None if method == "DELETE" else fields(body, "cases")
            if data is not None:
                self._unique(current["cases"], data["name"], case_id)
            if method == "POST":
                if len(current["cases"]) >= self.max_cases:
                    raise ApiError(409, "capacity_limit", "Collection case limit reached.")
                self._capacity()
            replacement = deepcopy(current)
            if method == "POST":
                replacement["cases"].append(dict(data, id=uuid4().hex))
            elif method == "PUT":
                replacement["cases"][index] = dict(data, id=case_id)
            else:
                replacement["cases"].pop(index)
            self._advance(replacement)
            self.store.table("collections")[collection_id] = replacement
            return deepcopy(replacement)
