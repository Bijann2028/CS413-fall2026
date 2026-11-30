# Verification and requirement traceability

## Observed results

Executed on November 30, 2026 with Python 3.12.10, Flask 3.1.2,
jsonschema 4.23.0, Node 24.20.0, Playwright 1.55.0, and Edge
158.0.4370.45 on Windows:

| Suite | Observed result |
| --- | --- |
| Python HTTP API / schema tests | 32 tests passed, no failures or errors |
| JavaScript adapter / runner tests | 10 tests passed, no failures or skips |
| Real-browser acceptance demonstration | B1–B9 passed, no page JavaScript errors |

The browser report is `examples/browser-results.json`; the inspected full-page
screenshot is `examples/studio.png`. Browser checks start actual HTTP servers
for both storage and the unchanged Assignment 7 language service on available
ports. All successful execution demonstrations invoke real LAMBDA3. Report
files and screenshots are test evidence, not runtime database persistence.

In the agent's environment jsonschema was installed outside the repository
in a temporary dependency directory and supplied through PYTHONPATH. Normal
setup uses the virtual-environment commands below and requires no such path.

## Reproduce

From `assigns/09/`, after README setup:

```powershell
.venv09/Scripts/python -B -m unittest discover -s MySolution/tests -v
node --test MySolution/tests/client.test.mjs
.venv09/Scripts/python -B -m MySolution.tests.browser_check
```

The API suite uses Flask's HTTP test client. It creates all records through
public HTTP routes; it never seeds storage dictionaries. Small configured
capacities make capacity boundaries deterministic. Concurrency tests use
independent HTTP clients, two threads, and a barrier so both attempts carry
the same initial revision. The timestamp-tie check controls only the clock;
all record creation and listing still use HTTP. The failure-envelope check
injects an internal exception solely to verify sanitized JSON errors.

## HTTP API test mapping

Every name below is an `ApiTests` method in `tests/test_api.py`.

| Assignment behavior | Test name(s) |
| --- | --- |
| Machine-readable schema validity | `test_schema_is_valid` |
| Health, JSON media type, HEAD | `test_health_json_and_head` |
| Malformed JSON, non-object bodies, duplicate keys, NaN, invalid UTF-8 | `test_bad_json_and_nonobjects` |
| 415 media type, 413 HTTP body limit, bodyless reads, charset acceptance | `test_content_type_body_limit_and_bodyless_methods` |
| Unknown routes, unsupported methods, Allow, OPTIONS | `test_missing_routes_methods_and_allow` |
| Complete program create/get/update/delete, ETags, times, PUT replacement | `test_program_crud_complete_records` |
| Collection create/get/update/delete; metadata preserves cases | `test_collection_crud_metadata_preserves_cases` |
| Case append/update/delete, parent revision, preserved IDs and order | `test_case_order_update_identity_and_delete` |
| Required, wrongly typed, blank, unknown, and server-owned fields | `test_required_wrongly_typed_blank_unknown_and_server_owned_fields` |
| Collection and case validation; failed operations have no effect | `test_collection_and_case_field_validation_is_atomic` |
| Exact field-size boundaries, multibyte UTF-8, invalid Unicode | `test_string_size_boundaries_and_unicode` |
| All expected-outcome variants; nested unknown fields and invalid categories | `test_expected_variants_and_nested_unknowns` |
| Trimmed case-sensitive names and independent uniqueness scopes | `test_uniqueness_scopes_trimming_and_case_sensitivity` |
| Duplicate renames, invalid updates, no changed fields/times/revisions | `test_duplicate_rename_and_invalid_update_leave_everything_unchanged` |
| Missing and malformed conditional headers | `test_missing_precondition_and_malformed_etags` |
| Stale program/collection update/delete; current revision in conflicts | `test_stale_updates_and_deletes_include_current_revision` |
| Missing parents/cases precede missing or stale preconditions | `test_missing_record_and_case_precede_missing_or_stale_preconditions` |
| Route ID format versus unknown valid ID | `test_id_validation` |
| Case mutation preconditions, duplicate rename, atomic failure | `test_case_preconditions_and_failed_case_mutations` |
| Empty lists, default size 50, complete paginated results | `test_empty_list_default_page_and_deterministic_order` |
| Page size boundaries, malformed/unknown cursors, repeated/misplaced query args | `test_page_and_query_boundaries` |
| Snapshot contents after later additions/updates/deletions, replay, cursor kind and size | `test_program_snapshot_survives_updates_deletes_additions_and_replay` |
| Full collection/case representations remain frozen in snapshots | `test_collection_snapshot_deep_copies_cases` |
| New service instance has neither old records nor old cursors | `test_restart_clears_records_and_cursors` |
| Concurrent program and collection PUTs: exactly one winner | `test_same_revision_concurrent_updates_have_one_winner` |
| Concurrent case additions: one append and one revision increment | `test_concurrent_case_appends_have_one_winner` |
| Case/total-record capacities; deleted records free capacity | `test_capacity_limits_and_recovery_after_delete` |
| Cascading collection deletion; program deletion leaves source snapshots intact | `test_collection_delete_cascades_program_delete_preserves_snapshots` |
| Arbitrary source remains opaque data, never evaluated by the database | `test_source_is_opaque_and_never_executed` |
| Unexpected server failure uses JSON 500 without private details | `test_internal_failure_has_json_envelope_without_details` |
| Even unchanged successful PUT increments exactly once | `test_unchanged_put_increments_revision_exactly_once` |
| Tied creation times have deterministic ID tie-breaking | `test_timestamp_ties_use_id_as_stable_secondary_order` |

