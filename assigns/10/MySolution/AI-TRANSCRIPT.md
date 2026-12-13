# Assignment 10: AI assistance record

## Session overview

- **Tool:** OpenAI Codex, supported by PowerShell, Python, Node,
  Edge/Playwright, Azure administration tools, FFmpeg, local speech recognition,
  Video Understanding, and PDF tools.
- **Dates:** Work and verification recorded December 3-12, 2026, Eastern time.
  Some evidence timestamps fall on the following UTC date.
- **Task:** Complete the password-authenticated, crash-resilient LAMBDA studio,
  using earlier grading feedback, including the public-deployment bonus.
- **Scope:** Authentication, sessions, CSRF, authorization, durable storage,
  retained Assign09 API behavior, real LAMBDA3 integration, tests, documentation,
  hosting, slides, speaking script, and recorded-presentation post-production.

IMPORTANT PROMPTS

### Prompt 1: Complete the assignment

> Based on the grading requirements and previous grade feedback, complete an initial draft of this assignment and i will fix errors

Codex implemented the application, tests, documentation, and presentation
materials under `MySolution/`. It adapted Assignment 9's business operations,
validation, schemas, browser adapters, and runner for persistent account-scoped
storage. The language implementation and standard library come from the
instructor's Assignment 7 LAMBDA3 source. The RPC modules derive from the
student's Assignment 7 service, with additional execution bounds. These are
attributed starting points, not newly authored language semantics.

### Prompt 2: Fixed errors and reported

> I fixed the following issues with the draft, can you test to see if the fixes were correct:
- SQLite connections stayed open: Python’s connection context manager didn’t close the connection, causing Windows cleanup failures. I added explicit connection closing.
- CSRF bootstrap rejected legitimate browser requests: Browsers omitted Origin on same-origin GET requests. I added the narrowly scoped header checks documented in the project.
- Reauthentication showed a blank username: Session-expiry testing exposed lost account information. I corrected the UI to retain the username and unsaved draft.

Codex checked that the errors were actually there and initialized testing to ensure 
accuracy of the fixes. Codex found no errors.

### Prompt 3: Host independently of the laptop

> is there a way to host it for free without having to keep my laptop on continuously

The student obtained Azure for Students credit and completed Microsoft sign-in
privately. Codex deployed an Ubuntu VM with nginx HTTPS, loopback Waitress,
systemd, persistent SQLite, and hourly online backups. It selected the student
subscription, verified its spending limit was On, and left the separate
institutional subscription unused. Credentials and private deployment material
remain outside the submission.


### Prompt 4: Prepare the presentation script

> can you create a draft for the script of the presentation based on the slideshow i created and the assignment

The student supplied the instructor's Piazza clarification: follow the first
midterm's presentation guidelines except for length, prioritize Assign10's
topics, and allow about 30 minutes if needed. Codex expanded the existing
20-slide outline, checking explanations against the source, UI, and evidence.


## Important suggestions and decisions

| Suggestion | Adopted implementation and reason |
| --- | --- |
| Derive identity and ownership on the server. | Validate sessions before constructing the account-scoped database interface. Scope records, cases, uniqueness, capacity, and cursors consistently. |
| Use established password and session controls. | Use salted Argon2id, random opaque sessions, server-side expiry/revocation, generic credential errors, and bounded account/network throttling. |
| Protect cookie-based mutations explicitly. | Require synchronizer CSRF tokens and exact Origin validation. Keep session cookies HttpOnly and CSRF tokens in browser memory. |
| Preserve API behavior while adding durability. | Retain ETags, preconditions, revisions, snapshots, ordered cases, and atomic mutations through a scoped SQLite transaction adapter. |
| Separate storage from language execution. | Store source and expectations as data. Invoke real LAMBDA3 through the separate RPC boundary with bounded source-operation workers. |
| Preserve execution identity during edits. | Clone saved cases before execution and retain case IDs, source, expectations, and collection revision with each result. |
| Verify recovery independently. | Inspect recovered records after process death, restart, backup validation, and restore into a separate destination. |
| Distinguish evidence sources and limitations. | Preserve historical tunnel reports, identify Azure checks separately, and label the unavailable-download phone result as a manual attestation. |
| Make deployment independent of the laptop. | Migrate to persistent Azure storage, supervise the service, and document TLS, backups, credit limits, and recovery. |
| Support explanations with actual footage. | Combine the student's recording with real browser demonstrations, source views, and observed test results, retaining AI and reused-code attribution. |

