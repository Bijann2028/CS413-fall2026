"""Export a validated private backup and nonsecret service status on the Azure VM."""
import argparse
from contextlib import closing
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import pwd
import sqlite3
import subprocess
import sys

sys.path.insert(0,'/opt/lambda-studio')
from MySolution.maintenance import backup


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--export-backup',required=True)
    args=parser.parse_args()
    if os.geteuid()!=0:
        parser.error('Run with sudo')
    destination=Path(args.export_backup).resolve()
    allowed=Path('/home/azureuser/migration').resolve()
    if not destination.is_relative_to(allowed):
        parser.error('Backup export must remain in the private migration directory')
    backup('/var/lib/lambda-studio/library.sqlite',destination)
    owner=pwd.getpwnam('azureuser')
    os.chown(destination,owner.pw_uid,owner.pw_gid)
    with closing(sqlite3.connect(destination)) as conn:
        report={'time_utc':datetime.now(timezone.utc).isoformat(),
                'accounts':conn.execute('SELECT count(*) FROM accounts').fetchone()[0],
                'records':conn.execute('SELECT count(*) FROM records').fetchone()[0],
                'integrity':'ok','schema_version':conn.execute('PRAGMA user_version').fetchone()[0]}
    report['services']={name:subprocess.run(['systemctl','is-active',name],capture_output=True,text=True).stdout.strip()
                        for name in ['lambda-studio','nginx','lambda-studio-backup.timer','certbot.timer']}
    report['boot_id']=Path('/proc/sys/kernel/random/boot_id').read_text().strip()
    report['backup_files']=len(list(Path('/var/backups/lambda-studio').glob('library-*.sqlite')))
    report['database_mode']=oct(Path('/var/lib/lambda-studio/library.sqlite').stat().st_mode & 0o777)
    nginx=Path('/etc/nginx/sites-available/lambda-studio').read_text()
    report['proxy_overwrites_client_header']='proxy_set_header CF-Connecting-IP $remote_addr;' in nginx
    listeners=subprocess.run(['ss','-ltn'],capture_output=True,text=True,check=True).stdout.splitlines()
    app_listeners=[line for line in listeners if ':8010 ' in line]
    report['application_loopback_only']=bool(app_listeners) and all('127.0.0.1:8010' in line for line in app_listeners)
    print(json.dumps(report,indent=2))


if __name__=='__main__': main()
