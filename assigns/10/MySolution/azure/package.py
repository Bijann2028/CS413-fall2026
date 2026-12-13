"""Package submission source only; never include database files or credentials."""
import argparse
import hashlib
import json
from pathlib import Path
import tarfile


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('output')
    args=parser.parse_args()
    source=Path(__file__).resolve().parents[1]
    output=Path(args.output).resolve()
    if output.is_relative_to(source) or output.exists():
        parser.error('Choose a new output archive outside MySolution')
    output.parent.mkdir(parents=True,exist_ok=True)
    files=[]
    for item in sorted(source.rglob('*')):
        relative=item.relative_to(source)
        if not item.is_file() or any(part in {'__pycache__','.venv','node_modules','runtime','tools','.git','azure-session'} for part in relative.parts):
            continue
        if item.is_symlink():
            raise ValueError('Source package cannot contain symlinks')
        name=item.name.lower()
        if (name.startswith('.env') or name.endswith(('.pyc','.sqlite','.sqlite-wal','.sqlite-shm','.db','.db-wal','.db-shm','.pem','.key','.log','.tar.gz'))):
            continue
        files.append((item,relative))
    with tarfile.open(output,'x:gz') as archive:
        for item,relative in files:
            archive.add(item,arcname=str(Path('MySolution')/relative),recursive=False)
    manifest={'files':len(files),'sha256':hashlib.sha256(output.read_bytes()).hexdigest(),
              'contents':[str(relative).replace('\\','/') for _,relative in files]}
    output.with_suffix(output.suffix+'.manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    print(f'Packaged {len(files)} source files. SHA256: {manifest["sha256"]}')


if __name__=='__main__': main()
