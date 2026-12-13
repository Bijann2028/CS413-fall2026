# Presentation editing and demonstration guide

Use PRESENTATION-SCRIPT.md for the narration-only recording. This document is
for preparing genuine screen footage and assembling the final presentation.
Slides, code and results can appear during the matching narration. Pause lengths
are planned insertion space, adjustable to the actual footage during editing.
Capture and verify demonstrations before stating their outcomes in the final
video. Use the same 20-slide order as presentation/index.html.

## Prepare visual footage

1. Open the slides, this script, the Azure site, and the project in your editor.
   Public site: https://cs413-bijan-2026-a73d.northcentralus.cloudapp.azure.com
2. Use a dedicated demonstration account and a unique password kept privately.
   Prepare a second account in a separate browser profile or private window for
   the ownership demonstration. Tabs in the same browser profile share cookies.
   Choose unused program/collection names if rehearsals left existing records.
3. Follow README.md's environment setup from assigns/10/ if needed. Install
   requirements-test.txt in .venv10, outside MySolution. Node is also needed for
   the JavaScript tests. Verify these commands before recording:

   ```powershell
   .venv10/Scripts/python -B -m unittest discover -s MySolution/tests -v
   node --test MySolution/tests/runner.test.mjs
   .venv10/Scripts/python -B -m MySolution.trace
   ```

   The backend tests create temporary databases and isolated accounts. These
   commands do not restart Azure or use its live database. The trace regenerates
   evidence/lambda-trace.json. Keep a completed test terminal available so you
   can show its actual output without spending the recording waiting for setup.
   If a fresh run fails, investigate it and describe the actual result.
4. In the editor, open app.py, auth.py, storage.py, database.py, maintenance.py,
   LAMBDA3/lambda3.py, Assig07/rpc.py, Assig07/service.py, Assig07/worker.py,
   static/runner.js, tests/test_system.py, TESTING.md and DEPLOYMENT.md.
   Use Find for the function names in the cues. Increase the font for readability.
5. Rehearse the UI steps. Slides 3 and 5 establish the demonstration session.
   Slide 7 saves a program. Slide 8 uses two ordinary tabs signed into that same
   account. Slide 18 creates and runs a collection. Keep the second account in
   its separate browser context.
6. Record only relevant windows. Keep credentials, database contents, session
   cookies, CSRF token values, Azure keys and account-management screens out of
   the recording. There is no need to open an authenticated Network request.
7. The script describes previously recorded recovery checks. It does not require
   a new production restart or restore during recording. Show the corresponding
   evidence files and distinguish historical results from live demonstrations.

## Slide 1. LAMBDA studio

**On screen:** Show slide 1, then briefly show the Azure application's landing
page. Return to the slide.



## Slide 2. A saved program crosses clear boundaries

**On screen:** Show slide 2 and EXPLANATION.md's architecture diagram. In app.py,
find request_rules. In storage.py, find ScopedStore.transaction.



## Slide 3. Registration assigns a stable account identity

**On screen:** Show slide 3. In auth.py, find username, password and register.
Switch to the site, enter a new demonstration username and private password,
and click Register. Keep the password concealed.



## Slide 4. Argon2id makes password guessing expensive

**On screen:** Show slide 4. In auth.py, find HASHER, _verify and login.



## Slide 5. A valid cookie still needs a server session

**On screen:** Show slide 5. Sign in on the site. Point to the displayed account
name. In auth.py, find _new_session, session, logout and change. In app.py,
find me and change_password.



## Slide 6. CSRF tokens protect ambient cookie requests

**On screen:** Show slide 6. In app.py, show check_origin and request_rules.
In auth.py, show bootstrap and csrf. Do not display actual token values.



## Slide 7. Every operation uses the verified account ID

**On screen:** Show slide 7. In app.py, point to root.scoped(g.identity['id']).
In storage.py, show the owner filter. On the site, create a program named
Recording arithmetic, source 1 + 2. Save, reload the page, select that program,
and click Open selected. Show the second account's separate library briefly.



## Slide 8. Revisions prevent silent stale writes

**On screen:** Show slide 8. Open the saved program in two ordinary tabs sharing
the first account. Load it in both before editing. In tab A change its source to
1 + 3 and save. In tab B change the old copy to 1 + 4 and save. Show the conflict
notice and retained draft. In database.py, find If-Match/revision handling.
Briefly show API.md's routes table and error envelope.

**On screen:** Finish by explicitly discarding or resolving tab B's draft. Keep
tab A as the main demonstration tab. Do not claim it saved the rejected edit.

## Slide 9. SQLite commits complete aggregates

**On screen:** Show slide 9. In storage.py, show table definitions, connect and
ScopedStore.transaction. Point to BEGIN IMMEDIATE and the commit/rollback path.



## Slide 10. Crash tests check both sides of commit

**On screen:** Show slide 10. In tests/test_system.py, find
test_killed_transaction_before_and_after_commit and test_backup_restore_and_integrity.
Show tests/crash_worker.py and maintenance.py's backup and restore functions.



## Slide 11. LAMBDA3 scans source into an expression tree

**On screen:** Show slide 11. Open LAMBDA3/lambda3.py. Find _TOKEN_PATTERN,
_tokens, _Parser and d0exp_parse. Keep the parser code legible.



## Slide 12. Type checking constrains each expression

**On screen:** Show slide 12. In lambda3.py, find _TypeSolver, unify, _occurs
and d0exp_typecheck. In Assig07/service.py, point to the syntax/type error mapping.



## Slide 13. Evaluation uses values and lexical environments

**On screen:** Show slide 13. Find ENVcns, D0Vlam, D0Vfix, _d0val_apply and
d0exp_evaluate in lambda3.py. Point to the application and let evaluation cases.



