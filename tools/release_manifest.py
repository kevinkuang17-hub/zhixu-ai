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
        inventory = sorted(p.name for p in root.iterdir()) if root.is_dir() else []
        raise ValueError(
            f'Expected exactly one {pattern} under {root.resolve()}; '
            f'found {len(files)} matches; directory entries={inventory[:80]}'
        )
    return files[0]


def file_info(path, version):
    return dict(
        file=path.name,
        version=version,
        size=path.stat().st_size,
        sha256=digest(path, 'sha256').hexdigest(),
    )


def extension_info(path, label):
    with zipfile.ZipFile(path) as archive:
        if archive.testzip() is not None:
            raise ValueError(f'Corrupted {label} ZIP')
        manifest = json.loads(archive.read('manifest.json'))
    version = manifest.get('version', '')
    if not isinstance(version, str) or not re.fullmatch(r'\d+(?:\.\d+){2,3}', version):
        raise ValueError(f'Invalid {label} version')
    return file_info(path, version)


def generate(root):
    win = one(root / 'windows', 'ZhixuAI-Setup-*-x64.exe')
    chrome = one(root / 'chrome', 'zhixu-ai-chrome-extension-v*.zip')
    website_intelligence = one(root / 'chrome', 'zhixu-ai-website-intelligence-extension-v*.zip')
    metadata = (root / 'windows' / 'latest.yml').read_text(encoding='utf-8')
    fields = {}
    for line in metadata.splitlines():
        if line[:1].isspace():
            continue
        match = re.fullmatch(r'(version|path|sha512):\s*([A-Za-z0-9._+/=-]+)', line)
        if match:
            if match[1] in fields:
                raise ValueError('Duplicate update metadata field')
            fields[match[1]] = match[2]
    version = fields.get('version', '')
    if not re.fullmatch(r'\d+\.\d+\.\d+', version):
        raise ValueError('Invalid Windows version')
    if fields.get('path') != win.name or win.name != f'ZhixuAI-Setup-{version}-x64.exe':
        raise ValueError('Installer filename mismatch')
    if fields.get('sha512') != base64.b64encode(digest(win, 'sha512').digest()).decode():
        raise ValueError('Installer SHA512 mismatch')
    return dict(
        windows=file_info(win, version),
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
