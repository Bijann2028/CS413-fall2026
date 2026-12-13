# Azure migration preparation

Status: **deployed and verified** on December 4, 2026 EST (December 5 UTC).
Public URL: https://cs413-bijan-2026-a73d.northcentralus.cloudapp.azure.com
Resource group rg-cs413-final, VM lambda-studio, northcentralus, Standard_B2ats_v2.
The Azure for Students spending limit remains On. The laptop database and
historical evidence remain intact. See ../DEPLOYMENT.md for observed results,
cost controls, data locations, backup/recovery and current administration.

Use the student's **Azure for Students** subscription and its included credit.
Do not upgrade to pay-as-you-go, remove the spending limit, buy a support plan,
or use paid Marketplace images. Check subscription eligibility, allowed VM
regions/sizes, remaining credit and retail usage estimates before provisioning.
A Linux VM, persistent OS disk and public IP can consume credit even if a
particular VM size has a free-hours allowance. Budget alerts are not a hard cap.

## Deployed layout

- Dedicated small Ubuntu 24.04 x64 VM, one application instance.
- Public HTTPS on the VM's Azure DNS hostname, with nginx and Let's Encrypt.
- Waitress only on 127.0.0.1:8010. Port 8010 must not be public.
- Source under /opt/lambda-studio/MySolution, venv beside it.
- Migrated validated SQLite file at /var/lib/lambda-studio/library.sqlite.
- Hourly online backups at /var/backups/lambda-studio.
- systemd supervises the app, hourly backup and certificate renewal.
- Dedicated unprivileged lambdastudio account; 0700 data/backup directories.
- SSH restricted to the operator's public IP; HTTPS public, HTTP ACME/redirect.

The nginx proxy overwrites CF-Connecting-IP with its directly observed client
address. The existing authentication layer trusts that header only from a
loopback peer. This prevents internet clients from choosing a throttle key by
supplying their own header. The app still performs the same session, CSRF,
Origin, ownership and revision checks.

## Bootstrap sequence

1. Sign in privately using the official Azure CLI device-code flow.
2. Confirm the selected subscription is Azure for Students and its spending
   limit remains On. Inspect available VM SKUs, quota and current prices.
3. Provision a dedicated resource group/VM with an official Ubuntu 24.04 image,
   persistent managed disk, public DNS label and tightly scoped network rules.
   Keep SSH keys and Azure token caches outside source/submission.
4. Package MySolution source excluding databases, caches, installed dependencies
   and runtime files. Take a validated ONLINE SQLite backup from the laptop
   into its private runtime migration directory. Never copy an active WAL file
   as if it were a consistent backup or print account verifier contents.
5. Transfer the source package and backup over authenticated SSH. Verify the
   VM host key through Azure management before accepting it. Stage source at
   /opt/lambda-studio/MySolution and database at /var/lib/lambda-studio/library.sqlite.
   Never overwrite an existing nonempty cloud database without reconciling data.
6. Run `sudo python3 /opt/lambda-studio/MySolution/azure/bootstrap.py --domain <Azure-DNS-hostname>`.
7. Verify public HTTPS, unauthenticated 401, real password login, ownership,
   CSRF, real LAMBDA3, backup/restore, application restart and VM reboot.
   Repeat outside-network checks and keep new reports with distinct filenames.
8. Update current submission URLs/docs only after Azure passes. Preserve the
   historical laptop reports and original database. Stop laptop hosting only
   after the cloud service no longer depends on it.

The bootstrap script configures a dedicated host and requires pre-uploaded
source/database. It uses Ubuntu packages for nginx, certbot and Python venv,
then installs the pinned application requirements. It refuses missing input
rather than silently substituting an empty account store. HTTPS certificate
issuance must succeed before the application is exposed through nginx.

## Administration after deployment

```sh
sudo systemctl status lambda-studio
sudo systemctl restart lambda-studio
sudo systemctl start lambda-studio-backup.service
sudo systemctl list-timers lambda-studio-backup.timer certbot.timer
sudo journalctl -u lambda-studio --since today
```

Application restart revokes sessions/cursors; SQLite data persists. VM OS/data
disks must be retained across deployments and must not be ephemeral disks.
Backups on the same VM do not protect against deletion of all VM disks.
Download an access-restricted backup outside the VM before retiring resources.
When the professor's review ends, stop/deallocate resources and review disk/IP
charges before deleting the dedicated resource group. Do not delete anything
outside the assignment's group. Do not claim Azure uptime or test results until
they have been observed.
