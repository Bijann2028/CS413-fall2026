# LAMBDA studio API 1.0

The studio, REST API, and separate `/rpc` execution route share one origin.
Local default: `http://127.0.0.1:8010`. Public URL: see [DEPLOYMENT.md](DEPLOYMENT.md).
Current Azure origin: `https://cs413-bijan-2026-a73d.northcentralus.cloudapp.azure.com`.
The executable OpenAPI 3.1 contract is [openapi.yaml](openapi.yaml), written in
JSON syntax, which is valid YAML 1.2. [schema.json](schema.json) contains exact
input, record, envelope, and authentication JSON Schemas. Automated contract
tests validate the submitted schemas and check that routes match the application.

## Routes

| Method | Route | Access / response |
|---|---|---|
| GET | `/`, `/signin`, `/register`, `/studio/`, `/static/*` | Public studio/forms/assets |
| GET | `/api/v1/health` | Public `200 {status:"ok",version:"1.0"}` |
| GET | `/api/v1/auth/csrf` | Public origin-checked bootstrap, `200 {csrf_token}` |
| POST | `/api/v1/auth/register` | Anonymous or signed in, CSRF, `202 {message}` |
| POST | `/api/v1/auth/login` | Anonymous or signed in, CSRF, `200 {user,csrf_token}` |
| POST | `/api/v1/auth/logout` | Session + CSRF, `204` |
| GET | `/api/v1/auth/me` | Session, `200 {user:{id,username}}` |
| PUT | `/api/v1/auth/password` | Session + CSRF, `200 {user,csrf_token}` |
| GET | `/api/v1/programs` | Session, `200 {items:[Program],next_cursor}` |
| POST | `/api/v1/programs` | Session + CSRF, `201 {program}` + ETag + Location |
| GET | `/api/v1/programs/{id}` | Session, `200 {program}` + ETag |
| PUT | `/api/v1/programs/{id}` | Session + CSRF + If-Match, `200 {program}` + ETag |
| DELETE | `/api/v1/programs/{id}` | Session + CSRF + If-Match, `204` |
| GET | `/api/v1/collections` | Session, `200 {items:[Collection],next_cursor}` |
| POST | `/api/v1/collections` | Session + CSRF, `201 {collection}` + ETag + Location |
| GET | `/api/v1/collections/{id}` | Session, `200 {collection}` + ETag |
| PUT | `/api/v1/collections/{id}` | Session + CSRF + If-Match, `200 {collection}` + ETag |
| DELETE | `/api/v1/collections/{id}` | Session + CSRF + If-Match, `204` |
| POST | `/api/v1/collections/{id}/cases` | Session + CSRF + parent If-Match, `201 {collection}` |
| PUT | `/api/v1/collections/{id}/cases/{case_id}` | Session + CSRF + parent If-Match, `200 {collection}` |
| DELETE | `/api/v1/collections/{id}/cases/{case_id}` | Session + CSRF + parent If-Match, `200 {collection}` |
| POST | `/rpc` | Public, separate bounded JSON-RPC service; [full contract](Assig07/RPC.md) |

HEAD accompanies GET. OPTIONS uses Flask's method discovery and never mutates
library data. No credentialed cross-origin CORS is enabled. API calls never
redirect to HTML. All HTTP responses carry `Cache-Control: no-store`.

## Authentication and browser protocol

Credentials input is exactly `{username,password}`. Password change input is
exactly `{current_password,new_password}`. Additional fields, including owner
IDs, are rejected. User output contains only immutable account ID and display
username. Registration trims usernames and compares their ASCII lowercase
forms, permits 3–32 ASCII letters/digits/underscores/hyphens with an alphanumeric
first character. Valid duplicate registrations produce exactly the same 202
acknowledgement as new accounts. This is explained in the form's response.

Registration/change passwords: 15–256 code points after NFC normalization,
maximum 256 before normalization, printable Unicode and spaces accepted.
No character-class composition rules. See the exact documented blocklist in
[README.md](README.md). Login normalizes NFC and rejects oversized/nonprintable
input before verification. Invalid credential pairs use equivalent
`401 invalid_credentials` bodies. Unknown users incur dummy Argon2 verification.

