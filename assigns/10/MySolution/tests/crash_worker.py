"""Test-only controlled process death at real SQLite commit boundaries."""
import os
import sys
from MySolution.storage import SQLiteStore
from MySolution.database import Database

if __name__=='__main__':
    path, record_id, stage = sys.argv[1:]
    root=SQLiteStore(path)
    with root.connect() as conn:
        owner=conn.execute('SELECT owner_id FROM records WHERE id=?',(record_id,)).fetchone()[0]
    root.fault=lambda point: os._exit(73) if point==stage else None
    Database(root.scoped(owner)).update('programs',record_id,{'name':'Arithmetic','source':'99'},'"1"')
