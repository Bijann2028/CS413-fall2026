# LAMBDA-studio database API 1.0

This contract was written before the HTTP routes. Transport is local HTTP,
base URL `http://127.0.0.1:8009/api/v1`. JSON bodies and responses use
`application/json` (UTF-8); the only empty success is a 204 deletion.
`schema.json` contains JSON Schema Draft 2020-12 definitions for every
request and response body. Schema names below refer to its `$defs`.

## Routes and body schemas

| Method | Path after /api/v1 | Request schema | Success schema / status |
| --- | --- | --- | --- |
| GET | /health | none | Health / 200 |
| POST | /programs | ProgramInput | ProgramEnvelope / 201 |
| GET | /programs | none | ProgramPage / 200 |
| GET | /programs/{id} | none | ProgramEnvelope / 200 |
| PUT | /programs/{id} | ProgramInput | ProgramEnvelope / 200 |
| DELETE | /programs/{id} | none | no body / 204 |
| POST | /collections | CollectionInput | CollectionEnvelope / 201 |
| GET | /collections | none | CollectionPage / 200 |
| GET | /collections/{id} | none | CollectionEnvelope / 200 |
| PUT | /collections/{id} | CollectionInput | CollectionEnvelope / 200 |
| DELETE | /collections/{id} | none | no body / 204 |
| POST | /collections/{id}/cases | CaseInput | CollectionEnvelope / 201 |
| PUT | /collections/{id}/cases/{case_id} | CaseInput | CollectionEnvelope / 200 |
| DELETE | /collections/{id}/cases/{case_id} | none | CollectionEnvelope / 200 |

All errors use ErrorEnvelope. GET/HEAD and DELETE accept no body; unknown,
repeated, or misplaced query parameters are invalid. HEAD follows GET headers
without a body; OPTIONS is supplied by Flask. Unsupported methods return 405.

## Records and validation

Program fields: `id`, `name`, `source`, `description`, `created_at`,
`updated_at`, `revision`. Collection fields: `id`, `name`, `description`,
`created_at`, `updated_at`, `revision`, `cases`. Case fields: `id`, `name`,
`source`, `expected`, `description`. All representations are complete;
collection pages include ordered full cases. IDs are service-generated UUID
hex strings (32 lowercase hex characters), opaque to clients. A malformed
ID returns 400; a well-formed unknown ID returns 404. Timestamps are UTC ISO
8601 strings ending in `Z`. Revisions are positive integers starting at 1.

Input shapes omit IDs, times, and revisions and reject every unknown field.
Name is a nonblank Unicode string, trimmed on storage, with case-sensitive
uniqueness among programs, among collections, and within a collection's cases.
Names in separate scopes can match. Source is a nonblank string, stored
unchanged. Description is an optional string defaulting to empty; PUT replaces
all client fields, so omitting description resets it. Source and expected
values remain opaque data; the database never executes or checks LAMBDA.

Expected is exactly one of:

```json
{"kind":"value","value":"720"}
{"kind":"error","category":"syntax"}
{"kind":"error","category":"type"}
```

No extra expected fields are allowed. Values compare exactly to successful
LAMBDA3 formatted values; syntax/type match RPC -32010/-32011 respectively.
Timeouts, transport errors, and internal errors never match expected errors.

| Limit | Value | Failure |
| --- | ---: | --- |
| HTTP request body | 262144 bytes | 413 invalid_request |
| Trimmed name | 120 Unicode characters | 400 invalid_request |
| Source | 65536 UTF-8 bytes | 400 invalid_request |
| Description | 2000 Unicode characters | 400 invalid_request |
| Expected formatted value | 65536 UTF-8 bytes (empty allowed) | 400 invalid_request |
| Page size | default 50; range 1-100 | 400 invalid_request |
| Cases per collection | 100 | 409 capacity_limit |
| Total live records (programs + collections + cases) | 1000 | 409 capacity_limit |

Strings must be encodable as UTF-8. JSON must be strict: duplicate keys,
nonfinite numbers, malformed text, and non-object input bodies are rejected.

## Revisions, atomicity, and deletion

Every single-record response (including creates and case mutations) carries
the strong ETag `"<revision>"`. PUT and DELETE on records, and all case
mutations, require that exact parent ETag in `If-Match`. Only one quoted
positive decimal is accepted (no wildcard, weak tag, or tag list).
Missing parent or case is checked before the precondition, returning 404;
existing records with no header return 428 precondition_required. Malformed
headers return 400. Stale tags return 409 revision_conflict and
`current_revision`; no state changes. Successful updates, even unchanged PUTs,
increment exactly once. Case changes increment their collection once. Creation
and update times are server-owned; creation time is preserved on update.

