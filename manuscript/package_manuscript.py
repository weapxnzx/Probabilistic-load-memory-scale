"""Bundle the editable manuscript with reproducible assets and provenance."""
import hashlib
import json
from pathlib import Path
import zipfile

P = Path(__file__).resolve().parent
EXCLUDE_PARTS = {'.cache', '__pycache__'}
EXCLUDE_SUFFIXES = {'.aux', '.out', '.log', '.pyc'}


def main():
    files = [p for p in sorted(P.rglob('*')) if p.is_file()
             and not any(part in EXCLUDE_PARTS for part in p.relative_to(P).parts)
             and p.suffix not in EXCLUDE_SUFFIXES
             and p.name != 'delivery_manifest.json']
    manifest = {'date':'2026-12-15','main_file':'main.tex','pdf':'main.pdf',
                'files':{str(p.relative_to(P)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}}
    m = P/'provenance/delivery_manifest.json'
    m.write_text(json.dumps(manifest,indent=2)+'\n')
    output = P.parent/'manuscript_release.zip'
    with zipfile.ZipFile(output,'w',zipfile.ZIP_DEFLATED) as z:
        for p in files+[m]:
            z.write(p, P.name/p.relative_to(P))
    with zipfile.ZipFile(output) as z:
        assert z.testzip() is None
    print(f'{output}: {output.stat().st_size} bytes; {len(files)+1} files.')


if __name__=='__main__':
    main()
