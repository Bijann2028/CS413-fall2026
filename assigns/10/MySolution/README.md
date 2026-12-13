# Assignment 10: private, durable LAMBDA studio

This extends Assignment 9 with application-managed passwords, cookie sessions,
per-user authorization, SQLite transactions, backup/recovery, and the real
Assignment 7 LAMBDA3 service. All submitted source and documentation live here.
No earlier assignment is imported at runtime. The copied language implementation
and adapted RPC modules are attributed in [AI-TRANSCRIPT.md](AI-TRANSCRIPT.md).

Public application: **https://cs413-bijan-2026-a73d.northcentralus.cloudapp.azure.com**.
Availability and the bonus verification record: [DEPLOYMENT.md](DEPLOYMENT.md).
The application now runs independently on Azure using student credits, with
the subscription spending limit On.
The VM must remain running with sufficient credit during the review window.
The Azure browser/security and full VM-reboot checks passed from the student's
laptop outside the Azure hosting network. See the azure-* reports in evidence/.
The December 3 phone report remains historical evidence for the previous
laptop/tunnel deployment. [RESTART-GUIDE.md](RESTART-GUIDE.md) explains the
current cloud setup; Start-Public.ps1 is only a local fallback launcher.

## Setup and start

Use Python **3.12+** (the course language uses Python 3.12 type alias syntax).
Run all commands from `assigns/10/`. Keep the virtual environment outside
`MySolution/`:

```powershell
python -m venv .venv10
.venv10/Scripts/python -m pip install -r MySolution/requirements-test.txt
$env:STUDIO_ORIGIN='http://127.0.0.1:8010'
$env:STUDIO_DATABASE=Join-Path $env:LOCALAPPDATA 'LambdaStudio-final/library.sqlite'
.venv10/Scripts/python -B -m MySolution
```

For server-only installation, use `requirements.txt`. On Linux/macOS use
`.venv10/bin/python` and shell-appropriate environment assignments. The default
database is `~/.lambda-studio/library.sqlite`; explicitly setting the path is
recommended. Keep live data and backups outside OneDrive and the submission.
Use an access-restricted local directory. On Windows, restrict its ACL to the
current user and administrators; Unix permissions should be directory 0700,
files 0600. Windows chmod alone does not set an ACL.

Open `http://127.0.0.1:8010/`. REST base is `/api/v1`, execution is `/rpc` on
the same origin. A single Waitress process binds loopback, with six HTTP
threads and at most two spawned language workers. There is no Flask debug
server or reloader in deployment. Stop with Ctrl+C. `--port` changes the port;
STUDIO_ORIGIN must match it exactly. Do not run multiple application workers:
sessions, throttles, and cursors intentionally have one process owner.

## Accounts and session policy

Register using the form, then sign in. Registration acknowledges both a new
and an already-used valid username identically. If sign-in fails, try another
username. No test credentials are supplied or checked into the repository.
Passwords may be pasted and autofilled. Usernames normalize by trim and ASCII
lowercase for uniqueness; account IDs remain immutable UUID hex identifiers.

Passwords require 15–256 Unicode code points after NFC normalization, with
an input maximum of 256 before normalization. Printable Unicode and spaces
are accepted, with no uppercase/digit/symbol composition rules. Blocklist
(case-insensitive exact matches): `passwordpassword`, `123456789012345`,
`qwertyuiopasdfgh`, `correct horse battery staple`, `lambda-studio-password`,
`cs413fall2026password`, and the account username itself. This intentionally
small documented classroom list is not a breached-password screening service.

Argon2id uses 19 MiB, two iterations, one lane. The PHC string stores salt
and parameters; successful sign-in upgrades outdated work factors. Benchmark:
`python -B -m MySolution.maintenance benchmark`. On this Windows/Python 3.12
host, seven real hash+verify samples had a median **43.6 ms**. Run again on the
deployment machine when changing parameters.
The deployed Azure VM benchmark additionally measured **38.4 ms** median for
seven samples with the same policy.

Cookies are HttpOnly, SameSite=Lax, Path=/, with Secure and __Host- prefixes
on HTTPS. The narrowly scoped loopback HTTP mode uses non-Secure local names.
Non-loopback HTTP origins are rejected. Idle timeout is 30 minutes, absolute
lifetime 12 hours. Restart revokes all sessions/CSRF contexts and pagination
cursors while preserving accounts and library data. Password change verifies
the old password, revokes other sessions, and rotates the current session.
Logout revokes the server record. Credentials and session IDs never enter
browser storage, URLs, logs, or the library API. The adapter retains CSRF only
in memory. See [API.md](API.md) for exact bootstrap, Origin, and rate-limit rules.

No email verification, password reset, identity proofing, MFA, or external
account recovery is implemented. Account deletion is not implemented. Accounts
and saved data remain until the operator retires the database; backups follow
the retention policy in DEPLOYMENT.md. This is a local classroom account
system, with limited production operations and abuse protection.

## Demonstration

1. Register and sign in with a unique password. Create program Arithmetic,
   source `1 + 2`, and Save program. Reload, select it, and Open selected.
2. Create collection Smoke. Add case Value, source `1 + 2`, expected value
   `3`. Add case Syntax, source `(`, expected Syntax error. Run saved collection.
   Both should PASS through the actual LAMBDA3 worker.