## Slide 14. One program produces a reproducible result

**On screen:** Show slide 14. From assigns/10/, run:

```powershell
.venv10/Scripts/python -B -m MySolution.trace
```

Show its actual output or the resulting evidence/lambda-trace.json. Point to
source, tokens with offsets, ast, type and value as the narration reaches them.



## Slide 15. Both compilers lower the same AST

**On screen:** Show slide 15. In lambda3.py, find _PyAssign, _PyDef, _PyIf,
_PyCompiler, d0exp_compile and d0exp_compile_js. Show python_tail and
javascript_tail in the trace.



## Slide 16. The public RPC boundary has bounded work

**On screen:** Show slide 16. In app.py, find rpc and its worker invocation.
Show Assig07/rpc.py's dispatch, Assig07/service.py's perform, and
Assig07/worker.py's run_operation. Point to timeout cleanup.



## Slide 17. Tests challenge the boundaries we claim

**On screen:** Show slide 17, TESTING.md and the completed backend-test terminal.
If running live, use the command below and wait for its actual result. In
tests/test_system.py, show test_csrf_and_origin_all_mutations,
test_cross_account_all_operations, test_revisions_preconditions_and_atomic_case_order,
and test_restart_persists_data_and_expires_sessions.

```powershell
.venv10/Scripts/python -B -m unittest discover -s MySolution/tests -v
```



## Slide 18. Results retain their original case and source

**On screen:** Show slide 18. On Azure, create a collection named Recording smoke
and click Save collection. Click New case, enter Value, source 1 + 2, expected
outcome Successful formatted value, exact value 3, and Save case. Click New case,
enter Syntax, source (, choose Syntax error, and Save case. Click Run saved
collection and wait. Show each result's source, expectation and collection
revision. Then show static/runner.js and the completed Node-test output.

```powershell
node --test MySolution/tests/runner.test.mjs
```

**On screen:** If either live case fails, inspect and explain the actual outcome.
Do not read an unobserved claim that both passed. A successful run displays two
completed cases, two passed, and zero failed.

## Slide 19. Azure hosts the site independently

**On screen:** Show slide 19, the site's HTTPS address, DEPLOYMENT.md,
evidence/azure-vm-reboot-results.json and evidence/azure-external-results.json.
Keep Azure credentials and private database snapshots closed.



## Slide 20. The next improvement protects against VM loss

**On screen:** Show slide 20. Briefly show EXPLANATION.md's limitations and
AI-TRANSCRIPT.md, then return to the final slide.



## Coverage check before submitting the recording

This checklist is for preparation and does not need to be read aloud.

| Assign10 explanation topic | Script coverage |
| --- | --- |
| Architecture, responsibilities, action trace, design rationale | Slides 1-2, 9, 16 |
| Registration, username/password policy, normalization, throttling | Slides 3-4 |
| Login, current user, logout, password change, expiry and revocation | Slide 5 |
| CSRF bootstrap, Origin, sensitive values, browser storage | Slides 5-6 |
| Ownership of records, cases, limits, names and cursors | Slides 7-8 |
| REST routes/contract, errors, ETags, revisions, pagination | Slides 2, 7-8 with API.md on screen |
| Schema, transactions, durability, interrupted operations, recovery | Slides 9-10 |
| Scanner/parser, type system, evaluation, environments and compilation | Slides 11-16 |
| Source-to-result trace with intermediate representations | Slides 14-15 |
| Saved-case integration and result attribution | Slide 18 |
| Test strategy, representative assertions, observed results and gaps | Slides 10, 17-19 |
| Limitations and a justified next improvement | Slides 4, 9-10, 16-17, 20 |
| Bonus hosting, outside-network checks and availability | Slide 19, DEPLOYMENT.md |

## Short answers to rehearse

These are reference answers, separate from the recording script. Be able to
explain them in your own words if the instructor asks follow-up questions.

- **Why SQLite?** It supports transactions and durable local storage with a
  small deployment footprint. The aggregate mapping keeps existing library
  invariants readable. Serialized writes and copying limit throughput.
- **What survives a restart?** Committed accounts and library records survive.
  Process-local sessions and cursors do not. Unsaved browser drafts belong to
  the open page, and a browser reload can discard them.
- **Why both authentication and ownership?** A valid session establishes the
  caller's account. The account scope prevents that caller from using another
  account's resources through a valid but unauthorized request.
- **Why CSRF when the cookie is HttpOnly?** HttpOnly prevents JavaScript from
  reading the cookie. The browser can still attach it to requests. The separate
  token and exact-origin checks protect the mutation request context.
- **Why hash passwords differently from random sessions?** Passwords may be
  guessable, so Argon2id increases guessing cost. A uniformly random 256-bit
  token already has a large search space. Its digest supports server lookup
  without storing the raw cookie value as the lookup key.
- **What is the distinction between syntax, type and runtime failures?** Syntax
  describes valid program structure. Type checking checks constraints before
  evaluation. Runtime failures happen during execution. A saved expectation
  matches only its stated outcome category.
- **What proves recovery?** Tests independently read records and validate
  integrity after process death, restart, and backup restore. A server becoming
  reachable again alone does not establish that saved data survived.
- **What does the manual cellular report establish?** It documents the student's
  confirmation of the page's checks and the operator's observed restart. Its
  provenance differs from an original downloaded browser export and it states
  that distinction explicitly.


## Planned narration pacing

The read-aloud script contains about 3945 spoken words. At 130
words per minute it takes about 30.3 minutes, plus 167 seconds of
marked pauses. Actual pacing and footage length can change the finished duration.
Keep the narration and insert real screen recordings at the matching explanations.
Extend or shorten silent space to fit the actual clips.
