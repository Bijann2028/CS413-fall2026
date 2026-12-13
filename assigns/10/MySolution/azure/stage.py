"""Stage a verified source archive and SQLite snapshot on a NEW cloud host."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import sqlite3
from contextlib import closing
import tarfile


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--archive',required=True)
    parser.add_argument('--sha256',required=True)
    parser.add_argument('--database',required=True)
    args=parser.parse_args()
    if os.geteuid()!=0:
        parser.error('Run with sudo on the new dedicated VM')
    archive=Path(args.archive).resolve(strict=True)
    snapshot=Path(args.database).resolve(strict=True)
    if hashlib.sha256(archive.read_bytes()).hexdigest()!=args.sha256:
        raise ValueError('Source archive checksum does not match')
    with closing(sqlite3.connect(snapshot.as_uri()+'?mode=ro',uri=True)) as conn:
        if conn.execute('PRAGMA integrity_check').fetchone()[0]!='ok' or conn.execute('PRAGMA foreign_key_check').fetchall():
            raise ValueError('Snapshot integrity check failed')
        if conn.execute('PRAGMA user_version').fetchone()[0]!=1:
            raise ValueError('Unsupported snapshot schema')
    target=Path('/opt/lambda-studio')
    database=Path('/var/lib/lambda-studio/library.sqlite')
    if (target/'MySolution').exists() or database.exists():
        raise ValueError('Existing cloud application/data found. Reconcile before replacing anything.')
    target.mkdir(parents=True,exist_ok=True)
    with tarfile.open(archive,'r:gz') as source:
        for member in source.getmembers():
            destination=(target/member.name).resolve()
            if not member.isfile() or not destination.is_relative_to(target/'MySolution'):
                raise ValueError('Unexpected archive entry')
        source.extractall(target,filter='data')
    # Uploaded permissions are normalized for the unprivileged service account.
    for path in (target/'MySolution').rglob('*'):
        path.chmod(0o755 if path.is_dir() else 0o644)
    (target/'MySolution').chmod(0o755)
    database.parent.mkdir(parents=True,exist_ok=True)
    database.parent.chmod(0o700)
    shutil.copyfile(snapshot,database)
    database.chmod(0o600)
    print('Source checksum and SQLite integrity verified; new cloud application staged.')


if __name__=='__main__': main()
