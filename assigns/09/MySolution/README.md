# Assignment 9 — LAMBDA-studio Memory Library

A local, single-user REST service stores named programs and ordered test
collections in Python memory. A small browser studio saves/reloads programs,
edits collections and cases, handles revision conflicts, and runs saved cases
through the real Assignment 7 LAMBDA3 JSON-RPC service.

**All saved data is cleared when the database process stops.** Browser reloads
and new browser sessions retain data only while that process remains running.
There is no database file, browser storage, or automatic backup.

## Prerequisites and setup

Python 3.12+ and Flask 3.1.2. Tests additionally use jsonschema 4.23.0,
Playwright 1.55.0, Node.js 18+ (built-in test runner and fetch), and a browser.
Verified on Windows with Python 3.12.10, Flask 3.1.2, Node 24.20.0, and
Microsoft Edge 158.0.4370.45. There are no Node package dependencies.

Run every command in this README from `assigns/09/`. Retain the course
repository's `assigns/07/MySolution/` and `assigns/07/LAMBDA3/`, including
`LAMBDA3/mylib/`, for actual test execution. The database runs independently
and does not import Assignment 7. The separate language launcher reuses that
service unchanged and adds local browser CORS headers.

Create a virtual environment **outside the submission directory**:

```powershell
python -m venv .venv09
.venv09/Scripts/python -m pip install -r MySolution/requirements-test.txt
```

For server use alone, install `MySolution/requirements.txt` instead. On macOS
or Linux, substitute `.venv09/bin/python` for `.venv09/Scripts/python`.
Remove/exclude `.venv09` from any submission of the whole assignment folder.

## Start the two services

Terminal 1, database and studio:

```powershell
.venv09/Scripts/python -B -m MySolution
```

Terminal 2, real LAMBDA3 service (also from `assigns/09/`):

```powershell
.venv09/Scripts/python -B -m MySolution.language_server
```

Open **http://127.0.0.1:8009/**. REST base URL is
`http://127.0.0.1:8009/api/v1`; language endpoint is
`http://127.0.0.1:8007/rpc`. Both servers bind to loopback; stop with Ctrl+C.
`--port NUMBER` changes either server's port. If the language port changes,
update the endpoint field in the studio. Avoid Flask's reloader and multiple
database workers: each process would have its own independent memory store.

These are local development servers. No account or public deployment is
needed. If port 8007/8009 is occupied, choose another port. A missing course
service produces a clear launcher error; an unavailable language endpoint
appears as a failed case and does not stop the collection run.

## Demonstration

1. Enter program name `Arithmetic`, source `1 + 2`, and Save program.
   Reload the browser, select Arithmetic, and Open selected: the source returns.
2. Enter collection name `Smoke tests` and Save collection.
3. Add and save these cases, using New case between entries:

   | Name | Source | Expected outcome | Formatted value |
   | --- | --- | --- | --- |
   | Value | `1 + 2` | Successful formatted value | `3` |
   | Syntax | `(` | Syntax error | unused |
   | Type | `true + 1` | Type-check error | unused |

4. Run saved collection: all three cases should PASS. Case details display
   the original ID, collection revision, source, expectation, and actual result.
5. Change source or description to edit a case; Save case preserves its
   position. Delete case removes it. Reload collection obtains the service copy.
6. To demonstrate a conflict, open the same program in two browser tabs.
   Save an edit in tab A, then try to save a different edit from tab B.
   B reports the newer server revision and retains its local edits. Reload
   server copy explicitly discards those edits and fetches the latest record.

Switching/reloading edited records offers save/discard/cancel. Closing or
reloading a dirty page triggers the browser's leave-page warning. Runs use
saved cases, not editor drafts. Editing a case during a run cannot change
that run's captured source or label. Failures are textual PASS/FAIL entries;
one failure does not stop subsequent cases. Timeout and transport/internal
errors never count as an expected syntax or type error.

## API examples

