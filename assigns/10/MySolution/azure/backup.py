"""Systemd's hourly backup entry point. Password verifiers stay in restricted files."""
from datetime import datetime, timezone
from pathlib import Path
import sys

sys.path.insert(0,'/opt/lambda-studio')
from MySolution.maintenance import backup


if __name__=='__main__':
    stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    destination=Path('/var/backups/lambda-studio')/f'library-{stamp}.sqlite'
    backup('/var/lib/lambda-studio/library.sqlite',destination)
    print('Validated SQLite backup created.')
