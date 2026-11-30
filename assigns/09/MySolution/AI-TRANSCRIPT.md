# Assignment 9: AI assistance record

## Session overview

- **Tool:** OpenAI Codex.
- **Date:** November 30, 2026.
- **Task:** Build the in-memory database service and LAMBDA-studio integration,
  using earlier grade feedback to guide implementation and verification.
- **Scope:** API contract and schemas, database service, browser client and
  adapters, automated tests, integration demonstration, and documentation.

## Important prompts and responses

### Prompt 1: Review previous feedback and recommend draft

> feedback for previous assignments are located in their folders in grade feedback. i want you to look through the instructions for the assignment and create an initial draft

Codex wrote `API.md` before implementing the HTTP routes, then created the
service, JSON Schema, browser client, tests, and required documentation under
`MySolution/`. It reused the real Assignment 7 LAMBDA3 service through a
separate launcher without changing the earlier assignment's files. Final
verification passed 32 Python API tests, 10 Node tests, and 9 Edge browser
checks. No thinking-setting change was needed.

### Prompt 2: Explain and record the main errors encountered

> i found the following errors in the draft that need to be fixed:

Bijan explained the incorrect pagination-test assumption and the dependency
installation/access problems encountered during verification. Bijan requested
that these issues be fixed. Codex fixed these issues and retested verification successfully.

## Important suggestions and decisions

| Suggestion | Adopted implementation and reason |
| --- | --- |
| Define the service contract before implementing routes. | Write `API.md` first, specifying routes, fields, errors, limits, revisions, and pagination; provide body definitions in `schema.json`. |
| Separate storage from language execution. | Keep the database limited to opaque source and expectation data; have the browser invoke the real Assignment 7 service through a language adapter. |
| Keep responsibilities and state changes auditable. | Separate HTTP routes, validation, business rules, and a replaceable store interface; build replacement records before publishing a mutation. |
| Prevent stale writes and partial mutations. | Hold a transaction lock across lookup, precondition checks, validation, and replacement; use strong ETags and test competing same-revision requests. |
| Preserve complete pagination snapshots. | Copy ordered representations when the first page is requested and retain opaque cursor chains until process shutdown, including replay. |
| Preserve execution identity during edits. | Copy the saved collection before execution and retain each case ID, source, expectation, and collection revision with its result. |
| Verify real client behavior and reproducible outcomes. | Run HTTP/schema tests, adapter/runner tests, and an actual Edge demonstration; map requirements to named tests in `TESTING.md`. |

The implementation review led to these checks and corrections:

1. The pagination-test ordering assumption was corrected, and an explicit
   tied-timestamp test was added, as described below.
2. Validation checks were expanded across programs, collections, cases, nested
   expectations, Unicode byte limits, and server-managed fields.
3. Failed updates were checked for unchanged fields, timestamps, and revisions;
   concurrent same-revision mutations were checked for exactly one winner.
4. Browser checks exercised unsaved-edit choices, a real competing save,
   conflict recovery, and case edits while a real execution response was pending.
5. Injected transport failures were checked to ensure they remain failures,
   do not satisfy expected syntax/type errors, and do not stop remaining cases.
6. Setup commands, architecture explanations, test mappings, and submission
   contents were aligned with the completed implementation.

## Problems encountered and resolutions

| Issue | Cause and observed behavior | Resolution |
| --- | --- | --- |
| Incorrect pagination-test assumption | An initial test expected records in creation-call order. Windows sometimes produced identical creation timestamps, so the API's documented `(created_at, id)` ordering placed tied records in a different order and the test failed. | Correct the test's expected order to use the documented timestamp and ID keys. Add `test_timestamp_ties_use_id_as_stable_secondary_order` to exercise this case explicitly. The service's ordering rule remained unchanged. |
| JSON Schema test dependency installation and access | The initial test run could not import `Draft202012Validator`. A sandboxed package download then failed with a socket-permission error. After an approved installation, sandbox permissions still prevented reading the installed package. | Install `jsonschema==4.23.0` into a temporary directory outside the repository and run the API tests with that directory on PYTHONPATH and the necessary approved permissions. Document normal virtual-environment setup in the README; include no installed dependencies in the submission. |

The observed failures concerned a test expectation and environment setup.
The completed application passed the verification below; these results do
not establish that every possible application defect has been ruled out.

## Review and verification

Codex ran all **32 Python API tests**, **10 Node tests**, and **9 real-browser
acceptance checks** successfully. API tests use Flask's HTTP test client and
create their records through the public interface. Response envelopes are
validated against the submitted JSON Schema. Concurrency checks use separate
clients and a barrier to coordinate requests carrying the same revision.

The browser demonstration saves and reloads a program, creates and edits a
collection, and invokes real LAMBDA3 for a successful value, a syntax error,
and a type-check error. Successful language executions are not mocked.
Explicit transport faults test error recovery; another check delays delivery
of a real response while a case is edited and saved.

`TESTING.md` records the requirement mappings and observed results.
`examples/browser-results.json` records the browser observations, and
`examples/studio.png` is the generated full-page screenshot, which Codex
visually inspected. The mobile layout and visible keyboard focus were also
checked. Only Edge was browser-tested; no complete accessibility audit or
long-running load test is claimed.