Argon2id PHC strings contain salt and work parameters: 19,456 KiB memory,
two iterations, one lane, 32-byte hash, 16-byte salt. A successful login
rehashes outdated parameters. Malformed/non-Argon2id verifiers fail closed.

Bootstrap: nonbrowser clients send exact `Origin: <configured origin>` on
`GET /api/v1/auth/csrf`. Browsers omit Origin on same-origin GET, so the adapter
instead requires all of: exact-origin `Referer` (fetch `referrerPolicy: origin`),
`Sec-Fetch-Site: same-origin`, and `X-CSRF-Bootstrap: 1`. If Origin is supplied,
it must match even when the fallback headers match. Missing/foreign context is
403. The anonymous cookie is HttpOnly and the token appears in JSON.
Anonymous contexts last ten minutes. Session bootstrap returns the existing
session token so another tab does not invalidate the first tab's token.

Every unsafe REST/auth request sends **`X-CSRF-Token: <token>`**, without a
prefix, plus the exact Origin header. Server comparison is constant-time.
Login and password change create fresh session-bound tokens and invalidate
the previous context. `/auth/me` never returns a token. The token exists only
in the adapter's memory; passwords exist only in the form/request while needed.
Browser JavaScript never reads session identifiers or places them in storage.

HTTPS cookies: `__Host-studio` and anonymous `__Host-studio-csrf`, with
`Secure; HttpOnly; SameSite=Lax; Path=/`, no Domain. Loopback HTTP uses
`studio_local`/`studio_local_csrf`, without Secure. Public HTTP configuration
is rejected at startup. The server stores only SHA-256 verifiers of 256-bit
opaque session/context IDs. This fast hash applies to random tokens, never
passwords. Sessions expire after 30 minutes idle or 12 hours absolute. Logout
removes the server record. Password change removes all that user's sessions
and rotates the current one. Sessions and CSRF contexts end on restart.

Throttle: registration, login, and password change each permit at most 10
attempts per account key and 40 per network key in a rolling 60-second window.
Attempts, including successes, count. Rejected attempts do not extend the
window. Thus an attacker cannot create a permanent lockout. Authentication
state is bounded (2,000 sessions/anonymous contexts and 10,000 throttle keys).
On Azure, nginx overwrites the loopback-trusted CF-Connecting-IP header with
its observed client address, so clients cannot supply their own network key.
429 includes `Retry-After: 60`. This single-process policy resets on restart.

## Records and invariants

Program input: `{name,source,description?}`. Collection input:
`{name,description?}`. Case input: `{name,source,expected,description?}`.
Expected is exactly `{kind:"value",value:string}` or
`{kind:"error",category:"syntax"|"type"}`. CRUD never parses or executes source.

Program output adds `{id,created_at,updated_at,revision}` and always includes
description. Collection output adds those metadata fields and ordered `cases`.
Case output adds its ID and always includes description. All IDs are 32
lowercase hex characters. Timestamps are UTC ISO-8601 ending in Z. The
immutable owner ID remains in the database, not the record representation.

Names are trimmed, case-sensitive, nonblank and at most 120 characters.
Description defaults to empty and is at most 2,000 characters. Source is
nonblank, at most 65,536 UTF-8 bytes. Expected value may be empty and is also
limited to 65,536 bytes. Bodies are at most 262,144 bytes, valid UTF-8 JSON,
with no duplicate keys or nonfinite numbers. Unknown/repeated query parameters
are rejected. GET/HEAD/DELETE REST requests accept no body.

Capacity is **per account**: 1,000 live programs + collections + cases combined,
100 cases per collection. Name uniqueness is per account/resource kind, or
within the parent collection for cases. Case replacement keeps its ID/order.
Case deletion removes one entry; new cases append. Deleting a collection
atomically removes its embedded cases. Account deletion is not implemented.

Creation revision is 1. PUT and every case mutation advance the parent
revision and updated_at exactly once. GET/create/update return a strong ETag
such as `"2"`. Subsequent PUT/DELETE/case requests require that exact parent
ETag in If-Match. Even a same-content accepted PUT advances revision.
Missing If-Match is 428, malformed is 400, stale is 409 with current_revision.
Failed operations leave the prior state untouched.

