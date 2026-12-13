# Hosting handoff: Azure is the primary deployment

**The website now runs on Azure. The laptop and Codex may be turned off.**
Current URL: https://cs413-bijan-2026-a73d.northcentralus.cloudapp.azure.com

## Current cloud setup

- Azure for Students subscription, spending limit On. No paid-account upgrade
  or payment method was added. Eligible cloud usage consumes student credit.
- Resource group rg-cs413-final; VM lambda-studio in northcentralus.
- Standard_B2ats_v2, Ubuntu 24.04, persistent 32 GiB Standard SSD disk.
- nginx HTTPS, loopback Waitress, systemd auto-start/restart and hourly backups.
- Live database: /var/lib/lambda-studio/library.sqlite on the VM.
- Backups: /var/backups/lambda-studio on the VM.
- Closing this chat or changing laptop Wi-Fi does not stop the cloud service.

Read DEPLOYMENT.md first. The tested public browser and full-VM-reboot reports
are evidence/azure-browser-results.json and evidence/azure-vm-reboot-results.json.
All original 6 accounts and 3 library records migrated unchanged, confirmed
by evidence/azure-migration-results.json. The old phone/tunnel evidence remains
historical. Use the Azure URL for new edits; the original laptop database is
an unsynchronized fallback snapshot.

## Codex: resume administration safely

Use %LOCALAPPDATA%/LambdaStudio-final/tools/azure-cli/bin/az.cmd with
AZURE_CONFIG_DIR=%LOCALAPPDATA%/LambdaStudio-final/azure-session. Select
**Azure for Students explicitly**; the account also exposes a separate BU
institutional subscription that must not be used. Keep the student spending
limit On. Authentication uses Microsoft sign-in; never request passwords/MFA.

SSH identity: %LOCALAPPDATA%/LambdaStudio-final/azure-ssh.
Verified host keys: the runtime's azure-known-hosts file.
User/address: azureuser@135.232.176.107. SSH is restricted to the operator's
public IP; when it changes, update only SSH-Operator in lambda-studioNSG.
The app port 8010 remains private. On the VM, sudo systemctl restart lambda-studio
restarts only the application; systemd also restores it automatically after
VM reboot. Restart revokes sessions/cursors; persistent SQLite data stays.

Before backup/restore or teardown, read DEPLOYMENT.md. Preserve the existing
database; never substitute an empty store to repair a network issue. Obtain
a current validated off-VM backup before retiring disks/resources. The current
restricted Windows migration directory is migration/azure-20261204T200313
under the runtime. It contains private database snapshots and must not be
submitted or printed. No VM resource teardown has been performed.

For a new conversation, ask: "Read assigns/10/MySolution/RESTART-GUIDE.md and
check the Azure-hosted final project." The files provide context without
relying on chat memory. The professor's review-window end date is unspecified.
The VM needs available student credit and must remain running during review.

---

# Historical laptop/tunnel fallback instructions

The section below predates the Azure migration. Use it only if explicitly
restoring the old local fallback. It is not the current website startup path.

This file is the handoff for the student and any later Codex conversation.
Read it before restarting Assignment 10. Reopening a chat is separate from
starting the server/tunnel. Saved files provide the setup details even if the
new conversation has none of the previous chat context.

## Student: when you reach the dorm

1. Connect to dorm Wi-Fi and finish any network sign-in page. Plug in the laptop.
2. If you left the server/tunnel running, allow roughly 30 seconds for network
   reconnection, then try the last public URL below. The same running tunnel
   can reconnect without assigning a new hostname.
3. Reopen this project/chat in Codex and say:
   **"I'm back on Wi-Fi. Read assigns/10/MySolution/RESTART-GUIDE.md, restore
   the final project's public deployment, and test it."**
4. Codex should check the old URL before starting anything. If it needs a new
   tunnel, note the new URL and update the submission's public links.
5. Open the working URL on a phone with Wi-Fi off. Sign in and check that a
   saved program reloads and a collection runs. If the public URL changed,
   repeat the external-check page's two-stage verification and preserve the
   new report with a new filename.

The existing historical outside-network report must remain unchanged.
Keep the computer awake and online during the instructor's review window.
The professor has not yet specified that window's end date. No paid hosting
is authorized or desired.

## Persistent local state: preserve these paths

