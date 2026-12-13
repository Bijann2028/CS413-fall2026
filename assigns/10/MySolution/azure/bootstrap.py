"""Configure a dedicated Ubuntu 24.04 VM after uploading app and database.

Run as root: python3 bootstrap.py --domain <Azure public DNS name>.
Source must already be staged at /opt/lambda-studio/MySolution and a validated
database at /var/lib/lambda-studio/library.sqlite. No cloud credentials here.
"""
import argparse
import os
from pathlib import Path
import re
import subprocess


def run(*args):
    subprocess.run(args, check=True)


def write(path, body, mode=0o644):
    target=Path(path)
    target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text(body,encoding='utf-8')
    target.chmod(mode)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--domain',required=True)
    args=parser.parse_args()
    domain=args.domain
    if not re.fullmatch(r'[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?',domain) or '..' in domain:
        parser.error('Expected a public DNS hostname')
    if os.geteuid()!=0:
        parser.error('Run with sudo on the dedicated Azure VM')
    app=Path('/opt/lambda-studio/MySolution')
    database=Path('/var/lib/lambda-studio/library.sqlite')
    if not (app/'app.py').is_file() or not database.is_file():
        parser.error('Upload the application and validated database before bootstrapping')
    run('apt-get','update')
    run('apt-get','install','-y','python3-venv','nginx','certbot','ca-certificates')
    if subprocess.run(['id','-u','lambdastudio'],capture_output=True).returncode:
        run('useradd','--system','--home-dir','/var/lib/lambda-studio','--shell','/usr/sbin/nologin','lambdastudio')
    for directory in ['/var/lib/lambda-studio','/var/backups/lambda-studio']:
        Path(directory).mkdir(parents=True,exist_ok=True)
        Path(directory).chmod(0o700)
        run('chown','lambdastudio:lambdastudio',directory)
    database.chmod(0o600)
    run('chown','lambdastudio:lambdastudio',str(database))
    run('python3','-m','venv','/opt/lambda-studio/venv')
    python='/opt/lambda-studio/venv/bin/python'
    run(python,'-m','pip','install','-r',str(app/'requirements.txt'))
    run(python,'-B','-m','MySolution.maintenance','check',str(database))
    write('/etc/lambda-studio.env',f'STUDIO_ORIGIN=https://{domain}\nSTUDIO_DATABASE={database}\n',0o600)
    write('/etc/systemd/system/lambda-studio.service','''[Unit]
Description=CS413 authenticated LAMBDA studio
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=lambdastudio
Group=lambdastudio
WorkingDirectory=/opt/lambda-studio
EnvironmentFile=/etc/lambda-studio.env
Environment=PYTHONDONTWRITEBYTECODE=1
ExecStart=/opt/lambda-studio/venv/bin/python -B -m MySolution --port 8010
Restart=on-failure
RestartSec=3
UMask=0077
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
ReadWritePaths=/var/lib/lambda-studio
MemoryMax=768M
TasksMax=64

[Install]
WantedBy=multi-user.target
''')
    write('/etc/systemd/system/lambda-studio-backup.service','''[Unit]
Description=Validated online backup for LAMBDA studio
After=lambda-studio.service

[Service]
Type=oneshot
User=lambdastudio
Group=lambdastudio
WorkingDirectory=/opt/lambda-studio
ExecStart=/opt/lambda-studio/venv/bin/python -B /opt/lambda-studio/MySolution/azure/backup.py
UMask=0077
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
ReadWritePaths=/var/lib/lambda-studio /var/backups/lambda-studio
''')
    write('/etc/systemd/system/lambda-studio-backup.timer','''[Unit]
Description=Hourly LAMBDA studio backup

[Timer]
OnCalendar=hourly
Persistent=true
RandomizedDelaySec=60

[Install]
WantedBy=timers.target
''')
    challenge=Path('/var/www/lambda-acme')
    challenge.mkdir(parents=True,exist_ok=True)
    default=Path('/etc/nginx/sites-enabled/default')
    if default.is_symlink():
        default.unlink()  # Only the stock link on this dedicated VM, not its source config.
    config=Path('/etc/nginx/sites-available/lambda-studio')
    write(config,f'''server {{
    listen 80;
    server_name {domain};
    location /.well-known/acme-challenge/ {{ root /var/www/lambda-acme; }}
    location / {{ return 503; }}
}}
''')
    enabled=Path('/etc/nginx/sites-enabled/lambda-studio')
    if not enabled.exists():
        enabled.symlink_to(config)
    run('nginx','-t')
    run('systemctl','enable','--now','nginx')
    run('systemctl','reload','nginx')
    run('certbot','certonly','--non-interactive','--agree-tos','--register-unsafely-without-email',
        '--webroot','--webroot-path',str(challenge),'-d',domain)
    write(config,f'''server {{
    listen 80;
    server_name {domain};
    location /.well-known/acme-challenge/ {{ root /var/www/lambda-acme; }}
    location / {{ return 301 https://{domain}$request_uri; }}
}}
server {{
    listen 443 ssl;
    server_name {domain};
    access_log off;
    ssl_certificate /etc/letsencrypt/live/{domain}/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/{domain}/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;
    client_max_body_size 256k;
    location / {{
        proxy_pass http://127.0.0.1:8010;
        proxy_set_header Host $host;
        # Overwrite this trusted-loopback client header: never forward a supplied value.
        proxy_set_header CF-Connecting-IP $remote_addr;
        proxy_set_header X-Forwarded-Proto https;
        proxy_connect_timeout 5s;
        proxy_read_timeout 40s;
    }}
}}
''')
    # Certbot's apt timer renews certificates; reload nginx only after a renewal.
    hook=Path('/etc/letsencrypt/renewal-hooks/deploy/reload-lambda-nginx')
    write(hook,'#!/bin/sh\nset -eu\n/usr/bin/systemctl reload nginx\n',0o755)
    run('systemctl','daemon-reload')
    run('systemctl','enable','--now','lambda-studio.service','lambda-studio-backup.timer','certbot.timer')
    run('systemctl','start','lambda-studio-backup.service')
    run('nginx','-t')
    run('systemctl','reload','nginx')
    print(f'Configured HTTPS studio at https://{domain}. Verify before retiring the laptop deployment.')


if __name__=='__main__':
    os.chdir('/opt/lambda-studio')
    main()
