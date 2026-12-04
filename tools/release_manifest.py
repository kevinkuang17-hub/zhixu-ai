"""Generate a release manifest from actual build files; reject mismatches."""
import argparse
import base64
import hashlib
import json
import re
import zipfile
from pathlib import Path


def digest(path, algorithm):
    h = hashlib.new(algorithm)
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h


def one(root, pattern):
    files = list(root.glob(pattern))
    if len(files) != 1 or not files[0].is_file():
        raise ValueError(f'Expected exactly one {pattern}')
    return files[0]


def generate(root):
    win = one(root / 'windows', 'ZhixuAI-Setup-*-x64.exe')
    chrome = one(root / 'chrome', 'zhixu-ai-chrome-extension-v*.zip')
    website_intelligence = one(root / 'chrome', 'zhixu-ai-website-intelligence-extension-v*.zip')
    metadata = (root / 'windows' / 'latest.yml').read_text(encoding='utf-8')
    # electron-builder emits these top-level fields; fail closed on other formats.
    fields = {}
    for line in metadata.splitlines():
        if line[:1].isspace():
            continue
        m = re.fullmatch(r'(version|path|sha512):\s*([A-Za-z0-9._+/=-]+)', line)
        if m:
            if m[1] in fields:
                raise ValueError('Duplicate update metadata field')
            fields[m[1]] = m[2]
    version = fields.get('version', '')
    if not re.fullmatch(r'\d+\.\d+\.\d+', version):
        raise ValueError('Invalid Windows version')
    if fields.get('path') != win.name or win.name != f'ZhixuAI-Setup-{version}-x64.exe':
        raise ValueError('Installer filename mismatch')
    if fields.get('sha512') != base64.b64encode(digest(win, 'sha512').digest()).decode():
        raise ValueError('Installer SHA512 mismatch')
    with zipfile.ZipFile(chrome) as z:
        if z.testzip() is not None:
            raise ValueError('Corrupted Chrome ZIP')
        manifest = json.loads(z.read('manifest.json'))
    cv = manifest['version']
    if not re.fullmatch(r'\d+(?:\.\d+){2,3}', cv):
        raise ValueError('Invalid Chrome version')
    def info(p, v):
        return dict(file=p.name, version=v, size=p.stat().st_size, sha256=digest(p, 'sha256').hexdigest())
    return dict(
        windows=info(win, version),
        chrome=extension_info(chrome, 'Chrome grading extension'),
        website_intelligence=extension_info(website_intelligence, 'Website Intelligence extension'),
    )


def verify(root):
    root = Path(root)
    manifest_path = root / 'release.json'
    try:
        stored = json.loads(manifest_path.read_text(encoding='utf-8'))
    except (OSError, ValueError) as exc:
        raise ValueError('Missing or invalid release.json') from exc
    actual = generate(root)
    if stored != actual:
        raise ValueError('Release manifest does not match the build artifacts')
    return True


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('root', type=Path)
    parser.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    if args.verify:
        verify(args.root)
        print('Release manifest and all artifact hashes verified.')
    else:
        report = generate(args.root)
        path = args.root / 'release.json'
        path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        print(path)