3. Edit the program in two tabs. Save in one, then save from the older tab.
   The second tab reports a conflict and preserves the draft. Explicit reload
   asks before discarding it. Another tab's CSRF bootstrap does not invalidate
   the current tab's session token.
4. Make an unsaved edit, then sign out or let the session expire. Attempting
   a save shows the sign-in form and keeps the draft. Sign back in as the same
   account and save. Browser reload/closing is different: drafts are memory-only
   and the browser's unsaved-change warning applies.
5. Use another browser profile/account: it has an empty private library.
   A cross-account record URL returns the same 404 as an unknown record.
6. Restart the service: sign in again and reload the saved records. Follow
   backup/restore below to demonstrate recovery.

The password-change form is inside Your account. Runs capture case IDs, source,
expectations, and collection revision before execution. Later edits cannot
relabel a result. A runtime/transport/timeout failure never satisfies an
expected syntax/type error. The UI uses text statuses as well as color.

## Test commands

```powershell
.venv10/Scripts/python -B -m unittest discover -s MySolution/tests -v
node --test MySolution/tests/runner.test.mjs
.venv10/Scripts/python -B -m MySolution.tests.browser_check
.venv10/Scripts/python -B -m MySolution.trace
```

The browser test uses installed Microsoft Edge via Playwright, real Argon2,
SQLite, HTTP, and LAMBDA3. Install Edge or change the test's browser channel
to an installed Playwright Chromium. It uses isolated generated accounts and
a test-only clock; details and limitations are in [TESTING.md](TESTING.md).
Node 18+ runs the dependency-free JavaScript tests. Test evidence contains
results, never passwords, session IDs, verifiers, or CSRF tokens.

## Schema, backup, restore, and recovery

`SQLiteStore` initializes schema version 1 and rejects unknown versions. This
is an explicit initial-schema strategy. Future schema changes must add a
versioned transactional migration before startup accepts that version.
Every connection enables foreign keys and FULL synchronous mode; the database
uses WAL. Success responses follow commit. Programs and collections are
per-owner JSON aggregates in SQLite rows, with ordered cases inside collections.

```powershell
.venv10/Scripts/python -B -m MySolution.maintenance backup "$env:STUDIO_DATABASE" 'C:/private-backups/library-20261203.sqlite'
.venv10/Scripts/python -B -m MySolution.maintenance check 'C:/private-backups/library-20261203.sqlite'
# Stop the application before selecting a restored file as the live database.
.venv10/Scripts/python -B -m MySolution.maintenance restore 'C:/private-backups/library-20261203.sqlite' 'C:/private-data/restored.sqlite'
$env:STUDIO_DATABASE='C:/private-data/restored.sqlite'
.venv10/Scripts/python -B -m MySolution
```

Choose real access-restricted directories in place of these examples. Backup
uses SQLite's online backup API, not a live-file copy. The destination must be
a new, separate file. Restore validates integrity, foreign keys, schema version,
and expected tables before creating a new validated file. It never overwrites
the live file. Stop the service and switch STUDIO_DATABASE only after validation.
Keep the old database untouched until restored records are checked. All sessions
end on restart/restore, so backups cannot revive credentials from old sessions.
Backups contain sensitive account password verifiers and source data: restrict
access. They contain no session records, deployment keys, environment files, or
raw session IDs. For actual corruption, preserve the original and restore a
validated backup. The crash tests establish atomicity at commit boundaries,
not resilience to arbitrary hardware failure or a compromised operating system.

## Submission and explanation

Recording (Google Drive): [watch or download the final presentation](https://drive.google.com/file/d/1s9mKpEGoKWzC9XffThpf0SSVB5DRhmLQ/view?usp=sharing)
(31 minutes 26 seconds, 1080p), with [chapter timestamps](presentation/Presentation-chapters.txt).
Required slide PDF: [presentation slides](presentation/Bijan_Nossoughi_Assign10_Slides.pdf),
20 pages matching the HTML deck. The recording keeps the presenter's face visible
and includes actual unsaved-draft recovery after a 401 and reauthentication.
The instructor's Piazza update requires a video link instead of video files
in the submission. Use the Drive link above; local MP4 copies are excluded from
Git tracking. Keep the recording accessible throughout the review period.
It combines the student's original camera/narration with the slides, actual
source views, fresh test output and real Azure demonstrations. Video verification
is recorded in evidence/presentation-video-review.json.

Read [EXPLANATION.md](EXPLANATION.md), use [presentation/index.html](presentation/index.html)
for the slides (arrow keys, N for notes, browser Print for a PDF), and use
[PRESENTATION-SCRIPT.md](PRESENTATION-SCRIPT.md) for read-aloud narration and
timed silent pauses. [PRESENTATION-EDITING-GUIDE.md](PRESENTATION-EDITING-GUIDE.md)
contains the separate screen-capture and editing instructions.
[PRESENTATION-NOTES.md](PRESENTATION-NOTES.md)
is the shorter rehearsal outline. Slides use standalone HTML so
they stay inside MySolution and work offline. The optional artifact presentation
runtime was not available in this environment. No PowerPoint file is claimed.

Exclude video files, virtual environments, installed dependencies, caches,
database files, test credentials, secrets, and runtime logs. Submit the latest
GitHub revision on Gradescope, including this README's video link and the slide
PDF. A GitHub push does not update an earlier Gradescope submission automatically.
