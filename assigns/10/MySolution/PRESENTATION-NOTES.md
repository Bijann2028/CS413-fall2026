# Presentation speaking notes

For read-aloud narration and timed pauses, use
[PRESENTATION-SCRIPT.md](PRESENTATION-SCRIPT.md). Screen/demo preparation is in
[PRESENTATION-EDITING-GUIDE.md](PRESENTATION-EDITING-GUIDE.md).
The notes below are a shorter
rehearsal outline for the same 20 slides.

Open presentation/index.html. Arrow keys navigate; N toggles notes.

Use the final results in TESTING.md. Azure is the current host, with separate Azure migration/browser/reboot evidence. The December 3 phone report remains historical. Keep completed verification distinct from ongoing review-window availability.

## 1. LAMBDA studio

Introduce the application by showing a saved program after sign-in. Explain that this extends Assignment 9 and vendors the real Assignment 7 language implementation. The report contains the full design rationale.

## 2. A saved program crosses clear boundaries

Trace Save program from studio.js through StorageAdapter, app.before_request, Database.update and ScopedStore.transaction. Point out that the separate /rpc boundary receives source but no account or database object. Show the architecture diagram in EXPLANATION.md.

## 3. Registration assigns a stable account identity

Explain why the username is not the owner key. Show username policy, common/context blocklist, generic registration response and password manager support. State the absent email verification, reset and recovery features.

## 4. Argon2id makes password guessing expensive

Show HASHER and _verify in auth.py. Explain the distinction between adaptive password hashing and hashing a high-entropy random session ID. Malformed or non-Argon2id verifiers fail closed. The small blocklist and dummy hashing reduce some risks but do not constitute production identity protection.

## 5. A valid cookie still needs a server session

Explain that cookies are browser transport, not authorization. Session records track creation, last activity and expiry. Removal is revocation. All sessions end on service restart, while accounts and library records persist. Demonstrate replay rejection after logout or password change.

## 6. CSRF tokens protect ambient cookie requests

Walk through bootstrap JSON and HttpOnly anonymous cookie. Explain why browser JavaScript cannot set Origin on a same-origin GET. The fallback requires exact-origin Referer, Sec-Fetch-Site same-origin and X-CSRF-Bootstrap: 1. A supplied foreign Origin always fails. No cross-origin credentialed CORS is enabled. SameSite is additional protection.

## 7. Every operation uses the verified account ID

Show root.scoped(g.identity[id]) and the SQL owner_id filter. Demonstrate a second account list and cross-account get/update/delete. Explain why a hidden button would not stop a direct HTTP request, and why If-Match checks happen after an ownership-scoped lookup.

## 8. Revisions prevent silent stale writes

Open two tabs and save different edits. Show the old tab preserving its draft after the 409 response. Explain that a collection’s ETag guards both metadata and cases. The API and OpenAPI document all resource routes, strict schemas and error envelopes.

## 9. SQLite commits complete aggregates

Explain the unique(owner_id,kind,name) constraint and parameterized SQL. A transaction loads only the account’s records, checks business rules and writes changed aggregates. Any precommit exception rolls back. This reuses Assignment 9 operations but serializes writes and copies aggregates, a classroom-scale tradeoff.

## 10. Crash tests check both sides of commit

Show test_killed_transaction_before_and_after_commit and crash_worker.py. Explain that os._exit skips normal Python cleanup. Before commit revision stays 1 with original source, after commit revision is 2 with source 99. Discuss SQLite device-sync assumptions and the difference from simulating arbitrary power loss. Backups include sensitive password verifiers but no session records.

## 11. LAMBDA3 scans source into an expression tree

Open _TOKEN_PATTERN, _tokens, _Parser.take and d0exp_parse in LAMBDA3/lambda3.py. Explain positioned LambdaSyntaxError and why requiring EOF rejects trailing garbage. The implementation is instructor-provided language code, not a newly invented parser in the library service.

## 12. Type checking constrains each expression

Show d0exp_typecheck and the solver. Explain fresh metavariables, substitution, unification, annotations and occurs checking. Mention container types and explicit polymorphic declarations. Demonstrate true + 1 returning RPC type error -32011, distinct from parser error -32010.

## 13. Evaluation uses values and lexical environments

Show ENVcns lookup, D0Vlam, D0Vfix and _d0val_apply. Explain nearest-binding lookup and how lexical capture differs from caller scope. A runtime failure is not a type error and never satisfies a type-error expectation.

## 14. One program produces a reproducible result

Run python -B -m MySolution.trace. Show evidence/lambda-trace.json including token offsets and full dataclass representation. Ask what changes if x is unbound or replaced with true. Explain the check before evaluation and the environment extension for x.

## 15. Both compilers lower the same AST

Show _PyCompiler and _PyAssign/_PyDef/_PyIf. In the example _v1=1, _v2=2, _v3=_v1+_v2, _v4=4 and _v5=_v3*_v4. Show the real Python and JavaScript tails in the trace. Explain how nested target functions preserve closure capture.

## 16. The public RPC boundary has bounded work

Trace lambda.interpret from runner.js through dispatch and run_operation to parse/check/evaluate. Explain notification suppression and syntax/type/timeout error distinctions. State that these bounds are not an OS sandbox or a per-worker memory quota. The database CRUD layer never executes source.

## 17. Tests challenge the boundaries we claim

Show TESTING.md and run the test command. Explain representative tests rather than listing names: CSRF rejection across every mutation, wrong/unknown credential equivalence, cursor ownership, stale-write preservation and process-death recovery. Identify the test-only clock, small capacity fixtures and crash callback. The final browser run keeps the real CSP enabled. State final observed counts from TESTING.md.

## 18. Results retain their original case and source

Run the two Node tests, especially the edit-during-execution test. Perform the README demonstration with 1+2 expected 3 and ( expected syntax error. Show source and IDs in result details. Explain that unsaved edits do not change the saved run.

## 19. Azure hosts the site independently

Show DEPLOYMENT.md and the Azure evidence reports. All original 6 accounts and 3 saved records migrated unchanged. The external client was the student Windows laptop, outside the Azure VM network. The real browser ran value/error cases and preserved a draft after service restart. The full-VM reboot probe confirmed session revocation and saved-data recovery. The older December 3 phone report is historical evidence for the former laptop tunnel. Explain the trusted nginx client header, TLS renewal, restrictive data permissions and student spending limit On. The cloud VM needs available credit and must stay running during the review window.

## 20. The next improvement protects against VM loss

Explain a concrete remaining limitation: deleting all VM disks would remove both live data and hourly backups. The initial restricted laptop migration snapshot is an off-VM copy, but it does not capture later cloud changes. A restore rehearsal created a validated new file without replacing live data. Student credit exhaustion can stop the server; the spending limit remains On and no paid upgrade was added. The student must review the code and rehearse the trace personally.
