# Verification record and requirement mapping

Observed on December 3, 2026, Windows, Python 3.12.10, Node 24, installed
Microsoft Edge through Playwright. Runtime dependencies: Flask 3.1.2,
argon2-cffi 25.1.0, Waitress 3.0.2. Test dependencies include jsonschema 4.23.0
and PyYAML 6.0.3. Commands run from `assigns/10/` as documented in README.
The Azure migration was additionally verified December 4 EST / December 5 UTC
on Ubuntu 24.04 with Python 3.12.3. All 35 backend methods passed there as the
unprivileged service user. Argon2id hash+verify median was **38.4 ms** across
seven real samples on the VM, using the same 19 MiB/two-iteration/one-lane policy.

## Final observed results

- **Presentation compliance follow-up:** exported and checked the inherited
  first-midterm PDF-slide deliverable, with all 20 pages rendered and inspected.
  A new isolated Azure browser flow used a real password change to revoke a
  different session, observed a program save return 401, and verified the editor
  draft before and after signing in again. Its actual footage is included in
  the recording. See evidence/slides-pdf-review.json and
  evidence/draft-demo-results.json. No shared production restart was needed.
- **Recorded presentation verified:** the 31-minute-26-second 1080p MP4 passed
  a full video decode. Its narration audio packets match the student's original
  exactly. Sampled final frames include readable code, the actual conflict
  notice and both passing LAMBDA3 cases. The fresh preparation run passed all
  35 backend methods and both Node tests. These are video-production checks,
  additional to the earlier deployment evidence. See
  evidence/presentation-video-review.json.
- **Azure hosting verified independently of the laptop:** real HTTPS browser
  workflow, source/case execution, cookies and draft retention passed from the
  student's Windows laptop outside the Azure hosting network. A full VM reboot
  automatically restored service, revoked sessions and preserved saved data.
  See evidence/azure-browser-results.json and evidence/azure-vm-reboot-results.json.
- **Azure phone retest confirmed by the student on December 9, 2026:** the
  student used cellular data and reported all seven outside-network checks
  passed, including recovery after the operator restarted the Azure application.
  The manually recorded attestation is in evidence/azure-external-results.json;
  the browser export could not be downloaded. See the provenance details below.
- **Migration preserved every original row:** 6 accounts and 3 library records
  compared equal in a private cloud-backup comparison; no row/verifier contents
  appear in the report. See evidence/azure-migration-results.json. Cloud backup
  restore to a new separate file also passed integrity/schema validation.

- **35 Python test methods passed**, covering Flask HTTP dispatch, real
  Argon2 verification, SQLite, contract/schema consistency, subprocess crash
  recovery, backup/restore, and real LAMBDA3 source operations.
- **2 Node tests passed**, checking run snapshot attribution and rejection of
  transport/type failures as expected syntax errors.
- **Real Edge browser demonstration passed**: registration/sign-in, save and
  reload a program, collection value/error execution through LAMBDA3, session
  expiry and reauthentication preserving a draft, HttpOnly cookies, no browser
  storage, keyboard entry and mobile-width layout. CSP remained enabled in the
  final run. See evidence/browser-results.json.
- **Public HTTPS probe passed from the host computer**, including application
  restart and durable record recovery. It is explicitly distinguished from an
  outside-device/network check. See evidence/public-host-results.json.
- **User-operated outside-network phone check passed all seven checks**,
  including account/program recovery and old-session rejection after the
  operator restarted the application while keeping the tunnel running.
  See [evidence/external-results.json](evidence/external-results.json).
- **20 slides rendered and passed text-fit checks**. Each rendered slide was
  inspected for readability, clipping and layout. See evidence/slide-review.json.
  This is preparation-time evidence; the submitted deck is the separately
  verified PDF. The HTML slide builder and personal presentation helpers are
  excluded from the submission.
- The source trace ran against the real parser, type checker, evaluator and
  both code emitters: `let x = 1 + 2 in x * 4 end` has type sint and value 12.
  See evidence/lambda-trace.json.

## Commands

```powershell
python -B -m unittest discover -s MySolution/tests -v
node --test MySolution/tests/runner.test.mjs
python -B -m MySolution.tests.browser_check
python -B -m MySolution.trace
python -B -m MySolution.maintenance benchmark
```

