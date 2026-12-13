"""Compare private database snapshots without exposing records or verifiers."""
import argparse
from contextlib import closing
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('original'); parser.add_argument('cloud')
    parser.add_argument('--output',required=True)
    args=parser.parse_args()
    report={'time_utc':datetime.now(timezone.utc).isoformat()}
    with closing(sqlite3.connect(Path(args.original).resolve().as_uri()+'?mode=ro',uri=True)) as old, closing(sqlite3.connect(Path(args.cloud).resolve().as_uri()+'?mode=ro',uri=True)) as new:
        for table in ('accounts','records'):
            originals=old.execute(f'SELECT * FROM {table}').fetchall()
            migrated={row[0]:row for row in new.execute(f'SELECT * FROM {table}')}
            if not all(migrated.get(row[0])==row for row in originals):
                raise ValueError('An original database row is missing or differs in the cloud snapshot')
            report[table+'_preserved']=len(originals)
        report['all_original_rows_preserved']=True
        report['cloud_integrity_ok']=new.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
    Path(args.output).write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report,indent=2))


if __name__=='__main__': main()
