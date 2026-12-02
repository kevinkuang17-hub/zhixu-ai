"""Upload and submit an existing Chrome extension item using the Chrome Web Store API v2."""
import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

TOKEN_URL = "https://oauth2.googleapis.com/token"
API_ROOT = "https://chromewebstore.googleapis.com/v2"
UPLOAD_ROOT = "https://chromewebstore.googleapis.com/upload/v2"


def request(url, method="GET", headers=None, data=None, timeout=60):
    req = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            raw = response.read()
            return response.status, json.loads(raw.decode("utf-8")) if raw else {}
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", "replace")
        raise RuntimeError(f"Chrome Web Store API HTTP {exc.code}: {body[:1200]}") from None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("zip_file", type=Path)
    args = parser.parse_args()

    client_id = os.environ["CHROME_CLIENT_ID"]
    client_secret = os.environ["CHROME_CLIENT_SECRET"]
    refresh_token = os.environ["CHROME_REFRESH_TOKEN"]
    publisher_id = os.environ["CHROME_PUBLISHER_ID"]
    item_id = os.environ["CHROME_EXTENSION_ID"]

    if not args.zip_file.is_file():
        raise SystemExit("Extension ZIP does not exist")
    with zipfile.ZipFile(args.zip_file) as z:
        if z.testzip() is not None or "manifest.json" not in z.namelist():
            raise SystemExit("Extension ZIP is invalid")
        manifest = json.loads(z.read("manifest.json"))
    if not manifest.get("version"):
        raise SystemExit("Extension manifest version is missing")

    token_body = urllib.parse.urlencode({
        "client_id": client_id,
        "client_secret": client_secret,
        "refresh_token": refresh_token,
        "grant_type": "refresh_token",
    }).encode()
    _, token_response = request(TOKEN_URL, "POST", {
        "Content-Type": "application/x-www-form-urlencoded"
    }, token_body)
    access_token = token_response.get("access_token")
    if not access_token:
        raise SystemExit("Google OAuth did not return an access token")

    headers = {"Authorization": "Bearer " + access_token}
    resource = f"publishers/{publisher_id}/items/{item_id}"
    _, upload = request(f"{UPLOAD_ROOT}/{resource}:upload", "POST",
                        {**headers, "Content-Type": "application/zip"},
                        args.zip_file.read_bytes(), timeout=180)
    state = upload.get("uploadState", "")
    deadline = time.monotonic() + 600
    while state == "IN_PROGRESS" and time.monotonic() < deadline:
        time.sleep(15)
        _, status = request(f"{API_ROOT}/{resource}:fetchStatus", headers=headers)
        state = status.get("uploadState", "")
    if state not in ("SUCCEEDED", "SUCCESS"):
        raise SystemExit(f"Chrome Web Store upload did not succeed (state={state or 'unknown'})")

    _, submitted = request(f"{API_ROOT}/{resource}:publish", "POST",
        {**headers, "Content-Type": "application/json"},
        json.dumps({"publishType": "DEFAULT_PUBLISH", "blockOnWarnings": True}).encode())
    print(json.dumps({
        "extension_version": manifest["version"],
        "upload_state": state,
        "submission_state": submitted.get("state", "submitted"),
        "review_required": True,
    }, ensure_ascii=False))
    print("Submitted to Chrome Web Store review; approval/publication timing is controlled by Google.")


if __name__ == "__main__":
    try:
        main()
    except KeyError as exc:
        print(f"Missing required environment variable: {exc.args[0]}", file=sys.stderr)
        raise SystemExit(2)