Success envelopes and error envelopes are checked against `schema.json`,
including timestamp formats, complete fields, and no extra response fields.

## JavaScript test mapping

`tests/client.test.mjs` uses Node's built-in test runner. HTTP responses are
controlled here to isolate adapter behavior; these unit tests do not replace
the real execution evidence in B5–B7.

| Test title | Behavior |
| --- | --- |
| adapter sends exact If-Match and isolates resource URLs/envelopes | Case update path, method, JSON fields, ETag extraction |
| adapter reads all snapshot pages | Complete client lists across opaque cursor chains |
| adapter exposes conflict revision and network failures | Structured conflict and useful connection errors |
| adapter accepts empty successful deletes | Correct 204 handling without JSON parsing |
| expectations require exact values and exact error categories | No whitespace tolerance or mismatched errors; failures do not pass |
| collection runs preserve original case IDs, names and source during edits | Deep capture before the first await |
| one failed or throwing execution does not stop remaining cases | Independent per-case outcomes |
| language adapter sends real protocol and maps syntax/type only | JSON-RPC request and -32010/-32011 mapping; timeout/internal failures excluded |
| language adapter rejects mismatched IDs, malformed results and HTTP/network errors | Invalid execution responses are failures |
| language successful formatted value is retained exactly | Exact formatted value preservation |

## Browser acceptance mapping

`tests/browser_check.py` drives the rendered studio and records observations.

| Check | Workflows and observed behavior |
| --- | --- |
| B1 | Save via keyboard; browser reload and open restore exact program source; lifetime warning visible |
| B2 | Unsaved-edit dialog: cancel keeps edits, save persists them, discard restores server contents |
| B3 | Competing real HTTP update triggers conflict, retains local edits, protects newer server data, and reloads current revision |
| B4 | Create/reload collection; add, edit, and delete cases; preserve ordered case data |
| B5 | Actual LAMBDA3 executions: `1 + 2` yields `3`; `(` matches syntax; `true + 1` matches type; all PASS |
| B6 | Hold delivery of an actual execution response; save source edit during the run; original case ID/source remain with the result |
| B7 | Explicitly inject one network failure; it counts FAIL and the next cases run; restore and rerun successfully |
| B8 | Database connection/validation errors are visible and recoverable without losing editor contents |
| B9 | 390px viewport has no horizontal overflow; keyboard focus visible; textual pass/fail; no JavaScript errors |

B6 delays a real language response, not its computation or result. B7/B8
explicitly inject transport faults. The normal success/error language cases
and the final recovered run always use the supplied interpreter and service.

## Review findings and scope

The first API run found a test assumption that timestamp order always equals
creation-call order. Equal Windows timestamps require the documented ID
tie-breaker. The test was corrected, and the explicit tie test now protects
that behavior. Final suites passed after the correction.

The implementation and documentation were reviewed against all five 20%
rubric categories: HTTP/schema/validation; CRUD/data model; revisions,
atomicity, and snapshots; adapter/end-to-end flows; tests/architecture/setup.
There is no persistence extension and no public deployment. Snapshot retention
can grow memory until process exit, as documented in API.md and README.md.
The browser demonstration tests process-lifetime storage using a reload;
the API suite separately verifies that a fresh service starts empty.
