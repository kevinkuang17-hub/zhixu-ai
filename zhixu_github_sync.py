"""Bounded GitHub REST helpers for engineering governance synchronization."""
import json
import re
import urllib.error
import urllib.request
from datetime import datetime
from urllib.parse import urlparse


MAX_RESPONSE_BYTES = 1024 * 1024
REQUEST_TIMEOUT_SECONDS = 8
_REPOSITORY = re.compile(r"[A-Za-z0-9_.-]{1,100}/[A-Za-z0-9_.-]{1,100}")
_SHA = re.compile(r"[0-9a-fA-F]{40,64}")


def fetch_github_json(repository, path, token="", opener=None):
    """Fetch JSON only from api.github.com using validated repository and bounded I/O."""
    if not isinstance(repository, str) or not _REPOSITORY.fullmatch(repository):
        raise ValueError("invalid_github_repo")
    if not isinstance(path, str) or not path.startswith("/") or path.startswith("//"):
        raise ValueError("invalid_github_api_path")
    if any(ord(char) < 32 for char in path):
        raise ValueError("invalid_github_api_path")

    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "Zhixu-AI-Engineering-Governance",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if token:
        headers["Authorization"] = "Bearer " + str(token).strip()
    request = urllib.request.Request(
        "https://api.github.com/repos/" + repository + path,
        headers=headers,
        method="GET",
    )
    open_request = opener or urllib.request.urlopen
    with open_request(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
        raw = response.read(MAX_RESPONSE_BYTES + 1)
    if len(raw) > MAX_RESPONSE_BYTES:
        raise ValueError("github_response_too_large")
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("github_response_invalid_json") from exc
    if not isinstance(payload, (dict, list)):
        raise ValueError("github_response_invalid_shape")
    return payload


def _parse_timestamp(value):
    if not isinstance(value, str) or not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def build_sync_snapshot(pr_data, workflow_data):
    """Validate API payloads and return safe, display-ready PR/Actions metadata."""
    if not isinstance(pr_data, dict):
        raise ValueError("invalid_github_pr_response")
    head = pr_data.get("head")
    head_sha = str((head or {}).get("sha") or "") if isinstance(head, dict) else ""
    if not _SHA.fullmatch(head_sha):
        raise ValueError("invalid_github_pr_response")

    raw_state = pr_data.get("state")
    if raw_state not in ("open", "closed"):
        raise ValueError("invalid_github_pr_response")
    pr_state = "merged" if pr_data.get("merged") is True else raw_state
    pr_updated_at = _parse_timestamp(pr_data.get("updated_at"))
    if pr_data.get("updated_at") and pr_updated_at is None:
        raise ValueError("invalid_github_pr_response")

    if not isinstance(workflow_data, dict):
        raise ValueError("invalid_github_workflow_response")
    runs = workflow_data.get("workflow_runs")
    if runs is None:
        runs = []
    if not isinstance(runs, list):
        raise ValueError("invalid_github_workflow_response")
    valid_runs = [run for run in runs if isinstance(run, dict)]
    def _run_sort_key(run):
        created_at = _parse_timestamp(run.get("created_at"))
        if created_at is None:
            return float("-inf")
        return created_at.timestamp()

    valid_runs.sort(key=_run_sort_key, reverse=True)
    latest = valid_runs[0] if valid_runs else {}
    run_status = str(latest.get("status") or "unknown").lower()
    conclusion = str(latest.get("conclusion") or "").lower()
    if run_status in ("queued", "in_progress"):
        ci_status = run_status
    elif run_status == "completed" and conclusion in ("success", "failure", "cancelled", "skipped"):
        ci_status = conclusion
    else:
        ci_status = "unknown"

    ci_url = str(latest.get("html_url") or "")
    parsed_url = urlparse(ci_url)
    if parsed_url.scheme != "https" or parsed_url.hostname != "github.com" or parsed_url.username or parsed_url.password:
        ci_url = ""
    if len(ci_url) > 512:
        ci_url = ""

    return {
        "github_pr_state": pr_state[:24],
        "github_head_sha": head_sha.lower(),
        "github_pr_updated_at": pr_updated_at,
        "github_ci_status": ci_status,
        "github_ci_url": ci_url or None,
    }


def sync_task_metadata(task, token="", now=None, fetch_json=None):
    """Refresh PR/Actions metadata on a task-like record without changing its workflow state."""
    fetch = fetch_json or fetch_github_json
    repository = str(getattr(task, "github_repo", "") or "").strip()
    pull_number = getattr(task, "github_pr_number", None)
    if not repository or not pull_number:
        raise ValueError("github_repo_and_pr_required")
    if not _REPOSITORY.fullmatch(repository):
        raise ValueError("invalid_github_repo")
    if isinstance(pull_number, bool) or int(pull_number) < 1:
        raise ValueError("invalid_github_pr_number")

    pr_data = fetch(repository, "/pulls/%d" % int(pull_number), token)
    head = pr_data.get("head") if isinstance(pr_data, dict) else None
    head_sha = str((head or {}).get("sha") or "") if isinstance(head, dict) else ""
    if not _SHA.fullmatch(head_sha):
        raise ValueError("invalid_github_pr_response")
    workflow_data = fetch(
        repository, "/actions/runs?head_sha=%s&per_page=10" % head_sha, token
    )
    snapshot = build_sync_snapshot(pr_data, workflow_data)

    task.github_pr_state = snapshot["github_pr_state"]
    task.github_head_sha = snapshot["github_head_sha"]
    updated_at = snapshot["github_pr_updated_at"]
    task.github_pr_updated_at = updated_at.astimezone().replace(tzinfo=None) if updated_at else None
    task.github_ci_status = snapshot["github_ci_status"]
    if snapshot["github_ci_url"]:
        task.github_ci_url = snapshot["github_ci_url"]
    if now is not None:
        task.github_synced_at = now
    return {
        "github_repo": repository,
        "github_pr_number": int(pull_number),
        "github_pr_state": task.github_pr_state,
        "github_head_sha": task.github_head_sha,
        "github_ci_status": task.github_ci_status,
        "github_ci_url": task.github_ci_url,
    }
