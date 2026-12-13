# Azure public deployment

Current public URL: **https://cs413-bijan-2026-a73d.northcentralus.cloudapp.azure.com**


## Infrastructure and cost controls

- Subscription: Azure for Students. Its spending limit was checked as **On**.
  The separate BU institutional subscription was not used.
- Resource group: rg-cs413-final. VM: lambda-studio, northcentralus region.
- Size: Standard_B2ats_v2 (2 vCPUs, 1 GiB RAM), official Ubuntu 24.04 x64 image.
- Persistent 32 GiB Standard SSD managed OS disk; SQLite is outside source.
- Static Standard public IPv4 with the Azure DNS hostname above.
- HTTPS via nginx and a Let's Encrypt certificate with automatic renewal.
- SSH is key-only and restricted to the operator's public IP. Only ports
  80/443 are public; the application binds 127.0.0.1:8010.
- systemd starts the app, nginx, certificate renewal and backup timer at boot.
- No pay-as-you-go upgrade, payment method, paid support plan, or paid
  Marketplace software was added.

The checked retail baseline was about $12.91 per 730-hour month: VM $0.0094/hour,
public IP $0.005/hour and disk $2.40/month, before applicable student free
allowances. Storage transactions and bandwidth can add usage. Eligible usage
consumes student credit; this is not unlimited free hosting. Keep the spending
limit On and monitor credit in Azure for Students. Services can stop when
credit expires or is exhausted. Retire the assignment resources after review
instead of leaving them indefinitely.

## Application and data

Source: /opt/lambda-studio/MySolution.
Virtual environment: /opt/lambda-studio/venv.
Working directory: /opt/lambda-studio.
Service: lambda-studio.service, running as unprivileged lambdastudio.
Live database: /var/lib/lambda-studio/library.sqlite.
Hourly backups: /var/backups/lambda-studio/library-<UTC timestamp>.sqlite.

Data and backup directories are 0700; database/backup files are 0600.
The environment file /etc/lambda-studio.env is root-only. SQLite WAL/FULL,
foreign keys, transactions and account scoping are unchanged. The systemd
service restricts filesystem writes to its data directory, uses a private
temporary directory and has memory/task limits. nginx proxies the actual Host
and overwrites CF-Connecting-IP with its observed client address. The app
accepts that client header only from the trusted loopback proxy, preventing
an internet client from selecting a throttle key. HTTPS keeps Secure,
HttpOnly, SameSite and __Host- cookie behavior. No external identity provider
replaces the application's password/session system.

A validated ONLINE backup migrated the laptop database through encrypted SSH.
The VM's SSH host key was obtained through authenticated Azure management
before accepting the connection. An independent cloud backup comparison
confirmed all original **6 account rows and 3 library records** were preserved,
including their stored contents. Generated cloud verification accounts are
additional to those originals. The original laptop database remains a fallback
snapshot, not a synchronized second live store. Use the Azure URL going forward.

The old laptop supervisor, application and temporary tunnel were stopped only
after Azure passed the migration and recovery checks. The Azure health endpoint
still returned 200 afterward, and the student spending limit was rechecked On.
No Azure request depends on a laptop tunnel.

## Observed verification

The following reports contain results, not passwords, session IDs, CSRF tokens
or password verifiers:

- evidence/azure-migration-results.json: every original row preserved.
- evidence/azure-browser-results.json: real HTTPS browser registration/login,
  program save/reload, value and expected syntax-error collection cases through
  LAMBDA3, reauthentication preserving unsaved edits after an application
  restart, Secure/HttpOnly cookies, no browser storage, CSP and mobile layout.
- evidence/azure-vm-reboot-results.json: external HTTPS security checks followed
  by a FULL Azure VM reboot, session revocation, fresh login and identical saved
  program after automatic service recovery.
- evidence/azure-external-results.json: manual record of the student's
  December 9 phone/cellular confirmation that all seven browser checks passed
  after an Azure application restart. The browser export was unavailable;
  provenance and documentation time are recorded explicitly.
- TESTING.md records backend-suite and backup/restore observations on Linux.

The automated Azure checks ran from the student's Windows laptop on the BU network,
outside the Azure VM's hosting network. The earlier user-operated phone report
evidence/external-results.json remains historical evidence for the former
laptop/tunnel deployment; it has not been relabeled as an Azure phone test.
The additional Azure phone check used the public external-check page at the
Azure URL; TESTING.md distinguishes its student attestation from saved exports.

The professor's review-window end date is unspecified. Current successful
verification is not a guarantee of future cloud availability or awarded points.

## Startup, restart, backups and restore

The app starts automatically after VM reboot. Normal use requires only a web
browser, and switching off the laptop does not stop the cloud
service. Sign in again after application/VM restarts; saved data remains.
Unsaved browser drafts are still memory-only.

An authorized administrator can use SSH or Azure management. On the VM:

~~~sh
sudo systemctl status lambda-studio
sudo systemctl restart lambda-studio
sudo systemctl start lambda-studio-backup.service
sudo systemctl list-timers lambda-studio-backup.timer certbot.timer
sudo journalctl -u lambda-studio --since today
~~~

For the external-check page's second stage, restart ONLY lambda-studio and
then click Check after application restart. The Azure hostname remains stable.

Backups use SQLite's online API and validate integrity, foreign keys, version
and tables. The cloud restore check creates a separate restored file and never
overwrites live data. To restore live operation: stop lambda-studio, run
MySolution/maintenance.py restore <validated-backup> <NEW-file>, validate it,
and update STUDIO_DATABASE in /etc/lambda-studio.env to that new file before
starting the service. Keep the previous live file until recovery is verified.

Backups contain sensitive account password verifiers and source data. Sessions
and CSRF state are process-local and absent from backups, so restart/restore
cannot revive old sessions. The hourly copies share the same VM/disk failure
domain; keep an encrypted or access-restricted off-VM backup as well. The local
migration snapshots provide an initial off-VM copy but do not automatically
capture later cloud changes. Backup retention is operator-managed during review;
there is no silent deletion or automatic resource teardown.

## Reproduction and operator handoff

azure/bootstrap.py configures the dedicated Ubuntu host, nginx, HTTPS,
unprivileged systemd service, backup timer and certificate renewal.
azure/stage.py validates a source checksum and database before staging a NEW
host and refuses to overwrite an existing application/database.
azure/package.py excludes credentials, databases, caches and installed tools.
azure/README.md and RESTART-GUIDE.md provide the current cloud handoff.

Azure token caches, SSH private keys, live databases and migration snapshots
remain outside the repository under the laptop's restricted
%LOCALAPPDATA%/LambdaStudio-final directory. Never submit or print their contents.
If the operator changes networks and SSH fails, update only the SSH-Operator
rule to the new operator IP; keep public web access on 80/443. Never open 8010.

Select Azure for Students explicitly for administration. Before deleting or
retiring resources, obtain a current validated backup, confirm the review has
ended, and scope all actions to rg-cs413-final. Stopping/deallocating a VM can
leave disk/public-IP usage charges against credit; deleting a VM is different
from safely retiring all resources. No teardown has been performed.

## Earlier laptop deployment

The December 3 Cloudflare Tunnel setup is preserved in
azure/LEGACY-LAPTOP-DEPLOYMENT.md. Its URL and reports are historical.
Start-Public.ps1 is a laptop fallback launcher, not required for the Azure site.
Do not run both as interchangeable writable stores after migration.