```powershell
Invoke-RestMethod http://127.0.0.1:8009/api/v1/health
$created = Invoke-WebRequest http://127.0.0.1:8009/api/v1/programs -Method Post -ContentType application/json -Body '{"name":"Arithmetic","source":"1 + 2"}'
$programRecord = ($created.Content | ConvertFrom-Json).program
$recordUrl = 'http://127.0.0.1:8009/api/v1/programs/' + $programRecord.id
Invoke-RestMethod $recordUrl
Invoke-RestMethod $recordUrl -Method Put -ContentType application/json -Headers @{'If-Match'=$created.Headers['ETag']} -Body '{"name":"Arithmetic","source":"4"}'
Invoke-RestMethod 'http://127.0.0.1:8009/api/v1/programs?limit=1'
```

Use the ETag from the latest response for the next mutation. Sending the
old creation ETag after that update returns 409; a missing If-Match returns
428. `API.md` describes every route, schema, status, and error example;
`schema.json` supplies complete body definitions.

## Limits

Source and expected value: 65536 UTF-8 bytes each. Trimmed name: 120 Unicode
characters. Description: 2000 characters. HTTP body: 262144 bytes. List size:
1–100, default 50. Each collection: at most 100 cases. Total live programs,
collections, and cases: 1000. Names are case-sensitive and unique after
trimming, in their respective scopes. No optional persistence is implemented.

List order is `(created_at, id)`. Cursor chains retain full immutable
representations even after live updates/deletions and exclude later additions.
Tokens are opaque and remain valid until process shutdown, including replay.
Continuation page size must match the initial page. Snapshots are not evicted;
repeated new list requests can increase memory use for the life of this
single-user service. Live entity capacity does not cap retained snapshot copies.

## Verification

```powershell
.venv09/Scripts/python -B -m unittest discover -s MySolution/tests -v
node --test MySolution/tests/client.test.mjs
.venv09/Scripts/python -B -m MySolution.tests.browser_check
```

The browser check starts and stops its own real servers on available ports;
no manual startup is needed. It uses installed Edge by default. Alternatives:

```powershell
.venv09/Scripts/python -B -m MySolution.tests.browser_check --channel chrome
.venv09/Scripts/python -m playwright install chromium
.venv09/Scripts/python -B -m MySolution.tests.browser_check --channel chromium
```

Observed results and the requirement-to-test mapping are in `TESTING.md`.
The browser run writes `examples/browser-results.json` and
`examples/studio.png`. These are verification artifacts, never runtime
database contents. Paths can be changed with `--report` and `--screenshot`.

## Architecture

```mermaid
flowchart LR
    UI[Browser studio: studio.js] --> Adapter[Storage adapter: adapter.js]
    Adapter -->|HTTP REST /api/v1| API[Flask routes: app.py]
    API --> Validation[Strict request validation]
    API --> Rules[Database business rules]
    Rules --> Store[Replaceable Store interface]
    Store --> Memory[MemoryStore: maps, lock, snapshots]
    UI --> Runner[Collection snapshot runner]
    Runner --> LanguageAdapter[Language adapter: runner.js]
    LanguageAdapter -->|HTTP JSON-RPC /rpc| Lambda[Separate Assign07 LAMBDA3 service]
```

`app.py` handles transport, JSON, and response envelopes. `validation.py`
validates shapes and preconditions. `database.py` performs business operations
inside `Store.transaction()`. `storage.py` defines the replaceable transactional
mapping protocol and in-memory implementation. A reentrant lock serializes
lookup/check/replace operations and protects list snapshots. Failed validation
or conflicts never modify live records: replacements are built separately and
published once. Returned copies prevent clients from mutating stored data.

The database has no execution route and never imports the interpreter. The
separate `language_server.py` launcher imports the prior course service, whose
interpretation worker has its own 5-second deadline. Its temporary worker
result file belongs to that existing execution service and is not database
storage. The browser's language adapter has an 8-second network deadline.

The storage adapter centralizes REST URLs, envelopes, conditional headers,
pagination, and transport errors. The studio tracks independent program,
collection, and case drafts. The runner clones the complete saved collection
before its first execution and retains immutable case IDs/source/expectations
with every result. Client code inserts source/names using textContent or form
values, never executable HTML.

## Submission contents

Submit only `MySolution/`: service modules, dependency declarations, browser
client, API/schema, tests, documentation, and the small recorded browser
demonstration artifacts. No installed dependencies, virtual environments,
caches, credentials, or live database records are included. See
`AI-TRANSCRIPT.md` for the assistance and review record.