A store transaction lock covers lookup, precondition, business validation,
and replacement, so concurrent same-revision mutations have one winner. Failed
operations have no partial effect. Readers obtain copies while holding the
same lock. Collection deletion removes its cases. Program deletion cannot
alter any case: cases contain independent source snapshots.

## Snapshot pagination and process lifetime

GET lists accept only `limit` and `cursor`. Ordering is `(created_at, id)`.
The first page deep-copies all matching representations while holding the
store lock. Each opaque, randomly generated cursor identifies the entity kind,
that immutable snapshot, the next offset, and the original page size, in
process memory. Subsequent pages never read live records. Later additions are
excluded; updated or deleted records retain their captured contents. Cursor
replay returns the same page. Omit limit on continuation or repeat the original
limit; a changed limit, unknown token, or token for another kind returns 400.
An empty or final page has `next_cursor: null`. Tokens and snapshots remain
valid for the entire process lifetime, including replay, and are discarded on
restart. This educational single-user implementation does not evict snapshots;
repeated fresh list requests can therefore increase process memory usage.

All records, snapshots, and tokens exist only in memory. Reloading the browser
retains saved data while the process lives. Stopping/restarting the database
clears everything. No files, database, or browser storage hold live records.

## Errors

| Status | Stable error code | Meaning |
| --- | --- | --- |
| 400 | invalid_request | Bad JSON, fields, ID, header, query, or field size |
| 404 | record_not_found | Missing record, case, or route |
| 405 | invalid_request | Known route, unsupported method (Allow header included) |
| 409 | duplicate_name | Trimmed name already exists in scope |
| 409 | revision_conflict | Stale If-Match; includes current_revision |
| 409 | capacity_limit | Case or live-record capacity exhausted |
| 413 | invalid_request | HTTP body too large |
| 415 | invalid_request | Body-bearing route requires application/json |
| 428 | precondition_required | Required If-Match absent |
| 500 | internal_error | Unexpected failure; internal details withheld |

## Request / response examples

Examples use illustrative server-issued IDs; clients retain actual IDs and ETags.
POST `/programs`, body `{"name":" Factorial ","source":"720"}` gives 201,
ETag `"1"`, and:

```json
{"program":{"id":"0123456789abcdef0123456789abcdef","name":"Factorial","source":"720","description":"","created_at":"2026-11-30T12:00:00.000000Z","updated_at":"2026-11-30T12:00:00.000000Z","revision":1}}
```

GET `/programs?limit=1` gives 200:

```json
{"items":[{"id":"0123456789abcdef0123456789abcdef","name":"Factorial","source":"720","description":"","created_at":"2026-11-30T12:00:00.000000Z","updated_at":"2026-11-30T12:00:00.000000Z","revision":1}],"next_cursor":null}
```

GET `/programs/0123456789abcdef0123456789abcdef` gives the same program envelope
and ETag `"1"`. PUT that URL with `If-Match: "1"` and
`{"name":"Factorial","source":"721","description":"edited"}` gives 200,
ETag `"2"`, and the full envelope with changed fields, revision 2, the same
creation time, and a new update time:

```json
{"program":{"id":"0123456789abcdef0123456789abcdef","name":"Factorial","source":"721","description":"edited","created_at":"2026-11-30T12:00:00.000000Z","updated_at":"2026-11-30T12:01:00.000000Z","revision":2}}
```

Repeating with `If-Match: "1"` gives HTTP 409:

```json
{"error":{"code":"revision_conflict","message":"Reload the current record before changing it.","current_revision":2}}
```

DELETE that URL with `If-Match: "2"` gives 204 with no body. Subsequent GET
gives 404. GET `/programs?limit=0` gives 400:

```json
{"error":{"code":"invalid_request","message":"limit must be an integer from 1 to 100."}}
```

POST `/collections` with `{"name":"Smoke tests"}` gives a complete collection
envelope with empty `cases`, revision 1 and ETag `"1"`. POST
`/collections/{id}/cases` with that ETag and
`{"name":"Value","source":"720","expected":{"kind":"value","value":"720"}}`
returns its full collection, now revision 2 with one generated case ID. Case
PUT replaces that case's fields without changing its ID or position; case
DELETE removes it and returns the full collection with its next revision.
