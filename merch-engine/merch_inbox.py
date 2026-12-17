"""Append approved artwork/phrases from any device to a private R2 inbox via rclone.
The identical folder layout is used on Android, Windows and the runner.
"""
import argparse
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory

BRANDS = {'linehaul': 'public', 'pfg': 'pfg'}
THEMES = ('casual', 'evergreen', 'holiday')
EXTS = {'.png', '.webp', '.jpg', '.jpeg', '.txt'}


def init(root):
    for brand in BRANDS:
        for theme in THEMES:
            folder = root / brand / theme
            folder.mkdir(parents=True, exist_ok=True)
            (folder / 'phrases.txt').touch(exist_ok=True)


def stage(root, target):
    count = 0
    for brand in BRANDS:
        for theme in THEMES:
            folder = root / brand / theme
            if not folder.exists():
                continue
            for src in sorted(folder.rglob('*')):
                if not src.is_file() or src.is_symlink() or src.suffix.lower() not in EXTS or not src.stat().st_size:
                    continue
                part = src.relative_to(folder)
                # Holiday subdirectories may name the event, e.g. christmas.
                tags = [re.sub(r'[^a-z0-9-]', '-', p.lower()) for p in part.parts[:-1] if theme == 'holiday' or p.lower() in ('artwork','finished')]
                digest = hashlib.sha256(src.read_bytes()).hexdigest()
                safe = re.sub(r'[^a-zA-Z0-9_-]', '-', src.stem)[:56]
                dst = target.joinpath(brand, theme, *tags, f'{digest}-{safe}{src.suffix.lower()}')
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src, dst)
                count += 1
    return count


def read_inbox(root, audience, event_keys):
    assets, phrases = {}, {}
    brand = next(b for b, a in BRANDS.items() if a == audience)
    for theme in THEMES:
        assets[theme], phrases[theme] = [], []
        folder = root / brand / theme
        if not folder.is_dir(): continue
        seen = set()
        # Explicit finished/artwork overrides take precedence over older flat copies.
        def priority(path):
            parts = path.relative_to(folder).parts[:-1]
            return (0 if 'finished' in parts else 1 if 'artwork' in parts else 2, str(path))
        for path in sorted(folder.rglob('*'), key=priority):
            if not path.is_file(): continue
            sub = path.relative_to(folder).parts[:-1]
            events = [part for part in sub if part not in ('artwork','finished')]
            if theme == 'holiday' and events and events[0] not in event_keys: continue
            if path.suffix.lower() not in EXTS: continue
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            if digest in seen: continue
            seen.add(digest)
            if path.suffix.lower() == '.txt':
                phrases[theme].extend(line.strip() for line in path.read_text(encoding='utf-8-sig', errors='replace').splitlines() if line.strip() and not line.lstrip().startswith('#'))
            else:
                title = re.sub(r'^[a-f0-9]{64}-', '', path.stem).replace('-', ' ')
                lettering = '__finished__' if 'finished' in sub else None if 'artwork' in sub else '__ocr__'
                assets[theme].append((path, lettering, title or 'Approved artwork'))
    return assets, phrases


def fetch_inbox(root):
    obj = os.getenv('MERCH_INBOX_OBJECT') or ''
    if not obj and os.getenv('LINEHAUL_ARTWORK_R2_OBJECT'):
        obj = os.environ['LINEHAUL_ARTWORK_R2_OBJECT'].split('/')[0] + '/merch-inbox-v2'
    if not obj: return
    account = os.environ['LINEHAUL_ARTWORK_R2_ACCOUNT']
    if not re.fullmatch(r'[a-f0-9]{32}', account) or not re.fullmatch(r'[a-z0-9-]+/[a-zA-Z0-9_/-]+', obj):
        raise ValueError('Invalid private R2 inbox configuration')
    subprocess.run(['aws','--endpoint-url',f'https://{account}.r2.cloudflarestorage.com','--region','auto','s3','sync',f's3://{obj}/',str(root),'--only-show-errors'],check=True,timeout=300)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path)
    p.add_argument('--init',action='store_true')
    p.add_argument('--remote',help='Private rclone remote and path, e.g. merch:bucket/merch-inbox-v2')
    args = p.parse_args()
    init(args.root)
    if args.init: return
    if not args.remote or ':' not in args.remote: p.error('Configure a private rclone remote first, then supply --remote')
    with TemporaryDirectory() as tmp:
        count = stage(args.root, Path(tmp))
        if count:
            subprocess.run(['rclone','copy',tmp,args.remote,'--ignore-existing'],check=True)
        print(f'Scanned {count} files; new content uploaded without deleting old assets.')

if __name__ == '__main__': main()
