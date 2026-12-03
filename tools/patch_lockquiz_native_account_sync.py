#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Patch the LockQuiz 2.99 native updater bundle for account/profile sync.

Usage:
  python tools/patch_lockquiz_native_account_sync.py LockQuiz-update-2.99.zip LockQuiz-update-2.100.zip

The input may be the 2.99 updater ZIP itself or an outer archive containing
bundled_updates/LockQuiz-update-2.99.zip. The patch is intentionally narrow:
persist the server's account_sync snapshot/revision in the native client's
existing remote view and bump the updater version. Passwords and API/device
secrets are never copied into the view.
"""
import argparse
import hashlib
import io
import json
import zipfile
from pathlib import Path

INNER_CANDIDATES = (
    "lockquiz-system/bundled_updates/LockQuiz-update-2.99.zip",
    "bundled_updates/LockQuiz-update-2.99.zip",
)
SCHOOL_PET_URL_ANCHOR = '''            "school_pet_url": {k: (v or {}).get("view_url") for k, v in (js.get("school_pets") or {}).items()
                               if isinstance(v, dict) and (v or {}).get("view_url")},'''


def replace_once(source, old, new, label):
    count = source.count(old)
    if count != 1:
        raise RuntimeError("%s: expected one anchor, found %d" % (label, count))
    return source.replace(old, new, 1)


def patch_remote(source):
    addition = SCHOOL_PET_URL_ANCHOR + '''
            # Account/profile snapshot is server-authoritative and contains no credentials.
            "account_sync": js.get("account_sync") or {},
            "account_sync_revision": int((js.get("account_sync") or {}).get("sync_revision") or 0),'''
    return replace_once(source, SCHOOL_PET_URL_ANCHOR, addition, "remote.py account-sync persistence")


def patch_config(source):
    return replace_once(source, 'APP_VERSION = "2.99"', 'APP_VERSION = "2.100"', "config.py version")


def _read_source(source_zip):
    source_zip = Path(source_zip)
    with zipfile.ZipFile(source_zip) as outer:
        names = set(outer.namelist())
        if {"manifest.json", "remote.py", "config.py", "lqmain.py"}.issubset(names):
            return {name: outer.read(name) for name in names if name != "manifest.json"}, outer.read("manifest.json")
        inner_name = next((name for name in INNER_CANDIDATES if name in names), None)
        if not inner_name:
            raise RuntimeError("No supported LockQuiz 2.99 updater bundle in source ZIP")
        inner_bytes = outer.read(inner_name)
    with zipfile.ZipFile(io.BytesIO(inner_bytes)) as inner:
        names = set(inner.namelist())
        if not {"manifest.json", "remote.py", "config.py", "lqmain.py"}.issubset(names):
            raise RuntimeError("Updater bundle missing required files")
        return ({name: inner.read(name) for name in names if name != "manifest.json"},
                inner.read("manifest.json"))


def _verify_source(files, manifest):
    if manifest.get("version") != "2.99":
        raise RuntimeError("Expected LockQuiz updater version 2.99")
    expected = manifest.get("files")
    if not isinstance(expected, dict) or set(expected) != set(files):
        raise RuntimeError("Source manifest file list mismatch")
    for name, data in files.items():
        if expected.get(name) != hashlib.sha256(data).hexdigest():
            raise RuntimeError("Source checksum mismatch: " + name)
        if name.endswith(".py"):
            compile(data.decode("utf-8"), name, "exec")


def build(source_zip, output_zip):
    files, manifest_bytes = _read_source(source_zip)
    manifest = json.loads(manifest_bytes.decode("utf-8"))
    _verify_source(files, manifest)
    for required in ("remote.py", "lockscreen.py", "config.py", "lqmain.py"):
        if required not in files:
            raise RuntimeError("Updater bundle missing " + required)
    files["remote.py"] = patch_remote(files["remote.py"].decode("utf-8")).encode("utf-8")
    files["config.py"] = patch_config(files["config.py"].decode("utf-8")).encode("utf-8")
    manifest["version"] = "2.100"
    manifest["files"] = {
        name: hashlib.sha256(data).hexdigest()
        for name, data in sorted(files.items())
    }
    new_manifest = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    output_zip = Path(output_zip)
    output_zip.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as out:
        for name in sorted(files):
            out.writestr(name, files[name])
        out.writestr("manifest.json", new_manifest)
    with zipfile.ZipFile(output_zip) as check:
        checked = json.loads(check.read("manifest.json").decode("utf-8"))
        if checked.get("version") != "2.100":
            raise RuntimeError("Output version mismatch")
        if set(checked.get("files") or {}) != set(check.namelist()) - {"manifest.json"}:
            raise RuntimeError("Output manifest file list mismatch")
        for name in check.namelist():
            if name == "manifest.json":
                continue
            data = check.read(name)
            if checked["files"].get(name) != hashlib.sha256(data).hexdigest():
                raise RuntimeError("Output checksum mismatch: " + name)
            if name.endswith(".py"):
                compile(data.decode("utf-8"), name, "exec")
    return {
        "path": str(output_zip),
        "size_bytes": output_zip.stat().st_size,
        "sha256": hashlib.sha256(output_zip.read_bytes()).hexdigest(),
        "file_count": len(files),
        "version": "2.100",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source_zip")
    parser.add_argument("output_zip")
    args = parser.parse_args()
    print(json.dumps(build(args.source_zip, args.output_zip), ensure_ascii=False, indent=2))
