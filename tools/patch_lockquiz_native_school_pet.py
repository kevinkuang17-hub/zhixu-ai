#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build LockQuiz 2.99 with Zhixu's read-only school-pet bridge.

Usage:
  python tools/patch_lockquiz_native_school_pet.py lockquiz-system-1.4.9.zip LockQuiz-update-2.99.zip

The script updates only remote.py, lockscreen.py and config.py inside the
existing flat LockQuiz updater bundle. It verifies the manifest hashes and
Python syntax before writing the output. It never deploys or changes a PC.
"""
import argparse
import hashlib
import io
import json
import zipfile
from pathlib import Path

INNER_CANDIDATES = (
    "lockquiz-system/bundled_updates/LockQuiz-update-2.98.zip",
    "bundled_updates/LockQuiz-update-2.98.zip",
)


def replace_once(source, old, new, label):
    count = source.count(old)
    if count != 1:
        raise RuntimeError("%s: expected one anchor, found %d" % (label, count))
    return source.replace(old, new, 1)


def patch_remote(source):
    anchor = '            "pet": js.get("pet") or {},'
    addition = anchor + """
            # Zhixu school-pet data is separate from legacy family-pet data.
            "school_pets": js.get("school_pets") or {},
            "school_pet_url": {k: (v or {}).get("view_url") for k, v in (js.get("school_pets") or {}).items()
                               if isinstance(v, dict) and (v or {}).get("view_url")},"""
    return replace_once(source, anchor, addition, "remote.py school-pet persistence")


def patch_lockscreen(source):
    anchor = '            pk = (view_.get("pet") or {}).get(m["name"]) or {}'
    source = replace_once(source, anchor, anchor + '\n            school_pk = (view_.get("school_pets") or {}).get(m["name"]) or {}',
                          "lockscreen.py school-pet lookup")
    anchor = '            tk.Label(nm, text=m.get("grade") or "", bg=CARD2, fg=SUB, font=(FONT, self.fs - 2), anchor="w").pack(fill="x")'
    addition = anchor + """
            if school_pk:
                _school_emoji = {"cat": "🐱", "fox": "🦊", "panda": "🐼", "rabbit": "🐰",
                                 "unicorn": "🦄", "whale": "🐳", "dragon": "🐉", "deer": "🦌"}.get(
                                     school_pk.get("pet_code"), "🐾")
                _school_level = max(1, min(50, int(school_pk.get("level") or 1)))
                _school_exp = max(0, int(school_pk.get("experience") or 0))
                tk.Label(nm, text="🏫 学校伙伴：%s %s · Lv.%d · %d 经验" % (
                    _school_emoji, str(school_pk.get("pet_name") or "小伙伴")[:20],
                    _school_level, _school_exp), bg=CARD2, fg="#2563EB",
                    font=(FONT, self.fs - 4), anchor="w").pack(fill="x")"""
    source = replace_once(source, anchor, addition, "lockscreen.py school-pet card")
    anchor = '            if has_mat:                                  # ★ 2.45 点开在受控窗口里看（翻页 / 放大 / 横竖版自动排），不下载'
    addition = """            if (view_.get("school_pet_url") or {}).get(m["name"]):
                acts.append(("🏫 学校 AI 宠物", lambda m=m: self._open_checkin(
                    m["name"], key="school_pet_url", title="学校 AI 宠物",
                    back_text="✕ 返回锁屏", done_msg=""), "#2563EB"))
""" + anchor
    return replace_once(source, anchor, addition, "lockscreen.py school-pet view button")


def patch_config(source):
    return replace_once(source, 'APP_VERSION = "2.98"', 'APP_VERSION = "2.99"', "config.py version")


def build(source_zip, output_zip):
    source_zip, output_zip = Path(source_zip), Path(output_zip)
    with zipfile.ZipFile(source_zip) as outer:
        inner_name = next((n for n in INNER_CANDIDATES if n in outer.namelist()), None)
        if not inner_name:
            raise RuntimeError("No supported LockQuiz 2.98 updater bundle in source ZIP")
        inner_bytes = outer.read(inner_name)
    with zipfile.ZipFile(io.BytesIO(inner_bytes)) as inner:
        names = inner.namelist()
        if "manifest.json" not in names or "lqmain.py" not in names:
            raise RuntimeError("Updater bundle missing manifest.json or lqmain.py")
        files = {n: inner.read(n) for n in names if n != "manifest.json"}
        manifest = json.loads(inner.read("manifest.json").decode("utf-8"))
    for required in ("remote.py", "lockscreen.py", "config.py", "lqmain.py"):
        if required not in files:
            raise RuntimeError("Updater bundle missing " + required)
    files["remote.py"] = patch_remote(files["remote.py"].decode("utf-8")).encode("utf-8")
    files["lockscreen.py"] = patch_lockscreen(files["lockscreen.py"].decode("utf-8")).encode("utf-8")
    files["config.py"] = patch_config(files["config.py"].decode("utf-8")).encode("utf-8")
    manifest["version"] = "2.99"
    manifest["files"] = {n: hashlib.sha256(data).hexdigest() for n, data in sorted(files.items())}
    manifest_bytes = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    output_zip.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as out:
        for name in sorted(files):
            out.writestr(name, files[name])
        out.writestr("manifest.json", manifest_bytes)
    with zipfile.ZipFile(output_zip) as check:
        checked = json.loads(check.read("manifest.json").decode("utf-8"))
        if checked.get("version") != "2.99" or set(checked.get("files") or {}) != set(check.namelist()) - {"manifest.json"}:
            raise RuntimeError("Updater manifest does not match package")
        for name in check.namelist():
            if name == "manifest.json":
                continue
            data = check.read(name)
            if checked["files"].get(name) != hashlib.sha256(data).hexdigest():
                raise RuntimeError("Checksum mismatch: " + name)
            if name.endswith(".py"):
                compile(data.decode("utf-8"), name, "exec")
    return {"path": str(output_zip), "size_bytes": output_zip.stat().st_size,
            "sha256": hashlib.sha256(output_zip.read_bytes()).hexdigest(), "file_count": len(files)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source_zip")
    parser.add_argument("output_zip")
    args = parser.parse_args()
    print(json.dumps(build(args.source_zip, args.output_zip), ensure_ascii=False, indent=2))