List order is `(created_at,id)`, with `limit=1..100` (default 50). First-page
requests capture immutable representations excluding future additions and
preserving deleted/changed snapshot records. Opaque cursors bind account,
resource kind, page size, and snapshot. Replay returns identical pages/tokens.
Continuation limit may be omitted or must match the first page. Cursors last
ten minutes and end on restart. At most 2,000 continuation tokens and 32 MiB
of serialized snapshots are retained globally. New snapshots that exceed
either bound return 429, preserving existing unexpired cursors.

Ownership filtering precedes record precondition checks: another account's
well-formed ID returns the same 404 body as an unknown ID. Its cursor returns
400 without revealing the snapshot. Lists contain only the session owner's
records. Every SQL operation uses parameters. SQLite FULL/WAL transactions
commit before success, with rollback on precommit failure.

## Errors

Envelope: `{"error":{"code":"authentication_required","message":"Sign in to continue."}}`.
Revision conflicts additionally include `current_revision`. Statuses:

| HTTP | Codes / meaning |
|---|---|
| 400 | invalid_request, invalid_host; malformed fields/query/JSON/ETag |
| 401 | authentication_required; missing/invalid/expired/revoked cookie; invalid_credentials for credential failure |
| 403 | csrf_failed or origin_failed |
| 404 | record_not_found; unknown or other-account record |
| 409 | duplicate_name, revision_conflict, capacity_limit |
| 413 | invalid_request; body too large |
| 415 | invalid_request; media type |
| 428 | precondition_required |
| 429 | rate_limited or snapshot_limit |
| 500 | internal_error; no internals, paths, or secrets |

Authentication precedes CSRF on protected routes, so a missing session yields
401. Public login/register require CSRF before credential processing. No CORS
permission accompanies foreign-origin requests. No stack traces or secret
values are logged by application error handlers.

## Example exchanges (all credentials and tokens are placeholders)

```http
GET /api/v1/auth/csrf
Origin: https://studio.example

HTTP/1.1 200 OK
Set-Cookie: __Host-studio-csrf=<anonymous-context>; Secure; HttpOnly; SameSite=Lax; Path=/
{"csrf_token":"<anonymous-token>"}

POST /api/v1/auth/register
Origin: https://studio.example
Cookie: __Host-studio-csrf=<anonymous-context>
X-CSRF-Token: <anonymous-token>
Content-Type: application/json
{"username":"student","password":"<unique-password>"}

HTTP/1.1 202 Accepted
{"message":"Registration processed. Try signing in; if unsuccessful, choose another username."}

POST /api/v1/auth/login
Origin: https://studio.example
Cookie: __Host-studio-csrf=<anonymous-context>
X-CSRF-Token: <anonymous-token>
Content-Type: application/json
{"username":"student","password":"<unique-password>"}

HTTP/1.1 200 OK
Set-Cookie: __Host-studio=<session>; Secure; HttpOnly; SameSite=Lax; Path=/
{"user":{"id":"<account-id>","username":"student"},"csrf_token":"<session-token>"}

POST /api/v1/programs
Origin: https://studio.example
Cookie: __Host-studio=<session>
X-CSRF-Token: <session-token>
Content-Type: application/json
{"name":"Arithmetic","source":"1 + 2"}

HTTP/1.1 201 Created
ETag: "1"
Location: /api/v1/programs/<program-id>
{"program":{"id":"<program-id>","name":"Arithmetic","source":"1 + 2","description":"","revision":1,"created_at":"<UTC>","updated_at":"<UTC>"}}
```

Missing/expired cookie on GET programs: `401` with the envelope above. A valid
cookie with a missing/wrong CSRF token on POST programs returns
`403 {"error":{"code":"csrf_failed","message":"Refresh the sign-in context and retry."}}`.
A different signed-in account GETting that program returns
`404 {"error":{"code":"record_not_found","message":"Record or route not found."}}`.
After an accepted PUT advances revision to 2, another PUT with `If-Match: "1"`
returns `409 {"error":{"code":"revision_conflict","message":"Reload the current record before changing it.","current_revision":2}}`.

Complete JSON-RPC method schemas, examples, and limits are in
[Assig07/RPC.md](Assig07/RPC.md). That public service cannot read account or library data.
