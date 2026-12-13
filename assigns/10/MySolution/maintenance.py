"""Offline integrity/restore and online SQLite backup, with no secret output."""
from contextlib import closing
import argparse
import os
from pathlib import Path
import sqlite3


def integrity(path):
    path=Path(path).resolve(strict=True)
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True)) as conn:
        if conn.execute('PRAGMA integrity_check').fetchall()!=[('ok',)] or conn.execute('PRAGMA foreign_key_check').fetchall():
            raise ValueError('Database integrity check failed')
        if conn.execute('PRAGMA user_version').fetchone()[0]!=1:
            raise ValueError('Unsupported schema version')
        if {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}!={'accounts','records'}:
            raise ValueError('Unexpected schema')


def backup(source,destination):
    source=Path(source).resolve(strict=True); destination=Path(destination).resolve()
    if source==destination or destination.exists():
        raise ValueError('Choose a new backup path outside the live file')
    destination.parent.mkdir(parents=True,exist_ok=True)
    with closing(sqlite3.connect(source.as_uri()+'?mode=ro',uri=True)) as live, closing(sqlite3.connect(destination)) as saved:
        live.backup(saved)
    os.chmod(destination,0o600)
    integrity(destination)


def restore(source,destination):
    # Restore to a NEW file. Stop the service before selecting this file as live.
    integrity(source)
    backup(source,destination)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('operation',choices=['backup','restore','check','benchmark'])
    parser.add_argument('source',nargs='?'); parser.add_argument('destination',nargs='?')
    args=parser.parse_args()
    if args.operation=='benchmark':
        from .auth import HASHER
        import secrets,time,statistics
        timings=[]
        for _ in range(7):
            secret=secrets.token_urlsafe(24); start=time.perf_counter(); verifier=HASHER.hash(secret)
            HASHER.verify(verifier,secret); timings.append((time.perf_counter()-start)*1000)
        print(f'Argon2id m=19456 KiB t=2 p=1; hash+verify median {statistics.median(timings):.1f} ms (7 samples)')
    elif args.operation=='check': integrity(args.source); print('Integrity and schema: OK')
    else:
        if not args.source or not args.destination: parser.error('source and new destination required')
        (backup if args.operation=='backup' else restore)(args.source,args.destination)
        print('Validated database copy created. Restrict access to its directory.')


if __name__=='__main__': main()