- Repository: `C:/Users/bijan/OneDrive/Desktop/CS413-fall2026/CS413-fall2026`.
- Assignment working directory: repository `assigns/10/`.
- Application: `assigns/10/MySolution/`.
- Runtime: `%LOCALAPPDATA%/LambdaStudio-final`.
- Live database: `%LOCALAPPDATA%/LambdaStudio-final/library.sqlite`.
- Backups: the runtime's `backups/` directory.
- Persistent dependencies: runtime `tools/dependencies/`.
- Persistent Cloudflare executable: runtime `tools/cloudflared.exe`.
- Python: installed Python 3.12, discover with `Get-Command python`.
- Last deployment URL/state: runtime `deployment.json`.
- Last URL as of December 3:
  `https://requested-specific-acer-affiliated.trycloudflare.com`.

The deployment tools were copied from the temporary install into the
access-restricted persistent runtime folder. They do not depend on the temp
files remaining present. Do not submit tools, dependencies or database files.
Do not replace/delete the live database or change runtime directories to fix
a network outage. Accounts and saved programs/collections survive interruption.
Unsaved browser drafts can be lost on tab closure. App restart revokes sessions
and cursors, so sign in again.

## Restart launcher

From `assigns/10/`, run in PowerShell:

```powershell
# Readiness check only: no service changes.
& .\MySolution\Start-Public.ps1 -Check
# Start/reuse public hosting with the SAME existing database.
& .\MySolution\Start-Public.ps1
```

For hosting independent of Codex-owned terminal processes, run the launcher
in a separate PowerShell window and keep that window open. The script checks
dependencies and the existing database. If the app port is already occupied
and the recorded public URL responds, it reuses the existing deployment. If
the port is occupied and that URL fails, it refuses to create a conflicting
server and asks for inspection. It never kills processes automatically.

If no app is listening, the launcher starts the supervisor and a fresh quick
tunnel. The supervisor prints the HTTPS URL and configures the exact origin
for cookies, CSRF and Host checks before starting the app on 127.0.0.1:8010.
Read the new URL from its output or runtime/deployment.json. Leave it running.

## Codex: inspect before restarting

Check public `/api/v1/health`, the exact saved origin in deployment.json, and
the loopback listener on port 8010. Inspect Win32_Process parent/child IDs and
command lines for this assignment's `MySolution.deploy` supervisor,
`python -B -m MySolution --port 8010` child and cloudflared executable.
Initial deployment used temp/cloudflared-assign10.exe; the saved launcher uses
the persistent runtime/tools/cloudflared.exe. Match the runtime path in the
supervisor's command before treating it as this deployment. Never stop all
Python processes or unrelated course applications.

If the app is healthy but the old tunnel reconnects slowly, retry after network
stabilizes. If stale task-owned processes prevent recovery, explain the needed
assignment-specific restart and stop only verified task processes. User intent
here authorizes restoring this deployment, while preserving its database.
Do not start duplicate supervisors/tunnels or use the old --origin URL when
the corresponding tunnel no longer exists.

If shell sandboxing blocks the runtime directory or network, request the
normal narrowly scoped tool approval. No account password, cookie, CSRF token,
database verifier or tunnel credential belongs in tool output or source control.

## Verification after recovery

1. Public GET `/api/v1/health` returns 200 with status ok and version 1.0.
2. Anonymous GET `/api/v1/programs` returns JSON 401, not an HTML redirect.
3. Browser registration/sign-in works, cookies remain Secure/HttpOnly, and
   existing account data reloads from the same SQLite file.
4. Save/reload a program and run a saved collection through real LAMBDA3.
5. For a new public URL, repeat the outside-network verification page:
   `<new-origin>/static/external-check.html`. Between stages, create only
   runtime/restart.request to restart the APPLICATION, preserving the tunnel.
6. Update README.md, DEPLOYMENT.md and OpenAPI's production server URL when
   the hostname changes. Update build_contract.py too, so regeneration retains
   the new URL. Keep historical reports with their original origins/timestamps.

## Completed work and remaining human work

Implementation, explanation report, API/OpenAPI contract, AI transcript,
20-slide HTML presentation and speaking notes are in MySolution. Last observed
verification: 35 Python methods, 2 Node tests and the real browser flow passed.
The user's phone report records all seven outside-network checks passed at
2026-12-03T18:28:32.514Z, preserved in evidence/external-results.json.
TESTING.md and DEPLOYMENT.md record its provenance. Review-window availability,
the student's personal review/rehearsal, and the actual presentation remain
human/operational responsibilities. No Gradescope submission or Git push has
been performed by Codex. Do not overwrite the user's earlier grading feedback.