Use the installed virtual environment's Python in a fresh setup. The development
session installed dependencies in a temporary directory outside the submission;
that machine-specific PYTHONPATH is not needed with the documented venv setup.

The public HTTPS probe is tests/public_check.py. Its restart check requires an
authorized Azure operator; coordinate it using DEPLOYMENT.md rather than the
retired laptop/tunnel launcher.

## Required test areas

All names below are in tests/test_system.py unless otherwise indicated.

| Assignment requirement | Tests / observed evidence |
|---|---|
| 1. Registration, usernames, lengths, blocklist, NFC, password change | test_username_policy_and_duplicate_generic; test_password_boundaries_and_blocklist; test_unicode_normalization; test_password_change_revokes_other_sessions |
| 2. Credential success, wrong/unknown equivalence, malformed verifier | test_wrong_unknown_equivalent; test_malformed_verifier_fails_closed; test_rehash_after_login; successful setup/login for all system tests |
| 3. Session creation, flags, rotation, expiry, revocation, restart | test_https_cookie_flags_and_origin_configuration; test_session_rotation_and_old_csrf; test_idle_expiry; test_absolute_expiry_even_with_activity; test_logout_revokes_cookie_replay; test_password_change_revokes_other_sessions; test_restart_persists_data_and_expires_sessions |
| 4. Missing/malformed/expired/revoked sessions and disclosure | test_all_routes_require_session; test_malformed_sessions; expiry/revocation tests; test_secrets_not_exposed_or_logged; test_fault_before_commit_rolls_back |
| 5. CSRF/Origin on every mutation, safe reads | test_csrf_and_origin_all_mutations; test_anonymous_csrf_required; test_csrf_context_expires; test_validation_media_and_read_only; test_contract.ContractTests.test_browser_bootstrap_requires_all_fallback_signals |
| 6. Every database route protected, including cases | test_all_routes_require_session enumerates list/item/nested mutations for both resource kinds |
| 7. Cross-account isolation, nested operations, cursors | test_cross_account_all_operations; test_owner_injection_rejected_and_unique_per_user; test_pagination_snapshot_replay_and_isolation |
| 8. Retained validation, names, revisions, snapshots, atomicity | test_revisions_preconditions_and_atomic_case_order; test_validation_media_and_read_only; test_capacity_scopes_and_case_limit; pagination test; Node runner snapshot tests |
| 9. Bounded account/network throttling | test_account_and_network_throttling_recovers checks both keys, 429, then expiry of the window |
| 10. Restart, interrupted transaction, backup/restore/integrity | test_restart_persists_data_and_expires_sessions; test_fault_before_commit_rolls_back; test_killed_transaction_before_and_after_commit; test_backup_restore_and_integrity; test_schema_limits_and_foreign_keys |
| 11. Password-authenticated real studio/LAMBDA3 demo and draft retention | tests/browser_check.py; test_real_lambda3_value_errors_and_compilation; evidence/browser-results.json |
| Contract consistency and malformed RPC JSON | tests/test_contract.py matches every OpenAPI API method/path to Flask routes, validates JSON Schema structure, and checks JSON-RPC -32700 |
| Multiple tabs and stable CSRF context | test_bootstrap_does_not_invalidate_other_tab |
| Bonus public configuration and recovery | Current Azure: cloud_browser_check.py, azure-browser-results.json, azure-vm-reboot-results.json, azure-migration-results.json and student-attested azure-external-results.json. Historical laptop: public-host-results.json and external-results.json |

## What representative tests establish

**Authorization:** the suite creates Alice-owned records, signs in as Bob, and
attempts list/read/update/delete plus nested case mutations. Cross-account item
responses equal unknown-item responses, including status/body. It also attempts
cursor replay and owner injection. This goes beyond a UI screenshot of separate
lists by exercising direct HTTP operations an attacker could issue.

**CSRF:** the mutation matrix sends a valid session with a missing token and
with a foreign Origin for all unsafe auth/library methods. Each gets 403.
Missing sessions get 401 first on protected routes. Anonymous registration
requires a real server-issued context. Expired contexts and old login tokens
are rejected. The browser-specific bootstrap fallback is tested with each
required signal removed and with a conflicting explicit Origin.

**Transactions:** a test-only callback raises a storage exception before commit;
the API responds 500 without internal details and the original record remains.
A separate crash process uses os._exit(73) immediately before/after actual
SQLite commit. Reopening the database independently yields revision 1/original
source before commit or revision 2/source 99 after commit, with integrity and
foreign-key checks passing. The check asserts complete records, not merely that
the server restarted. It does not simulate every possible hardware fault.

