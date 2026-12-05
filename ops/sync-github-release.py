#!/usr/bin/env python3
"""Fetch latest GitHub client release, verify it, then publish to static/updates.
Run: python3 ops/sync-github-release.py
No database changes or application restart are needed.
"""
import json, os, re, shutil, subprocess, sys, tempfile, urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
REPO=os.environ.get("ZHIXU_GITHUB_REPOSITORY","kevinkuang17-hub/zhixu-ai")
UA="Zhixu-AI-Release-Sync/1.0"
def fetch(url,path):
    req=urllib.request.Request(url,headers={"User-Agent":UA,"Accept":"application/octet-stream"})
    with urllib.request.urlopen(req,timeout=120) as src,path.open("wb") as dst: shutil.copyfileobj(src,dst)
def main():
    req=urllib.request.Request("https://api.github.com/repos/"+REPO+"/releases/latest",headers={"User-Agent":UA,"Accept":"application/vnd.github+json"})
    with urllib.request.urlopen(req,timeout=25) as f: release=json.load(f)
    tag=str(release.get("tag_name",""))
    if not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+",tag): raise RuntimeError("Invalid latest release tag")
    assets={a.get("name"):a.get("browser_download_url") for a in release.get("assets",[])}
    if not assets.get("release.json"): raise RuntimeError("Release has no release.json")
    temp=Path(tempfile.mkdtemp(prefix="zhixu-release-")); stage=temp/tag
    (stage/"windows").mkdir(parents=True); (stage/"chrome").mkdir()
    try:
        fetch(assets["release.json"],stage/"release.json")
        manifest=json.loads((stage/"release.json").read_text(encoding="utf-8"))
        required={"windows":[manifest["windows"]["file"],"latest.yml"],"chrome":[manifest["chrome"]["file"],manifest["website_intelligence"]["file"]]}
        for kind,names in required.items():
            for name in names:
                if not isinstance(name,str) or Path(name).name!=name or not assets.get(name): raise RuntimeError("Missing or unsafe release asset: "+str(name))
                fetch(assets[name],stage/kind/name)
        for name in [manifest["windows"]["file"]+".blockmap",manifest["windows"]["file"]+".sha256","SHA256SUMS.txt"]:
            if assets.get(name): fetch(assets[name],stage/"windows"/name)
        subprocess.run([sys.executable,str(ROOT/"tools/release_manifest.py"),str(stage),"--verify"],check=True)
        dest=ROOT/"static/updates"
        for kind in ("windows","chrome"):
            (dest/kind).mkdir(parents=True,exist_ok=True)
            for src in (stage/kind).iterdir():
                tmp=dest/kind/(src.name+".tmp"); shutil.copy2(src,tmp); os.replace(tmp,dest/kind/src.name)
        tmp=dest/"release.json.tmp"; shutil.copy2(stage/"release.json",tmp); os.replace(tmp,dest/"release.json")
        print("Published "+tag+": Windows "+manifest["windows"]["version"]+" / Chrome "+manifest["chrome"]["version"])
        print("All hashes verified; release.json switched last. No restart required.")
    finally: shutil.rmtree(temp,ignore_errors=True)
if __name__=="__main__":
    try: main()
    except Exception as exc: print("Release sync failed: "+str(exc),file=sys.stderr); sys.exit(1)