## Problems encountered and resolutions

| Issue | Cause and observed behavior | Resolution |
| --- | --- | --- |
| SQLite handles remained open on Windows | Connection context managers did not always close handles needed for cleanup; some verifier-changing fixtures lacked explicit commits. | Close connections explicitly, commit fixture changes, and rerun tests. |
| Browser bootstrap failed Origin checks | Same-origin browser GET requests omitted Origin. | Require exact-origin Referer, same-origin Fetch Metadata, and a custom bootstrap header together for that fallback. Test missing/conflicting signals. |
| Reauthentication and multiple-tab state | Expiry testing exposed a blank username; bootstrap also needed to preserve another tab's CSRF context. | Retain the known username and drafts. Keep bootstrap stable within a session while rotating contexts at login/password change. |
| Resource bounds needed strengthening | Parsing, checking, compilation, and snapshot allocation also consume resources. | Bound all source-bearing operations in workers and enforce token/serialized-byte budgets. Preserve JSON-RPC parse-error behavior. |
| Cloud latency exposed a save/run race | Run remained enabled during a pending mutation, allowing an ignored click. | Disable Run during mutations and verify the browser workflow again. |
| Temporary dependencies were unavailable | The initial fresh test attempt during video preparation could not import packages from the temporary location. | Use the persistent dependency installation. All 35 backend methods, both Node tests, and the source trace then passed. Document normal venv setup. |
| SSH and phone-download failures | Direct administration timed out, and the student could not export the later phone report. | Restart through Azure management; record the student's confirmed result as an explicitly labeled manual attestation. |
| Video size and rendering limits | The original exceeded the video-review upload limit; the first whole-video render exhausted memory. | Inspect a compact copy, align speech locally, render smaller scenes, and join them with the original audio. |
| Presentation omissions | The initial package lacked a PDF and direct footage of draft recovery after an authentication failure. | Export and inspect the PDF. Capture a real 401/relogin flow with an isolated account and insert it at the matching narration. |
| Earlier recording remained open | Windows blocked replacing the MP4 in use by another process. | Save the verified update with `_Final` in its filename and identify it as the submission version in README.md. |

## Review and verification

Codex ran all **35 Python backend test methods** and **2 Node tests**
successfully. These exercise real Argon2 verification, Flask routing, SQLite,
authorization, CSRF/Origin checks, session lifecycle, revisions, pagination,
recovery, and real LAMBDA3 operations. `TESTING.md` distinguishes Flask's test
client from actual browser/HTTPS checks and identifies test-only clocks,
capacity fixtures, and crash hooks.

Real Edge checks exercised registration/sign-in, program save/reload, value and
expected-error collection cases, CSP, cookie handling, draft retention, and
mobile layout. Recorded demonstrations use actual Azure requests and real
LAMBDA3, with assertions checking outcomes. For the added draft-recovery clip,
a second session changed the isolated account's password and revoked the first
session. Its save returned 401, and its unsaved source survived signing back
in. No shared production restart was needed.

Cloud verification included application restart, a full VM reboot, and backup
restore into a separate validated file. Migration comparison preserved all
**6 original accounts and 3 original library records** unchanged; these are
migration counts, not current production totals. The Linux VM passed the
35 backend methods. Its seven-sample Argon2id hash-plus-verify benchmark had
a **38.4 ms median**, compared with **43.6 ms** on the original Windows host.
