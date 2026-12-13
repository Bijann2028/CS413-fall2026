# Historical laptop deployment (replaced by Azure)

This is the archived December 3 setup. Current hosting is documented in
../DEPLOYMENT.md and runs independently on Azure. The laptop tunnel below
was retired after cloud verification; its address is no longer the current URL.

Public URL: **https://requested-specific-acer-affiliated.trycloudflare.com**

The deployment runs the required Python application, not a static mockup.
Cloudflare Tunnel forwards HTTPS traffic to Waitress on 127.0.0.1:8010.
The origin server has no public listening socket or debug interface. The
application's exact configured origin is the public URL above. HTTPS mode
enables __Host- Secure session/context cookies, HSTS and exact Host/Origin
checks. The same password, session, CSRF, ownership and throttle code serves
local and public operation. Browser RPC is same-origin, without CORS.

## Runtime and supervision

Current host data: `C:/Users/bijan/AppData/Local/LambdaStudio-final/library.sqlite`.
This path survives application restarts and source changes, is outside OneDrive
and the repository, and is excluded from submissions. Its directory ACL has
inherited access removed, granting full access to the current user and SYSTEM.
The Windows account/OS administrator remains trusted. Password verifiers and
saved source require restricted access to both live data and backups.

`MySolution.deploy` supervises the application, restarts it after exit, and
uses SQLite's online backup API one minute after startup and every hour after
that. Each backup has a timestamp, lives under `runtime/backups/`, and passes
integrity/schema/foreign-key validation. A backup was created and validated
during this session. No session IDs or CSRF contexts enter the database/backup.
The backup contains sensitive account verifiers. It is not an off-device backup.

Backup retention: retain the hourly copies during the grading review window,
then the operator should retire test accounts/data and backups when course
retention is no longer needed. The tool does not silently delete backups.
Monitor disk usage; indefinite public hosting needs an explicit rotation and
off-device backup policy. Restores use the validated-new-file procedure in
README.md, followed by restarting with STUDIO_DATABASE pointed to that file.

All sessions/cursors expire on application restart. A local file named
`restart.request` in the runtime directory asks the supervisor to restart the
application, without ending the tunnel. This is filesystem-only operator
control; no HTTP administrative restart route exists.

## Reproduce the deployment

Install dependencies in the virtual environment described in README.md.
Obtain cloudflared from the [official releases](https://github.com/cloudflare/cloudflared/releases).
From `assigns/10/`:

```powershell
.venv10/Scripts/python -B -m MySolution.deploy --cloudflared 'C:/tools/cloudflared.exe' --runtime 'C:/private-data/LambdaStudio-final'
```

Use an access-restricted directory for runtime data. The supervisor starts a
quick tunnel, extracts its generated HTTPS URL, configures the application
origin before launching Waitress, and records nonsecret deployment metadata
in runtime/deployment.json. Update this document, README and OpenAPI servers
if the generated URL changes. `--origin https://your-existing-tunnel.example`
reuses an already-running/named tunnel instead of launching one.

On this host, the current tunnel is a retained cloudflared process and the
supervisor uses `--origin` with the URL above. Keep both running. For a restart
of the application only:

```powershell
New-Item -ItemType File -Path "$env:LOCALAPPDATA/LambdaStudio-final/restart.request" -Force
```

Sign up through the public form with a unique username and a unique password.
No shared/test credentials are provided. Registration is currently open and
rate-limited. Do not reuse a real account password. No email verification,
password reset, MFA or recovery is offered.

## Observed public and outside-network checks

On December 3, 2026 the automated probe passed all these through the actual
public HTTPS URL: page load, registration/sign-in with Secure/HttpOnly cookies,
authenticated program save, anonymous rejection (401), cross-account lookup
(404), invalid CSRF mutation (403), real LAMBDA3 evaluation, then application
restart, old-session rejection, fresh login and identical saved program.
See [evidence/public-host-results.json](evidence/public-host-results.json).

**That automated probe originated on the host computer.** The separate
user-operated phone verification subsequently passed all seven checks,
including fresh login and recovery of the identical saved program after the
operator restarted only the application. The report records an outside-network
operator attestation and completed at **2026-12-03 18:28:32.514 UTC**.
See [evidence/external-results.json](evidence/external-results.json) and the
device/network provenance in TESTING.md. It contains no credential fields.
The web-fetch tool's earlier inability to access the generated URL is separate
from these successful host and user-operated checks.

To repeat the outside-network check using a phone on cellular data:

1. Disable Wi-Fi and open
   `https://requested-specific-acer-affiliated.trycloudflare.com/static/external-check.html`.
2. Confirm the outside-network checkbox and Run initial checks. The page
   creates isolated accounts with random credentials kept only in tab memory
   and exercises sign-in, saved data, anonymous rejection, cross-account 404,
   and CSRF rejection. Do not close/reload the tab.
3. Ask the operator to trigger the application restart with the command above.
   Keep the tunnel running so the HTTPS URL remains the same.
4. Click Check after application restart, then Download result report.
   Preserve the new credential-free report with a distinct filename and record
   device/network/date, URL and observed outcome in TESTING.md. Keep the
   original December 3 report as historical evidence.

Alternatively run `python -B -m MySolution.tests.public_check <public-origin>
--external --output external-results.json` from an outside-network machine
with the submission source and Python 3.12. It pauses for the operator restart.
The script itself uses only the Python standard library.

## Availability limits

The computer must stay awake, connected, and running both server and tunnel
through the instructor's review window. Quick tunnels are temporary and have
[no uptime guarantee](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/).
Restarting the tunnel changes its hostname, while restarting only the
application preserves it. A named tunnel on an always-on host is recommended
for a stable review URL. The outside-network verification is complete, while
the instructor's review-window end date is still unspecified. No promise of
uninterrupted future availability or awarded bonus points is made.

## What survives closing and reopening

See [RESTART-GUIDE.md](RESTART-GUIDE.md) and `Start-Public.ps1` for this host's
saved deployment setup. Dependencies and cloudflared now also live in the
persistent runtime `tools/` directory, outside the repository and temp folder.

Accounts, password verifiers, programs, collections and cases remain in the
persistent database when the application stops. Restart with the **same runtime
directory/database file** to recover them. Existing sessions and pagination
cursors end on application restart, so sign in again. Unsaved editor drafts
exist only in the browser page and can be lost when its tab closes.

If the tunnel is still running, restarting only the application preserves the
public URL. If the quick-tunnel process stops, launching a new quick tunnel
normally assigns a different hostname. Reopening the chat does not constitute
a server/tunnel startup procedure. Start the deployment supervisor using the
command above with the same runtime directory, note its printed URL, update
the public links/configuration, and repeat public verification for the new
address. Do not restore an old database backup merely to restart an otherwise
healthy database.