**Recovery:** online backup creates a separate SQLite file. Validation checks
integrity, foreign keys, schema version and exact table names. Restore creates
a new validated file and the test reads back the saved record independently.
Tables are exactly accounts and records, so process-local session material is
absent. Choosing the live file as backup destination is rejected. Operator
permissions remain part of the documented backup procedure.

**Language and studio:** real source 1+2 returns 3, '(' returns a syntax error,
true+1 returns a type error, and both Python/JS compilation return generated
source. The browser creates a saved collection with a value case and expected
syntax-error case and observes both PASS. An injected test clock expires the
session; an actual HTTP save gets 401, and the draft remains through sign-in.
Node tests mutate a case while awaiting execution and verify its original ID,
source and revision still label the result. No mocked password verifier or
language engine participates in the successful integration demonstration.

## Test-only helpers and honest limits

- System tests use Flask's test client, not an external TCP server. Browser
  tests exercise an actual loopback HTTP server, and public probes use HTTPS.
- Tests generate isolated accounts/passwords and use TemporaryDirectory SQLite
  files. Password hashing uses the actual production work factor.
- A test-only injected clock makes expiry deterministic. Production uses time.time.
- A storage callback and crash_worker.py deliberately interrupt transactions.
  No production request accepts a fault trigger.
- A capacity test supplies smaller app-config limits to exercise boundaries;
  production defaults remain 1,000 combined records and 100 cases per collection.
- The first browser attempt revealed Origin/GET behavior and harness string-eval
  conflicts with CSP. Final checks use locator expectations with CSP enabled.
- The suites verify representative bounds/invariants and required scenarios,
  not every possible input, timing race, denial-of-service path or OS failure.
- No test proves the student can explain the project. Personal code review,
  presentation rehearsal and the actual presentation remain human work.

## Public bonus: outside-network verification completed

The student operated the verification page on a phone following the
outside-network instructions and attested to an external network using the
page's checkbox. The downloaded report began at **2026-12-03 18:27:25.229 UTC**
and completed at **18:28:32.514 UTC**. The specific phone model and carrier were
not collected. Network location is an operator attestation, not an independent
geolocation measurement.

All seven recorded checks are true: HTTPS page, registration/sign-in,
authenticated save, unauthenticated rejection, invalid-CSRF rejection,
cross-account not-found behavior, and restart revocation with account/program
preservation. Between stages the operator triggered the filesystem-only
application restart and confirmed the same public URL responded. The student
then reported success and supplied the downloaded JSON. Its origin, timestamps,
expected fields, and pass flags were checked; it contains no credential fields.
The original report is preserved in evidence/external-results.json.

After migration, the current host is the Azure VM. The student Windows laptop
is therefore an outside client, not the server. Its Azure browser probe and
VM-reboot security probe directly exercise the Azure HTTPS URL from outside
that hosting network. The old phone report retains its original tunnel origin
and timestamps and is not claimed as a phone check of the new Azure URL.
The cloud-browser run exposed a latency-dependent save/run interaction: Run
remained enabled during a pending save, so a click could be ignored. The UI
now disables Run during mutations; the rerun passed both real LAMBDA3 cases.

### Additional Azure phone check: December 9, 2026

The student repeated the public verification page at the Azure origin on a
phone using cellular data. They reported that the initial checks passed.
Codex then restarted only lambda-studio using Azure VM Run Command, observed
systemd report active, and confirmed the public health endpoint returned HTTP
200. The student confirmed they clicked Check after application restart and
the page reported that all outside-network checks passed.

The student could not download the browser report. At their request, Codex
created [evidence/azure-external-results.json](evidence/azure-external-results.json)
as a manual record of the student's confirmations and the observed operator
restart. Its seven pass flags are student-attested browser results. The JSON
identifies this provenance and records the documentation time; exact browser
start/completion timestamps and an original browser export are unavailable.
The cellular connection is also a student attestation. Existing downloaded
and automated reports remain unchanged.

These user-operated records are separate from the automated HTTPS probes.
The required outside-network checks are now recorded. The public
service must still remain available throughout the instructor's review window;
the window's end date has not been specified. Future availability and the
instructor's award of bonus points are not guaranteed by this test result.
