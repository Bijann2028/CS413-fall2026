"""Public single-process deployment supervisor. Runtime data stays outside submission.

Run from assigns/10: python -B -m MySolution.deploy --cloudflared /path/to/cloudflared
"""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import threading
import time

from .maintenance import backup


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--cloudflared',required=True)
    parser.add_argument('--runtime',default=str(Path.home()/'.lambda-studio'))
    parser.add_argument('--port',type=int,default=8010)
    parser.add_argument('--origin',help='Reuse an already-running or named tunnel HTTPS origin')
    args=parser.parse_args()
    runtime=Path(args.runtime).resolve(); runtime.mkdir(parents=True,exist_ok=True)
    os.chmod(runtime,0o700)
    tunnel=None; server=None
    try:
        origin=args.origin
        if not origin:
            tunnel=subprocess.Popen([args.cloudflared,'tunnel','--url',f'http://127.0.0.1:{args.port}',
                                     '--no-autoupdate','--protocol','http2'],stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT,text=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            for line in tunnel.stdout:
                match=re.search(r'https://[a-z0-9-]+\.trycloudflare\.com',line)
                if match:
                    origin=match.group(); break
            if not origin: raise RuntimeError('Tunnel failed to establish an HTTPS URL')
            # Drain provider logs without copying verbose connection details to application logs.
            def drain():
                for _ in tunnel.stdout:
                    pass
            threading.Thread(target=drain,daemon=True).start()
        env=dict(os.environ,STUDIO_ORIGIN=origin,STUDIO_DATABASE=str(runtime/'library.sqlite'))
        (runtime/'deployment.json').write_text(json.dumps({'origin':origin,'database':str(runtime/'library.sqlite'),
                                                         'started_at':datetime.now(timezone.utc).isoformat()}),encoding='utf-8')
        next_backup=time.monotonic()+60
        print(f'Public studio: {origin}',flush=True)
        print('Keep this supervisor and computer running for the review window.',flush=True)
        while True:
            if server is None or server.poll() is not None:
                server=subprocess.Popen([sys.executable,'-B','-m','MySolution','--port',str(args.port)],env=env,
                                        creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            if (runtime/'restart.request').exists():
                (runtime/'restart.request').unlink()
                server.terminate(); server.wait(timeout=15); server=None
            if time.monotonic()>=next_backup and (runtime/'library.sqlite').exists():
                stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%f')
                try:
                    backup(runtime/'library.sqlite',runtime/'backups'/f'library-{stamp}.sqlite')
                    print('Hourly backup validated.',flush=True)
                except Exception:
                    print('Backup failed. Check runtime storage and permissions.',flush=True)
                next_backup=time.monotonic()+3600
            if tunnel is not None and tunnel.poll() is not None:
                raise RuntimeError('Tunnel stopped. Restart the supervisor and update the documented URL.')
            time.sleep(1)
    finally:
        for process in (server,tunnel):
            if process and process.poll() is None:
                process.terminate(); process.wait(timeout=15)


if __name__=='__main__': main()
