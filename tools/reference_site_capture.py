"""Authorized reference-site inventory for the Zhixu AI Website Intelligence Center."""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import re
import shutil
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse
from urllib.robotparser import RobotFileParser

MAX_URL_LENGTH = 2048
SENSITIVE_KEY = re.compile(
    r"(password|passwd|token|secret|authorization|cookie|session|email|phone|"
    r"student|parent|teacher|guardian|csrf|credential|account|user_id|(?:^id$|_id$|_id_))", re.I
)
EMAIL_RE = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I)
PHONE_RE = re.compile(r"(?<!\w)(?:\+?\d[\d ()-]{7,}\d)(?!\w)")
PATH_ID_RE = re.compile(r"/(?:\d{3,}|[0-9a-f]{8}-[0-9a-f-]{27,})(?=/|$)", re.I)
DANGEROUS_ACTION = re.compile(
    r"(购买|下单|兑换(?!记录)|支付|付款|充值|删除|移除|清空|提交|保存|发布|发送|上传|"
    r"登录|退出|注销|授权|绑定|解绑|确认|开始游戏|开始挑战|开始对战|开始.?pk|"
    r"purchase|checkout|redeem|pay|delete|remove|clear|submit|save|publish|send|"
    r"upload|logout|sign.?out|authorize|confirm|start.?game|start.?challenge)", re.I
)
SAFE_ACTION_HINT = re.compile(
    r"(查看详情|更多详情|展开|收起|筛选|过滤|打开菜单|关闭菜单|预览|切换标签|"
    r"下一页|上一页|前一页|翻页|页码|"
    r"tab|filter|expand|collapse|preview|next page|previous page|pagination)", re.I
)
PAGINATION_HINT = re.compile(
    r"(下一页|上一页|前一页|翻页|页码|第\s*\d+\s*页|next page|previous page|pagination|page\s*\d+|^(next|prev|older|newer|[›»‹«])$)", re.I
)
INTERACTIVE_SELECTOR = (
    "button, [role='tab'], [aria-haspopup], [aria-controls], [aria-expanded], "
    "[data-bs-toggle='modal'], [data-bs-toggle='collapse'], "
    "[data-bs-toggle='dropdown'], [data-bs-toggle='tab'], [data-toggle='modal'], "
    "nav[aria-label*='pagination' i] a, nav[aria-label*='pagination' i] button, "
    "[class*='pagination' i] a, [class*='pagination' i] button, "
    "[class*='pager' i] a, [class*='pager' i] button, a[rel='next'], a[rel='prev']"
)


def normalize_url(url: str) -> str:
    if not isinstance(url, str) or not url or len(url) > MAX_URL_LENGTH:
        raise ValueError("URL is empty or too long")
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError("Only absolute HTTP(S) URLs are permitted")
    if parsed.username or parsed.password:
        raise ValueError("Credentials in URLs are not permitted")
    clean_query = [
        (key, value) for key, value in parse_qsl(parsed.query, keep_blank_values=True)
        if not SENSITIVE_KEY.search(key)
    ]
    return urlunparse(parsed._replace(query=urlencode(clean_query, doseq=True), fragment=""))



def normalize_discovery_url(url: str) -> str:
    """Normalize a discovered URL while preserving safe SPA hash routes as crawl identities."""
    clean = normalize_url(url)
    parsed = urlparse(url)
    fragment = parsed.fragment or ""
    hashbang_prefix = "!" if fragment.startswith("!/") else ""
    route_fragment = fragment[1:] if hashbang_prefix else fragment
    if not route_fragment.startswith("/"):
        return clean
    route = urlparse(route_fragment)
    clean_route_query = [
        (key, value) for key, value in parse_qsl(route.query, keep_blank_values=True)
        if not SENSITIVE_KEY.search(key)
    ]
    safe_route = urlunparse(("", "", route.path or "/", "", urlencode(clean_route_query, doseq=True), ""))
    return clean + "#" + hashbang_prefix + safe_route


def spa_route_event_url(base_url: str, route_event: dict) -> str:
    """Convert one observed same-origin SPA route event into a canonical crawl URL."""
    if not isinstance(route_event, dict):
        raise ValueError("invalid_spa_route_event")
    route_path = str(route_event.get("to") or "").strip()
    if (
        not route_path.startswith("/")
        or route_path.startswith("//")
        or len(route_path) > 500
        or any(ord(char) < 32 for char in route_path)
        or "\\" in route_path
    ):
        raise ValueError("invalid_spa_route_path")
    base = urlparse(base_url)
    if base.scheme not in ("http", "https") or not base.netloc:
        raise ValueError("invalid_spa_route_base")
    candidate = urlunparse((base.scheme, base.netloc, route_path, "", "", ""))
    canonical = normalize_discovery_url(candidate)
    if origin(canonical) != origin(base_url):
        raise ValueError("cross_origin_spa_route")
    return canonical


def redact_route_url(url: str) -> str:
    """Keep safe SPA route shape while masking likely record IDs and sensitive parameters."""
    clean = normalize_discovery_url(url)
    parsed = urlparse(clean)
    fragment = parsed.fragment
    if fragment:
        hashbang_prefix = "!" if fragment.startswith("!/") else ""
        route_fragment = fragment[1:] if hashbang_prefix else fragment
        route = urlparse(route_fragment)
        safe_route = urlunparse((
            "", "", PATH_ID_RE.sub("/{id}", route.path or "/"), "",
            route.query, ""
        ))
        fragment = hashbang_prefix + safe_route
    return urlunparse(parsed._replace(
        path=PATH_ID_RE.sub("/{id}", parsed.path), fragment=fragment
    ))

def origin(url: str) -> str:
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    port = parsed.port
    default_port = (parsed.scheme == "https" and port == 443) or (
        parsed.scheme == "http" and port == 80
    )
    return f"{parsed.scheme.lower()}://{host}" + (f":{port}" if port and not default_port else "")


def allowed_url(url: str, allowed_origins: set[str], path_prefixes: tuple[str, ...]) -> bool:
    """Validate origin and effective path, including client-side hash-router routes."""
    try:
        clean = normalize_discovery_url(url)
    except ValueError:
        return False
    if origin(clean) not in allowed_origins:
        return False
    parsed = urlparse(clean)
    path = parsed.path or "/"
    fragment = parsed.fragment or ""
    route_fragment = fragment[1:] if fragment.startswith("!/") else fragment
    if route_fragment.startswith("/"):
        path = urlparse(route_fragment).path or "/"
    if PATH_ID_RE.search(path):
        return False
    return not path_prefixes or any(
        path == prefix or path.startswith(prefix.rstrip("/") + "/")
        for prefix in path_prefixes
    )


def allowed_resource_url(
    url: str, primary_origin: str, authorized_resource_scopes: dict[str, tuple[str, ...]]
) -> bool:
    """Allow same-origin static assets, or assets inside another registered origin's path scope."""
    try:
        clean = normalize_url(url)
    except ValueError:
        return False
    resource_origin = origin(clean)
    if resource_origin == primary_origin:
        return True
    prefixes = authorized_resource_scopes.get(resource_origin, ())
    path = urlparse(clean).path or "/"
    return bool(prefixes) and any(
        path == prefix or path.startswith(prefix.rstrip("/") + "/")
        for prefix in prefixes
    )


def safe_filename(url: str) -> str:
    parsed = urlparse(url)
    raw = re.sub(
        r"[^a-zA-Z0-9_.-]+", "_",
        parsed.path.strip("/").replace("/", "__") or "index"
    )
    suffix = hashlib.sha256(url.encode("utf-8")).hexdigest()[:12]
    return f"{raw[:72]}-{suffix}"


def redact_text(value: str) -> str:
    value = EMAIL_RE.sub("[redacted-email]", value)
    value = PHONE_RE.sub("[redacted-phone]", value)
    return value[:500]


def redact_metadata(value):
    """Drop likely private fields and redact common direct identifiers."""
    if isinstance(value, dict):
        return {
            key: redact_metadata(item)
            for key, item in value.items()
            if not SENSITIVE_KEY.search(str(key))
        }
    if isinstance(value, list):
        return [redact_metadata(item) for item in value]
    if isinstance(value, str):
        return redact_text(value)
    return value


def _capture_checkpoint_scope(args, start, allow, prefixes, resource_scopes=None):
    modules = getattr(args, "capture_modules", ["auto"]) or ["auto"]
    if not isinstance(modules, list):
        modules = [str(modules)]
    resource_scope_snapshot = {
        str(key): list(value)
        for key, value in sorted((resource_scopes or {}).items())
    }
    return {
        "schema_version": 1,
        "start_url": normalize_discovery_url(start),
        "allowed_origins": sorted(allow),
        "path_prefixes": list(prefixes),
        "resource_scopes": resource_scope_snapshot,
        "max_pages": int(args.max_pages),
        "max_depth": int(args.max_depth),
        "capture_modules": modules,
        "probe_interactions": bool(getattr(args, "probe_interactions", False)),
        "screenshots_enabled": bool(getattr(args, "demo_data_confirmed", False)),
    }


def _normalize_frontier_audit(value):
    """Validate and bound persisted crawl-frontier counters before resuming."""
    allowed_sources = {"sitemap", "navigation", "interaction", "start_url", "unknown"}
    allowed_reasons = {"depth_limit", "page_limit", "invalid_url", "duplicate", "out_of_scope"}
    value = value if isinstance(value, dict) else {}
    def count(raw):
        try:
            return max(0, min(10_000_000, int(raw)))
        except (TypeError, ValueError, OverflowError):
            return 0
    raw_sources = value.get("by_source") if isinstance(value.get("by_source"), dict) else {}
    raw_rejected = value.get("rejected") if isinstance(value.get("rejected"), dict) else {}
    return {
        "candidate_count": count(value.get("candidate_count")),
        "queued_count": count(value.get("queued_count")),
        "by_source": {key: count(raw_sources.get(key)) for key in allowed_sources if key in raw_sources},
        "rejected": {key: count(raw_rejected.get(key)) for key in allowed_reasons if key in raw_rejected},
    }


def _load_capture_checkpoint(path, expected_scope, allow, prefixes, max_pages, max_depth):
    """Load only a checkpoint matching this exact authorized crawl configuration."""
    checkpoint_path = Path(path)
    if not checkpoint_path.is_file():
        return None
    try:
        if checkpoint_path.stat().st_size > 100 * 1024 * 1024:
            return None
        payload = json.loads(checkpoint_path.read_text(encoding="utf-8"))
        if payload.get("schema_version") != 1 or payload.get("scope") != expected_scope:
            return None
        visited = set()
        for value in payload.get("visited", []):
            if len(visited) >= max_pages:
                break
            try:
                url = normalize_discovery_url(value)
            except (TypeError, ValueError):
                continue
            if allowed_url(url, allow, prefixes):
                visited.add(url)
        queue = []
        pending_urls = set()
        for item in payload.get("queue", []):
            if not isinstance(item, (list, tuple)) or len(item) != 3:
                continue
            try:
                url = normalize_discovery_url(item[0])
                depth = int(item[1])
                parent = normalize_discovery_url(item[2]) if item[2] else ""
            except (TypeError, ValueError):
                continue
            if (
                not allowed_url(url, allow, prefixes)
                or (parent and not allowed_url(parent, allow, prefixes))
                or depth < 0 or depth > max_depth
                or url in visited or url in pending_urls
                or len(visited) + len(queue) >= max_pages
            ):
                continue
            queue.append((url, depth, parent))
            pending_urls.add(url)
        records = []
        recorded_urls = set()
        for item in payload.get("records", []):
            if not isinstance(item, dict) or len(records) >= max_pages:
                continue
            try:
                raw_source = item.get("source_url")
                source_url = normalize_discovery_url(raw_source)
            except (TypeError, ValueError):
                continue
            if not allowed_url(source_url, allow, prefixes) or source_url in recorded_urls:
                continue
            safe_record = redact_metadata(item)
            safe_record["source_url"] = redact_route_url(source_url)
            status = str(safe_record.get("access_status") or "capture_failed")
            if status not in {"captured", "capture_incomplete", "http_error", "robots_disallowed", "capture_failed"}:
                safe_record["access_status"] = "capture_failed"
            safe_record.pop("_queue_links", None)
            try:
                encoded_record = json.dumps(safe_record, ensure_ascii=False, separators=(",", ":"))
            except (TypeError, ValueError):
                continue
            if len(encoded_record.encode("utf-8")) > 1024 * 1024:
                continue
            records.append(safe_record)
            recorded_urls.add(source_url)
        queued = set(visited)
        queued.update(item[0] for item in queue)
        return {
            "queue": queue,
            "visited": visited,
            "queued": queued,
            "records": records,
            "frontier_audit": _normalize_frontier_audit(payload.get("frontier_audit")),
        }
    except (OSError, TypeError, ValueError, json.JSONDecodeError):
        return None



def _record_frontier_decision(audit: dict, decision: str, source: str) -> None:
    """Count crawl discovery decisions without persisting rejected URLs or sensitive query strings."""
    if not isinstance(audit, dict):
        return
    allowed_sources = {"sitemap", "navigation", "interaction", "start_url", "unknown"}
    source_key = source if source in allowed_sources else "unknown"
    audit["candidate_count"] = int(audit.get("candidate_count", 0)) + 1
    by_source = audit.setdefault("by_source", {})
    by_source[source_key] = int(by_source.get(source_key, 0)) + 1
    if decision == "queued":
        audit["queued_count"] = int(audit.get("queued_count", 0)) + 1
    else:
        rejected = audit.setdefault("rejected", {})
        rejected[decision] = int(rejected.get(decision, 0)) + 1


def _save_capture_checkpoint(path, scope, queue, visited, queued, records, frontier_audit=None):
    """Atomically persist the crawl frontier and completed page inventory."""
    checkpoint_path = Path(path)
    checkpoint_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = checkpoint_path.with_name(checkpoint_path.name + ".tmp")
    payload = {
        "schema_version": 1,
        "scope": scope,
        "queue": [[url, depth, parent] for url, depth, parent in queue],
        "visited": sorted(visited),
        "queued": sorted(queued),
        "records": records,
        "frontier_audit": _normalize_frontier_audit(frontier_audit),
        "saved_at": datetime.now(timezone.utc).isoformat(),
    }
    temporary_path.write_text(
        json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    temporary_path.replace(checkpoint_path)


def _restore_checkpoint_screenshots(records, output_dir):
    """Copy screenshots referenced by resumed records from their prior attempt folders."""
    output_dir = Path(output_dir).resolve()
    job_dir = output_dir.parent
    references = []
    for record in records:
        if not isinstance(record, dict):
            continue
        references.append(record.get("screenshot_reference"))
        for state in record.get("captured_states") or []:
            if isinstance(state, dict):
                references.append(state.get("screenshot_reference"))
    for reference in references:
        if not isinstance(reference, str) or not reference or Path(reference).name != reference:
            continue
        destination = output_dir / reference
        if destination.is_file():
            continue
        for previous_dir in sorted(job_dir.glob("attempt-*"), reverse=True):
            if previous_dir.resolve() == output_dir:
                continue
            source = previous_dir / reference
            if source.is_file() and source.resolve().parent == previous_dir.resolve():
                shutil.copy2(source, destination)
                break


def classify_interaction(item: dict) -> tuple[bool, str]:
    """Allow only low-risk disclosure/navigation UI; never submit business actions."""
    label = (item.get("label") or "").strip()
    tag = (item.get("tag") or "").lower()
    role = (item.get("role") or "").lower()
    kind = (item.get("type") or "").lower()
    toggle = (item.get("toggle") or "").lower()
    if item.get("disabled"):
        return False, "disabled"
    if item.get("inside_form"):
        return False, "inside_form"
    if kind in ("submit", "reset"):
        return False, "form_action"
    if DANGEROUS_ACTION.search(label):
        return False, "potential_business_side_effect"
    if toggle in ("modal", "collapse", "dropdown", "tab"):
        return True, "declared_ui_toggle"
    popup_type = str(item.get("popup_type") or "").strip().lower()
    if item.get("has_popup") and tag == "button" and popup_type in ("", "true", "menu", "dialog", "listbox"):
        return True, "accessible_popup_trigger"
    if (
        tag in ("button", "a") and not item.get("inside_form")
        and (PAGINATION_HINT.search(label) or item.get("pagination_context"))
    ):
        return True, "read_only_pagination_navigation"
    if role == "tab":
        return True, "semantic_tab"
    if tag == "a":
        return False, "navigation_link_recorded_separately"
    if re.search(r"(?:PK|对战|挑战)", label, re.I) and not item.get("has_popup") and not item.get("controls"):
        return False, "game_action_manual_review"
    if (item.get("controls") or item.get("expanded") is not None) and tag == "button":
        return True, "accessible_disclosure_control"
    if tag == "button" and SAFE_ACTION_HINT.search(label):
        return True, "allowlisted_read_only_label"
    return False, "manual_review_required"


def _asset_component_signatures(record: dict) -> list[dict]:
    """Describe asset placement changes without exposing asset URLs."""
    signatures = {}
    for asset in record.get("asset_metadata") or []:
        if not isinstance(asset, dict):
            continue
        asset_type = str(asset.get("asset_type") or "other").strip().casefold()
        for component in asset.get("component_refs") or []:
            if not isinstance(component, dict):
                continue
            component_type = str(component.get("component_type") or "unknown").strip().casefold()
            heading = re.sub(r"\s+", " ", str(component.get("component_heading") or "")).strip()
            label = re.sub(r"\s+", " ", str(component.get("component_label") or "")).strip()
            name = heading or label
            key = (asset_type, component_type, name.casefold())
            entry = signatures.setdefault(key, {
                "asset_type": asset_type,
                "component_type": component_type,
                "component_heading": heading[:120],
                "component_label": label[:120],
                "reference_count": 0,
            })
            try:
                entry["reference_count"] += max(1, min(1000, int(component.get("reference_count") or 1)))
            except (TypeError, ValueError, OverflowError):
                entry["reference_count"] += 1
    return sorted(
        signatures.values(),
        key=lambda item: (item["asset_type"], item["component_type"],
                          (item["component_heading"] or item["component_label"]).casefold()),
    )[:100]


def _captured_state_signatures(record: dict) -> dict:
    """Build stable, bounded signatures for observed UI states, excluding screenshots and volatile URLs."""
    result = {}
    for index, state in enumerate(record.get("captured_states") or []):
        if not isinstance(state, dict):
            continue
        state_key = str(state.get("state_key") or f"state-{index}")[:80]
        projection = {
            "state_label": str(state.get("state_label") or "")[:120],
            "trigger": state.get("trigger") if isinstance(state.get("trigger"), dict) else {},
            "headings": [str(item)[:160] for item in (state.get("headings") or [])[:40]],
            "tabs": [str(item)[:120] for item in (state.get("tabs") or [])[:30]],
            "expanded": [str(item)[:120] for item in (state.get("expanded") or [])[:30]],
            "tab_panels": state.get("tab_panels") if isinstance(state.get("tab_panels"), list) else [],
            "dialogs": state.get("dialogs") if isinstance(state.get("dialogs"), list) else [],
            "popup_panels": state.get("popup_panels") if isinstance(state.get("popup_panels"), list) else [],
            "pagination": state.get("pagination") if isinstance(state.get("pagination"), dict) else {},
            "links": [
                {"label": str(item.get("label") or "")[:120],
                 "path": urlparse(str(item.get("href") or "")).path[:300]}
                for item in (state.get("links") or [])[:60] if isinstance(item, dict)
            ],
        }
        encoded = json.dumps(projection, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        result[state_key] = hashlib.sha256(encoded.encode("utf-8")).hexdigest()
    return result


def _fingerprint(record: dict) -> str:
    projection = {
        "title": record.get("title"),
        "text_blocks": [str(item)[:160] for item in record.get("text_blocks", [])[:40]],
        "sections": [
            (section.get("tag"), section.get("heading"))
            for section in record.get("sections", [])
        ],
        "controls": [
            (control.get("tag"), control.get("role"), control.get("label"))
            for control in record.get("controls", [])
        ],
        "links": [
            (link.get("label"), urlparse(link.get("href", "")).path)
            for link in record.get("links", [])
        ],
        "assets": sorted(
            (asset.get("kind"), asset.get("url"), asset.get("width"), asset.get("height"))
            for asset in record.get("asset_metadata", [])
        ),
        "asset_components": _asset_component_signatures(record),
        "layout_signature": _layout_signature(record),
        "states": _captured_state_signatures(record),
    }
    return hashlib.sha256(
        json.dumps(projection, ensure_ascii=False, sort_keys=True).encode("utf-8")
    ).hexdigest()


def compare_manifests(current: dict, previous: dict) -> dict:
    old = {item.get("source_url"): item for item in previous.get("records", []) if item.get("source_url")}
    new = {item.get("source_url"): item for item in current.get("records", []) if item.get("source_url")}
    added, removed, changed, unchanged = [], [], [], []
    for url in sorted(set(new) | set(old)):
        if url not in old:
            added.append({"source_url": url, "change": "added"})
        elif url not in new:
            removed.append({"source_url": url, "change": "removed"})
        elif _fingerprint(new[url]) != _fingerprint(old[url]):
            old_controls = {x.get("label") for x in old[url].get("controls", [])}
            new_controls = {x.get("label") for x in new[url].get("controls", [])}
            old_headings = {x.get("heading") for x in old[url].get("sections", []) if x.get("heading")}
            new_headings = {x.get("heading") for x in new[url].get("sections", []) if x.get("heading")}
            old_asset_components = {
                (item["asset_type"], item["component_type"],
                 (item["component_heading"] or item["component_label"]).casefold()): item
                for item in _asset_component_signatures(old[url])
            }
            new_asset_components = {
                (item["asset_type"], item["component_type"],
                 (item["component_heading"] or item["component_label"]).casefold()): item
                for item in _asset_component_signatures(new[url])
            }
            old_layout_signature = _layout_signature(old[url])
            new_layout_signature = _layout_signature(new[url])
            old_states = _captured_state_signatures(old[url])
            new_states = _captured_state_signatures(new[url])
            changed.append({
                "source_url": url, "change": "changed",
                "layout_changed": old_layout_signature != new_layout_signature,
                "added_states": sorted(set(new_states) - set(old_states)),
                "removed_states": sorted(set(old_states) - set(new_states)),
                "changed_states": sorted(
                    key for key in set(old_states) & set(new_states)
                    if old_states[key] != new_states[key]
                ),
                "old_layout_signature": old_layout_signature,
                "new_layout_signature": new_layout_signature,
                "added_controls": sorted(x for x in new_controls - old_controls if x),
                "removed_controls": sorted(x for x in old_controls - new_controls if x),
                "added_headings": sorted(x for x in new_headings - old_headings if x),
                "removed_headings": sorted(x for x in old_headings - new_headings if x),
                "added_asset_components": [
                    new_asset_components[key] for key in sorted(set(new_asset_components) - set(old_asset_components))
                ],
                "removed_asset_components": [
                    old_asset_components[key] for key in sorted(set(old_asset_components) - set(new_asset_components))
                ],
            })
        else:
            unchanged.append({"source_url": url, "change": "unchanged"})
    return {
        "compared_at": datetime.now(timezone.utc).isoformat(),
        "previous_created_at": previous.get("created_at"),
        "current_created_at": current.get("created_at"),
        "summary": {
            "added": len(added), "removed": len(removed),
            "changed": len(changed), "unchanged": len(unchanged),
            "layout_changed": sum(1 for item in changed if item.get("layout_changed")),
            "states_added": sum(len(item.get("added_states") or []) for item in changed),
            "states_removed": sum(len(item.get("removed_states") or []) for item in changed),
            "states_changed": sum(len(item.get("changed_states") or []) for item in changed),
        },
        "added": added, "removed": removed, "changed": changed, "unchanged": unchanged,
    }


def generate_site_feature_backlog(manifest: dict) -> dict:
    """Turn observed page evidence into a reviewable implementation backlog."""
    tasks = []
    records = [
        item for item in manifest.get("records", [])
        if item.get("source_url")
    ]
    for record in records:
        url = record.get("source_url") or ""
        title = record.get("title") or url
        sections = record.get("sections") or []
        headings = record.get("headings") or []
        controls = record.get("controls") or []
        assets = record.get("asset_metadata") or []
        modules = record.get("content_modules") or []
        categories = record.get("page_categories") or []
        quality = record.get("quality") or {}
        scroll = record.get("scroll_capture") or {}
        page_evidence = {
            "access_status": record.get("access_status"),
            "site_level": record.get("site_level", 1),
            "parent_url": record.get("parent_url"),
            "module_names": modules[:30],
            "category_names": categories[:20],
            "heading_count": len(headings),
            "section_count": len(sections),
            "control_count": len(controls),
            "asset_count": len(assets),
            "quality_level": quality.get("level"),
            "lazy_content_detected": bool(scroll.get("lazy_content_detected")),
        }
        actions = []
        if record.get("access_status") != "captured" or quality.get("level") != "usable":
            actions.append({
                "type": "capture_quality",
                "title": "复核页面采集质量",
                "reason": quality.get("reason") or record.get("access_status") or "页面质量尚未确认",
                "acceptance_criteria": [
                    "页面在已授权范围内可正常访问",
                    "页面标题、可见正文及主要结构已采集",
                    "采集质量达到可用标准，或记录明确的不可访问原因",
                ],
            })
        if modules or headings or sections:
            actions.append({
                "type": "page_structure",
                "title": "整理页面栏目与内容结构",
                "reason": "根据实际发现的栏目、标题和页面区域整理页面结构",
                "acceptance_criteria": [
                    "页面栏目和主要区域均有对应的结构说明",
                    "栏目层级与页面父子关系经过复核",
                    "未将未访问页面标记为已实现或已采集",
                ],
            })
        if controls:
            labels = list(dict.fromkeys(
                str(item.get("label") or item.get("role") or item.get("tag") or "未命名控件")
                for item in controls
            ))[:30]
            actions.append({
                "type": "interaction_review",
                "title": "复核页面交互控件",
                "reason": "发现控件：" + "、".join(labels),
                "acceptance_criteria": [
                    "每个可见控件均有用途、状态和交互说明",
                    "可能产生业务副作用的操作需人工确认，不自动执行",
                    "只读展示、导航和低风险交互有明确验收结果",
                ],
            })
        if assets:
            types = sorted({str(item.get("asset_type") or item.get("kind") or "other") for item in assets})
            actions.append({
                "type": "asset_review",
                "title": "复核页面素材及授权",
                "reason": "发现资源类型：" + "、".join(types),
                "acceptance_criteria": [
                    "资源类型、引用页面和尺寸信息已整理",
                    "确认素材使用许可或制定原创替代方案",
                    "不直接复制未获授权的第三方素材",
                ],
            })
        if scroll.get("lazy_content_detected"):
            actions.append({
                "type": "dynamic_content_review",
                "title": "复核滚动加载内容",
                "reason": "滚动过程中观察到页面内容增长",
                "acceptance_criteria": [
                    "记录滚动加载区域及触发方式",
                    "确认新增内容已纳入页面结构清单",
                    "明确采集步数上限内仍未覆盖的区域",
                ],
            })
        if not actions:
            actions.append({
                "type": "manual_review",
                "title": "人工确认页面功能范围",
                "reason": "当前采集证据不足以生成更具体的功能任务",
                "acceptance_criteria": [
                    "确认页面用途和所属栏目",
                    "补充必要的页面结构或交互说明",
                ],
            })
        digest = hashlib.sha256(url.encode("utf-8")).hexdigest()[:12].upper()
        for index, action in enumerate(actions, 1):
            tasks.append({
                "task_id": f"WSI-F-{digest}-{index:02d}",
                "title": f"{action['title']}：{title[:100]}",
                "task_type": action["type"],
                "priority": "P1" if action["type"] == "capture_quality" else "P2",
                "status": "needs_review",
                "source_url": url,
                "source_title": title,
                "site_level": record.get("site_level", 1),
                "parent_url": record.get("parent_url"),
                "reason": action["reason"],
                "acceptance_criteria": action["acceptance_criteria"],
                "evidence": page_evidence,
            })
    counts = {}
    for task in tasks:
        counts[task["task_type"]] = counts.get(task["task_type"], 0) + 1
    return {
        "schema_version": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source_page_count": len(records),
        "task_count": len(tasks),
        "task_type_counts": counts,
        "tasks": tasks,
        "notice": "根据本次已采集证据自动生成的待复核研发建议；不代表功能已经实现，也不会自动修改业务代码。",
    }


def _feature_values(record: dict, field: str) -> set[str]:
    values = set()
    if field == "headings":
        values.update(str(x).strip() for x in record.get("headings", []) if str(x).strip())
        values.update(
            str(x.get("heading") or "").strip()
            for x in record.get("sections", [])
            if isinstance(x, dict) and str(x.get("heading") or "").strip()
        )
    elif field == "sections":
        for item in record.get("sections", []):
            if not isinstance(item, dict):
                continue
            heading = re.sub(r"\s+", " ", str(item.get("heading") or "")).strip()
            role = str(item.get("role") or "").strip().casefold()
            tag = str(item.get("tag") or "").strip().casefold()
            class_hint = re.sub(r"\s+", " ", str(item.get("class_hint") or "")).strip().casefold()
            signature = "|".join(value for value in (heading.casefold(), role, tag, class_hint) if value)
            if signature:
                values.add(signature)
    elif field == "controls":
        values.update(
            str(x.get("label") or "").strip()
            for x in record.get("controls", [])
            if isinstance(x, dict) and str(x.get("label") or "").strip()
        )
    elif field == "navigation":
        for nav in record.get("navigation", []):
            if isinstance(nav, dict):
                label = re.sub(r"\s+", " ", str(nav.get("label") or "")).strip()
                if label:
                    values.add(label.casefold())
                for link in nav.get("links", []):
                    if isinstance(link, dict):
                        link_label = re.sub(r"\s+", " ", str(link.get("label") or "")).strip()
                        if link_label:
                            values.add(link_label.casefold())
    elif field == "assets":
        for item in record.get("asset_metadata", []):
            if not isinstance(item, dict):
                continue
            kind = re.sub(r"\s+", " ", str(item.get("kind") or "")).strip().casefold()
            asset_type = re.sub(r"\s+", " ", str(item.get("asset_type") or "")).strip().casefold()
            alt = re.sub(r"\s+", " ", str(item.get("alt") or "")).strip().casefold()
            heading = re.sub(r"\s+", " ", str(item.get("parent_heading") or "")).strip().casefold()
            role = re.sub(r"\s+", " ", str(item.get("parent_role") or "")).strip().casefold()
            if kind:
                values.add("kind|" + kind)
            if asset_type:
                values.add("type|" + asset_type)
            if alt:
                values.add("alt|" + alt)
            if heading:
                values.add("heading|" + heading)
            if role:
                values.add("role|" + role)
            if asset_type and heading:
                values.add("context|" + asset_type + "|" + heading)
            if asset_type and role:
                values.add("context_role|" + asset_type + "|" + role)
            for component in item.get("component_refs", []):
                if not isinstance(component, dict):
                    continue
                component_type = re.sub(
                    r"\s+", " ", str(component.get("component_type") or "")
                ).strip().casefold()
                component_label = re.sub(
                    r"\s+", " ", str(component.get("component_label") or "")
                ).strip().casefold()
                component_heading = re.sub(
                    r"\s+", " ", str(component.get("component_heading") or "")
                ).strip().casefold()
                if component_type:
                    values.add("component_type|" + component_type)
                if component_label:
                    values.add("component_label|" + component_label)
                if component_heading:
                    values.add("component_heading|" + component_heading)
                component_name = component_heading or component_label
                if asset_type and component_type and component_name:
                    values.add(
                        "component_context|" + asset_type + "|" + component_type + "|" + component_name
                    )
    elif field == "modules":
        for key in ("content_modules", "page_categories"):
            values.update(str(x).strip() for x in record.get(key, []) if str(x).strip())
    return values

def _feature_match_score(source: dict, target: dict) -> tuple[float, str]:
    source_parsed = urlparse(source.get("source_url") or "")
    target_parsed = urlparse(target.get("source_url") or "")
    source_path = source_parsed.path.rstrip("/") or "/"
    target_path = target_parsed.path.rstrip("/") or "/"
    source_fragment = source_parsed.fragment or ""
    target_fragment = target_parsed.fragment or ""
    source_route = source_fragment[1:] if source_fragment.startswith("!") else source_fragment
    target_route = target_fragment[1:] if target_fragment.startswith("!") else target_fragment
    if source_route.startswith("/"):
        source_path += "#" + source_route
    if target_route.startswith("/"):
        target_path += "#" + target_route
    source_title = re.sub(r"\s+", " ", str(source.get("title") or "")).strip().casefold()
    target_title = re.sub(r"\s+", " ", str(target.get("title") or "")).strip().casefold()
    if source_path == target_path and source_path != "/":
        return 0.96, "same_path"
    if source_title and source_title == target_title:
        return 0.92, "same_title"
    def tokens(value):
        return {x for x in re.findall(r"[a-z0-9\u4e00-\u9fff]+", value.casefold()) if len(x) > 1}
    left, right = tokens(source_title), tokens(target_title)
    title_score = len(left & right) / len(left | right) if left and right else 0.0
    if title_score >= 0.45:
        return min(0.85, title_score), "similar_title"
    return 0.0, "unmatched"


def _asset_component_evidence(record: dict | None) -> list[dict]:
    """Return bounded, URL-free evidence of asset usage by semantic page component."""
    if not isinstance(record, dict):
        return []
    index = {}
    for asset in record.get("asset_metadata") or []:
        if not isinstance(asset, dict):
            continue
        asset_type = re.sub(r"\s+", " ", str(asset.get("asset_type") or "other")).strip().casefold()
        extension = re.sub(r"\s+", " ", str(asset.get("extension") or "")).strip().casefold()
        for component in asset.get("component_refs") or []:
            if not isinstance(component, dict):
                continue
            component_type = re.sub(
                r"\s+", " ", str(component.get("component_type") or "unknown")
            ).strip().casefold()
            label = re.sub(
                r"\s+", " ", str(component.get("component_label") or "")
            ).strip()[:120]
            heading = re.sub(
                r"\s+", " ", str(component.get("component_heading") or "")
            ).strip()[:120]
            identity = (asset_type, component_type, (heading or label).casefold())
            entry = index.setdefault(identity, {
                "asset_type": asset_type, "extension": extension,
                "component_type": component_type,
                "component_label": label, "component_heading": heading,
                "asset_count": 0, "reference_count": 0,
            })
            entry["asset_count"] += 1
            try:
                entry["reference_count"] += max(1, min(1000, int(component.get("reference_count") or 1)))
            except (TypeError, ValueError, OverflowError):
                entry["reference_count"] += 1
            if not entry["extension"] and extension:
                entry["extension"] = extension
    return sorted(
        index.values(),
        key=lambda item: (
            item["asset_type"], item["component_type"],
            (item["component_heading"] or item["component_label"]).casefold(),
        ),
    )[:100]


def compare_site_features(
    source_manifest: dict, target_manifest: dict, manual_mappings=None
) -> dict:
    """Compare observed features, honoring only administrator-confirmed page mappings."""
    source_records = [
        x for x in source_manifest.get("records", [])
        if isinstance(x, dict) and x.get("source_url")
    ]
    target_records = [
        x for x in target_manifest.get("records", [])
        if isinstance(x, dict) and x.get("source_url")
    ]
    mapping_by_source = {}
    for item in manual_mappings or []:
        if not isinstance(item, dict):
            continue
        source_url = str(item.get("source_url") or "").strip()
        target_url = str(item.get("target_url") or "").strip()
        if source_url.startswith(("http://", "https://")) and target_url.startswith(("http://", "https://")):
            mapping_by_source[source_url] = target_url

    used_targets = set()
    page_results = []
    fields = ("headings", "sections", "navigation", "controls", "assets", "modules")
    totals = {field: {"source": 0, "matched": 0, "missing": 0} for field in fields}
    for source in source_records:
        candidates = []
        confirmed_url = mapping_by_source.get(str(source.get("source_url") or "").strip())
        confirmed_index = next((
            index for index, target in enumerate(target_records)
            if index not in used_targets and str(target.get("source_url") or "").strip() == confirmed_url
        ), None) if confirmed_url else None
        if confirmed_index is not None:
            match = (1.0, confirmed_index, "admin_confirmed_mapping")
        else:
            for index, target in enumerate(target_records):
                if index in used_targets:
                    continue
                score, reason = _feature_match_score(source, target)
                if score:
                    candidates.append((score, index, reason))
            candidates.sort(reverse=True)
            match = candidates[0] if candidates else None

        target = target_records[match[1]] if match else None
        confidence = match[0] if match else 0.0
        match_reason = match[2] if match else "unmatched"
        mapping_confirmed = bool(target and match_reason == "admin_confirmed_mapping")
        target_quality = target.get("quality", {}) if target else {}
        target_incomplete = bool(
            target and (
                target.get("access_status") != "captured"
                or target.get("capture_incomplete")
                or target_quality.get("level") in ("poor", "failed", "capture_incomplete")
            )
        )
        if target and mapping_confirmed:
            used_targets.add(match[1])
            page_status = "matched" if not target_incomplete else "needs_review"
        elif target and confidence >= 0.80 and not target_incomplete:
            used_targets.add(match[1])
            page_status = "matched"
        elif target:
            page_status = "needs_review"
        else:
            page_status = "missing_target_page"

        feature_gaps = {}
        for field in fields:
            source_values = _feature_values(source, field)
            target_values = _feature_values(target, field) if target and page_status == "matched" else set()
            missing = sorted(source_values - target_values)
            totals[field]["source"] += len(source_values)
            totals[field]["matched"] += len(source_values & target_values)
            totals[field]["missing"] += len(missing)
            feature_gaps[field] = {
                "source_count": len(source_values),
                "matched_count": len(source_values & target_values),
                "missing": missing[:200],
            }
        source_component_evidence = _asset_component_evidence(source)
        target_component_evidence = (
            _asset_component_evidence(target)
            if target and page_status == "matched" else []
        )
        target_component_keys = {
            (
                item["asset_type"], item["component_type"],
                (item["component_heading"] or item["component_label"]).casefold(),
            )
            for item in target_component_evidence
        }
        missing_component_evidence = [
            item for item in source_component_evidence
            if (
                item["asset_type"], item["component_type"],
                (item["component_heading"] or item["component_label"]).casefold(),
            ) not in target_component_keys
        ]
        feature_gaps["assets"]["component_evidence"] = {
            "source": source_component_evidence,
            "target": target_component_evidence,
            "missing": missing_component_evidence,
        }
        page_results.append({
            "source_url": source.get("source_url"),
            "source_title": source.get("title"),
            "target_url": target.get("source_url") if target else None,
            "target_title": target.get("title") if target else None,
            "match_confidence": round(confidence, 3),
            "match_reason": match_reason,
            "mapping_confirmed": mapping_confirmed,
            "status": page_status,
            "target_capture_incomplete": target_incomplete,
            "feature_gaps": feature_gaps,
        })
    unmatched_target = [
        {"target_url": target.get("source_url"), "target_title": target.get("title")}
        for index, target in enumerate(target_records) if index not in used_targets
    ]
    for field, values in totals.items():
        values["coverage_percent"] = round(
            values["matched"] * 100 / values["source"], 1
        ) if values["source"] else None
    matched_pages = sum(1 for item in page_results if item["status"] == "matched")
    missing_pages = sum(1 for item in page_results if item["status"] == "missing_target_page")
    review_pages = sum(1 for item in page_results if item["status"] == "needs_review")
    return {
        "schema_version": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source_page_count": len(source_records),
        "target_page_count": len(target_records),
        "summary": {
            "matched_pages": matched_pages,
            "missing_target_pages": missing_pages,
            "needs_review_pages": review_pages,
            "unmatched_target_pages": len(unmatched_target),
            "page_coverage_percent": round(matched_pages * 100 / len(source_records), 1) if source_records else None,
            "feature_coverage": totals,
        },
        "pages": page_results,
        "unmatched_target_pages": unmatched_target,
        "notice": "仅比较两次采集到的可见结构证据；已人工确认的页面映射优先于自动相似度匹配；未采集或低质量页面不视为已实现。",
    }


def generate_feature_gap_tasks(
    comparison_report: dict, source_job_key: str, target_job_key: str
) -> dict:
    """Create deterministic, reviewable engineering tasks from observed cross-site gaps."""
    if not isinstance(comparison_report, dict) or not isinstance(comparison_report.get("pages"), list):
        raise ValueError("invalid_feature_gap_report")
    if not re.fullmatch(r"[A-Z0-9][A-Z0-9._-]{1,39}", str(source_job_key or "")):
        raise ValueError("invalid_source_job_key")
    if not re.fullmatch(r"[A-Z0-9][A-Z0-9._-]{1,39}", str(target_job_key or "")):
        raise ValueError("invalid_target_job_key")

    fields = ("headings", "sections", "navigation", "controls", "assets", "modules")
    tasks = []

    def bounded_evidence_count(detail, key):
        try:
            value = int(detail.get(key) or 0)
        except (TypeError, ValueError, OverflowError):
            return 0
        return max(0, min(value, 1_000_000))

    for page in comparison_report.get("pages", []):
        if not isinstance(page, dict):
            continue
        source_url = str(page.get("source_url") or "").strip()
        target_url = str(page.get("target_url") or "").strip()
        if not source_url.startswith(("http://", "https://")):
            continue
        page_status = str(page.get("status") or "needs_review")
        source_title = str(page.get("source_title") or source_url)[:180]
        target_title = str(page.get("target_title") or "")[:180]
        confidence = float(page.get("match_confidence") or 0)
        match_reason = str(page.get("match_reason") or "unmatched")
        evidence = {
            "page_status": page_status,
            "match_confidence": round(confidence, 3),
            "match_reason": match_reason,
            "mapping_confirmed": bool(page.get("mapping_confirmed")),
            "target_capture_incomplete": bool(page.get("target_capture_incomplete")),
            "source_title": source_title,
            "target_title": target_title,
        }

        page_actions = []
        if page_status != "matched" or not target_url:
            mapping_already_confirmed = bool(page.get("mapping_confirmed") and target_url)
            page_actions.append({
                "field": "page_mapping",
                "expected": [],
                "reason": (
                    "页面映射已由管理员确认，但目标页面采集质量不完整，需要重新采集并检查质量。"
                    if mapping_already_confirmed else
                    "目标页面未找到，需要先建立明确路由映射。"
                    if not target_url else
                    "页面匹配置信度不足或目标页面采集质量不完整，需要人工确认映射。"
                ),
                "priority": "P1",
                "requires_mapping_confirmation": not mapping_already_confirmed,
            })
        else:
            feature_gaps = page.get("feature_gaps") if isinstance(page.get("feature_gaps"), dict) else {}
            for field in fields:
                detail = feature_gaps.get(field) if isinstance(feature_gaps.get(field), dict) else {}
                missing = detail.get("missing") if isinstance(detail.get("missing"), list) else []
                expected = list(dict.fromkeys(
                    str(item).strip()[:200] for item in missing
                    if isinstance(item, str) and item.strip()
                ))[:25]
                if not expected:
                    continue
                page_actions.append({
                    "field": field,
                    "expected": expected,
                    "component_evidence": (
                        detail.get("component_evidence", {}).get("missing", [])[:25]
                        if field == "assets" and isinstance(detail.get("component_evidence"), dict)
                        else []
                    ),
                    "reason": "参考页面与目标页面在 %s 维度存在 %s 项可见差异。" % (field, len(missing)),
                    "priority": "P2",
                    "requires_mapping_confirmation": match_reason not in ("same_path", "admin_confirmed_mapping"),
                })

        for action in page_actions:
            field = action["field"]
            identity = "|".join((
                str(source_job_key), str(target_job_key), source_url,
                target_url, field, ",".join(action["expected"]),
            ))
            digest = hashlib.sha256(identity.encode("utf-8")).hexdigest()[:16].upper()
            criteria = [
                "确认参考页面与目标页面的映射关系正确。",
                "目标页面在授权范围内可访问，复验采集质量达到可用标准。",
                "复验报告逐项显示预期差异已出现，并由管理员人工验收。",
            ]
            if field == "controls":
                criteria.append("验证控件真实交互和业务副作用，不以控件标签存在作为唯一依据。")
            elif field == "assets":
                criteria.append("确认素材具有使用许可或采用原创替代，不复制未经授权的第三方素材。")
                criteria.append("核对素材与对应页面组件的关联位置；不得仅以全站存在相同资源类型判定组件素材已完成。")
            elif field == "page_mapping":
                if page.get("mapping_confirmed"):
                    criteria.append("页面映射已由管理员确认；重新采集目标页面并确保采集质量达到可用标准。")
                else:
                    criteria.append("先人工确认目标路由；未确认映射前不得启动自动部署复验。")
            if action.get("requires_mapping_confirmation"):
                criteria.append("在任务描述中将“页面映射已人工确认：否”改为“页面映射已人工确认：是”，并核对目标页面地址。")
            task_evidence = {
                **evidence,
                "expected_feature_count": len(action["expected"]),
                "requires_mapping_confirmation": bool(action.get("requires_mapping_confirmation")),
                "expected_features_truncated": (
                    field != "page_mapping"
                    and len((page.get("feature_gaps", {}).get(field, {}).get("missing", []) or [])) > 25
                ),
            }
            if field in fields:
                dimension = page.get("feature_gaps", {}).get(field, {})
                if not isinstance(dimension, dict):
                    dimension = {}
                task_evidence["comparison_dimension"] = {
                    "field": field,
                    "source_count": bounded_evidence_count(dimension, "source_count"),
                    "matched_count": bounded_evidence_count(dimension, "matched_count"),
                    "missing_count": len(
                        dimension.get("missing", [])
                        if isinstance(dimension.get("missing"), list) else []
                    ),
                    "expected_features": action["expected"],
                }
            if field == "assets":
                task_evidence["asset_component_evidence"] = action.get("component_evidence") or []
            tasks.append({
                "task_id": "WSI-G-" + digest,
                "title": (
                    ("复核目标页面采集质量：%s" if page.get("mapping_confirmed") else "确认页面映射：%s") % source_title
                    if field == "page_mapping"
                    else "补齐页面%s差异：%s" % (field, source_title)
                )[:180],
                "task_type": (
                    "page_quality_review" if field == "page_mapping" and page.get("mapping_confirmed")
                    else "page_mapping_review" if field == "page_mapping"
                    else "feature_gap_" + field
                ),
                "priority": action["priority"],
                "status": "needs_review",
                "source_job_key": str(source_job_key),
                "target_job_key": str(target_job_key),
                "source_url": source_url,
                "target_url": target_url,
                "gap_field": field,
                "expected_features": action["expected"],
                "requires_mapping_confirmation": bool(action.get("requires_mapping_confirmation")),
                "match_confidence": round(confidence, 3),
                "match_reason": match_reason,
                "reason": action["reason"],
                "acceptance_criteria": criteria,
                "evidence": task_evidence,
            })

    counts = {}
    for task in tasks:
        counts[task["task_type"]] = counts.get(task["task_type"], 0) + 1
    return {
        "schema_version": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source_job_key": str(source_job_key),
        "target_job_key": str(target_job_key),
        "source_page_count": int(comparison_report.get("source_page_count") or 0),
        "target_page_count": int(comparison_report.get("target_page_count") or 0),
        "task_count": len(tasks),
        "task_type_counts": counts,
        "tasks": tasks,
        "notice": (
            "由两份已授权采集清单的可见证据生成；仅作为待复核研发建议。"
            "目标页面映射、功能行为和素材许可均需人工确认；不会自动修改业务代码或自动验收。"
        ),
    }


def generate_development_tasks(
    source_manifest: dict, target_manifest: dict | None = None, mapping: list | None = None
) -> dict:
    """Create reviewable mapping tasks; never writes application code automatically."""
    mapping = mapping or []
    source_by_url = {
        item.get("source_url"): item for item in source_manifest.get("records", [])
        if item.get("source_url")
    }
    target_by_url = {
        item.get("source_url"): item for item in (target_manifest or {}).get("records", [])
        if item.get("source_url")
    }
    mapping_by_source = {
        item.get("source_url"): item for item in mapping if item.get("source_url")
    }
    tasks = []
    for source_url, source in sorted(source_by_url.items()):
        mapped = mapping_by_source.get(source_url, {})
        target_url = mapped.get("target_url")
        target = target_by_url.get(target_url) if target_url else None
        gaps = []
        if not target_url:
            gaps.append("target_route_not_mapped")
        elif target is None:
            gaps.append("target_page_not_captured")
        elif target.get("access_status") != "captured":
            gaps.append("target_page_not_accessible")
        else:
            target_headings = {
                section.get("heading") for section in target.get("sections", [])
                if section.get("heading")
            }
            source_headings = {
                section.get("heading") for section in source.get("sections", [])
                if section.get("heading")
            }
            target_controls = {item.get("label") for item in target.get("controls", [])}
            source_controls = {item.get("label") for item in source.get("controls", [])}
            if source_headings - target_headings:
                gaps.append("section_mapping_review")
            if source_controls - target_controls:
                gaps.append("interaction_mapping_review")
        if source.get("access_status") != "captured":
            gaps.append("source_page_not_captured")
        if source.get("asset_metadata"):
            gaps.append("asset_license_and_original_replacement_review")
        digest = hashlib.sha256(
            (source_url + "|" + str(target_url or "")).encode("utf-8")
        ).hexdigest()[:12]
        tasks.append({
            "task_id": f"WSI-{digest.upper()}",
            "title": f"Review Zhixu AI mapping: {source.get('title') or source_url}",
            "source_url": source_url, "source_title": source.get("title"),
            "target_url": target_url, "target_route": mapped.get("target_route"),
            "gaps": gaps,
            "status": "needs_review" if gaps else "ready_for_acceptance",
            "evidence": {
                "source_access_status": source.get("access_status"),
                "target_access_status": target.get("access_status") if target else "not_mapped",
                "source_screenshot": source.get("screenshot_reference"),
                "target_screenshot": target.get("screenshot_reference") if target else None,
            },
        })
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source_page_count": len(source_by_url),
        "target_page_count": len(target_by_url),
        "task_count": len(tasks), "tasks": tasks,
        "notice": "Tasks are proposals for human review; no source code or third-party asset is copied.",
    }


async def _state_snapshot(page, label: str, state_key: str) -> dict:
    """Capture visible dialogs, popup panels, tabs, disclosures and pagination state."""
    return await page.evaluate("""({label, stateKey}) => {
      const visible = el => !!(el && el.getClientRects().length &&
        getComputedStyle(el).visibility !== 'hidden' &&
        getComputedStyle(el).display !== 'none' &&
        Number(getComputedStyle(el).opacity || 1) > 0);
      const text = el => el
        ? String(el.innerText || el.getAttribute('aria-label') ||
            el.getAttribute('title') || '').trim().slice(0, 120)
        : '';
      const bounds = el => {
        const rect = el.getBoundingClientRect();
        return {
          x: Math.round(rect.x), y: Math.round(rect.y),
          width: Math.round(rect.width), height: Math.round(rect.height)
        };
      };
      const dialogs = Array.from(document.querySelectorAll(
        '[role="dialog"],[aria-modal="true"],.modal.show,[data-state="open"],' +
        '[data-radix-dialog-content],[aria-modal="true"] [role="document"]'
      )).filter(visible).slice(0, 20).map(el => ({
        role: el.getAttribute('role'),
        heading: text(el.querySelector('h1,h2,h3,h4,[role="heading"]')),
        label: String(el.getAttribute('aria-label') || el.getAttribute('aria-labelledby') || '').slice(0, 120),
        text_preview: String(el.innerText || '').replace(/\s+/g, ' ').trim().slice(0, 500),
        controls: Array.from(el.querySelectorAll('button,[role="button"],[role="tab"],input,select,textarea'))
          .filter(visible).slice(0, 40).map(control => ({
            tag: control.tagName.toLowerCase(),
            role: control.getAttribute('role'),
            label: text(control),
            type: control.getAttribute('type'),
            disabled: !!control.disabled,
            expanded: control.getAttribute('aria-expanded')
          })),
        link_count: el.querySelectorAll('a[href],[role="link"]').length,
        bounds: bounds(el)
      }));
      const controlledPopupIds = Array.from(document.querySelectorAll('[aria-controls]'))
        .filter(visible)
        .reduce((all, el) => all.concat(
          String(el.getAttribute('aria-controls') || '').split(/\s+/).filter(Boolean)
        ), []);
      const controlledPopups = controlledPopupIds
        .map(id => document.getElementById(id))
        .filter(visible);
      const popupSelectors = [
        '[role="menu"]', '[role="listbox"]', '[role="tree"]',
        '[role="tooltip"]', '[data-radix-popper-content-wrapper]',
        '[data-headlessui-state~="open"]', '[data-state="open"]'
      ].join(',');
      const popupPanels = Array.from(new Set(
        controlledPopups.concat(Array.from(document.querySelectorAll(popupSelectors)))
      )).filter(visible).slice(0, 30).map(el => ({
        role: el.getAttribute('role') || '',
        label: String(el.getAttribute('aria-label') || el.getAttribute('aria-labelledby') || '').slice(0, 120),
        heading: text(el.querySelector('h1,h2,h3,h4,[role="heading"]')),
        text_preview: String(el.innerText || '').replace(/\s+/g, ' ').trim().slice(0, 500),
        control_count: el.querySelectorAll('button,[role="button"],[role="menuitem"],[role="option"],a[href]').length,
        bounds: bounds(el)
      }));
      const tabs = Array.from(document.querySelectorAll('[role="tab"][aria-selected="true"]'))
        .filter(visible).map(text).slice(0, 30);
      const expanded = Array.from(document.querySelectorAll('[aria-expanded="true"]'))
        .filter(visible).map(text).slice(0, 30);
      const tabPanels = Array.from(document.querySelectorAll('[role="tabpanel"]'))
        .filter(visible).slice(0, 40).map(el => ({
          label: String(el.getAttribute('aria-label') || '').slice(0, 120),
          labelled_by: String(el.getAttribute('aria-labelledby') || '').slice(0, 120),
          heading: text(el.querySelector('h1,h2,h3,h4,[role="heading"]')),
          child_count: el.children.length,
          text_length: String(el.innerText || '').trim().length
        }));
      const headings = Array.from(document.querySelectorAll('h1,h2,h3,[role="heading"]'))
        .filter(visible).map(text).filter(Boolean).slice(0, 100);
      const links = Array.from(document.querySelectorAll('a[href]'))
        .filter(visible).slice(0, 100).map(a => ({href:a.href,label:text(a)}));
      const paginationRoots = Array.from(document.querySelectorAll(
        'nav[aria-label*="pag" i],[role="navigation"][aria-label*="pag" i],' +
        '[aria-label*="pagination" i],[data-pagination]'
      )).filter(visible);
      const paginationControls = Array.from(document.querySelectorAll(
        '[aria-current="page"],[rel="next"],[rel="prev"],' +
        'button[aria-label*="next" i],button[aria-label*="previous" i],' +
        'a[aria-label*="next" i],a[aria-label*="previous" i],' +
        '[data-testid*="pagination" i]'
      )).filter(visible).slice(0, 60).map(el => ({
        tag: el.tagName.toLowerCase(),
        role: el.getAttribute('role') || '',
        label: text(el),
        href: el.href || '',
        current: el.getAttribute('aria-current') || '',
        disabled: !!el.disabled || el.getAttribute('aria-disabled') === 'true',
        rel: el.getAttribute('rel') || ''
      }));
      const pagination = {
        root_count: paginationRoots.length,
        roots: paginationRoots.slice(0, 12).map(el => ({
          label: String(el.getAttribute('aria-label') || '').slice(0, 120),
          text: String(el.innerText || '').replace(/\s+/g, ' ').trim().slice(0, 300),
          bounds: bounds(el)
        })),
        current_pages: paginationControls.filter(item => item.current === 'page'),
        controls: paginationControls
      };
      return {
        state_label: label, state_key: stateKey, url: location.href,
        dialogs: dialogs, popup_panels: popupPanels, tabs: tabs,
        tab_panels: tabPanels, expanded: expanded, headings: headings,
        links: links, pagination: pagination
      };
    }""", {"label": label, "stateKey": state_key})


async def _scroll_page(page, max_steps: int, delay_ms: int) -> dict:
    """Scroll in bounded increments and measure lazy-loaded text, images and document growth."""
    initial = await page.evaluate("""() => {
      const body = document.body, style = body ? getComputedStyle(body) : null;
      const bodyVisible = !!(body && body.getClientRects().length &&
        style.display !== 'none' && style.visibility !== 'hidden' &&
        Number(style.opacity || 1) > 0);
      return {
        height:document.documentElement.scrollHeight, viewport:innerHeight, bodyVisible,
        text:bodyVisible ? (body.innerText || '').length : 0, images:document.images.length,
        loaded:[...document.images].filter(i=>i.complete && i.naturalWidth>0).length
      };
    }""")
    height = max(0, int(initial.get("height") or 0))
    viewport = max(1, int(initial.get("viewport") or 1))
    positions, samples = [], []
    for step in range(max_steps):
        current_height = int(await page.evaluate("() => document.documentElement.scrollHeight"))
        max_y = max(0, current_height - viewport)
        y = min(step * viewport, max_y)
        if positions and y == positions[-1]:
            break
        await page.evaluate("(y) => window.scrollTo(0, y)", y)
        await page.wait_for_timeout(delay_ms)
        sample = await page.evaluate("""() => {
          const body = document.body, style = body ? getComputedStyle(body) : null;
          const bodyVisible = !!(body && body.getClientRects().length &&
            style.display !== 'none' && style.visibility !== 'hidden' &&
            Number(style.opacity || 1) > 0);
          return {
            height:document.documentElement.scrollHeight, bodyVisible,
            text:bodyVisible ? (body.innerText || '').length : 0,
            images:document.images.length,
            loaded:[...document.images].filter(i=>i.complete && i.naturalWidth>0).length
          };
        }""")
        positions.append(y)
        samples.append({k:int(v or 0) for k,v in sample.items()})
        if y >= max(0, int(sample.get("height") or 0) - viewport):
            # One additional settle pass can reveal content appended at the bottom.
            await page.wait_for_timeout(delay_ms)
            next_height = int(await page.evaluate("() => document.documentElement.scrollHeight"))
            if next_height <= int(sample.get("height") or 0):
                break
    final = await page.evaluate("""() => {
      const body = document.body, style = body ? getComputedStyle(body) : null;
      const bodyVisible = !!(body && body.getClientRects().length &&
        style.display !== 'none' && style.visibility !== 'hidden' &&
        Number(style.opacity || 1) > 0);
      return {
        height:document.documentElement.scrollHeight, bodyVisible,
        text:bodyVisible ? (body.innerText || '').length : 0,
        images:document.images.length,
        loaded:[...document.images].filter(i=>i.complete && i.naturalWidth>0).length
      };
    }""")
    await page.evaluate("() => window.scrollTo(0, 0)")
    return {
        "initial_document_height": height,
        "final_document_height": int(final.get("height") or 0),
        "viewport_height": viewport,
        "scroll_positions": positions,
        "steps": len(positions),
        "bottom_reached": bool(positions and positions[-1] >= max(0, int(final.get("height") or 0) - viewport)),
        "initial_text_length": int(initial.get("text") or 0),
        "final_text_length": int(final.get("text") or 0),
        "text_growth": max(0, int(final.get("text") or 0) - int(initial.get("text") or 0)),
        "initial_image_count": int(initial.get("images") or 0),
        "final_image_count": int(final.get("images") or 0),
        "loaded_image_count": int(final.get("loaded") or 0),
        "samples": samples[:30],
        "lazy_content_detected": bool(
            int(final.get("height") or 0) > height
            or int(final.get("text") or 0) > int(initial.get("text") or 0)
            or int(final.get("images") or 0) > int(initial.get("images") or 0)
        ),
    }


def _build_site_hierarchy(records: list[dict]) -> list[dict]:
    """Build a cycle-safe tree; invalid or missing parent links remain visible as roots."""
    nodes = {}
    for record in records:
        url = str(record.get("source_url") or "")
        if not url or url in nodes:
            continue
        try:
            level = max(1, min(1000, int(record.get("site_level") or 1)))
        except (TypeError, ValueError, OverflowError):
            level = 1
        nodes[url] = {
            "url": url, "title": record.get("title") or url,
            "level": level,
            "parent_url": str(record.get("parent_url") or ""),
            "categories": list(record.get("page_categories") or []),
            "content_modules": list(record.get("content_modules") or []),
            "discovery_source": record.get("discovery_source") or "unknown",
            "relationship_status": "root",
            "children": [],
        }
    roots = []
    for url, node in nodes.items():
        parent_url = node["parent_url"]
        if not parent_url:
            roots.append(node)
            continue
        parent = nodes.get(parent_url)
        if parent is None:
            node["relationship_status"] = "missing_parent"
            roots.append(node)
            continue
        # Crawl depth must strictly decrease along parent edges. This prevents
        # self-links, cycles and inconsistent same-level parentage from hiding nodes.
        if parent_url == url or parent["level"] >= node["level"]:
            node["relationship_status"] = "invalid_parent_order"
            roots.append(node)
            continue
        node["relationship_status"] = "linked"
        parent["children"].append(node)

    def sort_nodes(items):
        items.sort(key=lambda item: (item["level"], item["title"], item["url"]))
        for item in items:
            sort_nodes(item["children"])
    sort_nodes(roots)
    return roots


def _detect_authentication_wall(
    url: str, title: str = "", headings: list | None = None,
    text_blocks: list | None = None, controls: list | None = None,
) -> dict:
    """Detect strong login-wall evidence without retaining credentials or page text."""
    parsed = urlparse(str(url or ""))
    login_path = bool(re.search(
        r"(?:^|/)(?:login|log-in|signin|sign-in|authenticate|sso)(?:/|$)",
        parsed.path or "", re.I,
    ))
    visible_controls = [item for item in (controls or []) if isinstance(item, dict)]
    password_field = any(
        str(item.get("type") or "").strip().lower() == "password"
        for item in visible_controls
    )
    auth_copy = re.compile(
        r"\b(?:sign\s*in|log\s*in|login|authenticate|one[- ]time\s+code)\b"
        r"|登录|登入|验证身份|输入密码|账号密码",
        re.I,
    )
    evidence_text = " ".join(
        [str(title or "")]
        + [str(item) for item in (headings or [])[:12]]
        + [str(item) for item in (text_blocks or [])[:8]]
        + [str(item.get("label") or "") for item in visible_controls[:30]]
    )[:5000]
    auth_language = bool(auth_copy.search(evidence_text))
    required = password_field and (login_path or auth_language)
    evidence = []
    if password_field:
        evidence.append("visible_password_field")
    if login_path:
        evidence.append("authentication_route")
    if auth_language:
        evidence.append("authentication_language")
    return {
        "status": "login_required" if required else "not_detected",
        "login_wall_detected": required,
        "evidence": evidence,
        "credentials_collected": False,
    }


def _asset_component_summary(records: list[dict]) -> dict:
    """Summarize asset-to-component links with separate reference and unique-asset metrics."""
    component_index = {}
    component_asset_keys = set()
    asset_reference_count = associated_reference_count = 0
    assets_without_url_count = 0
    asset_type_counts = {}
    unique_assets = {}
    for record in records:
        if not isinstance(record, dict):
            continue
        access_status = record.get("access_status")
        if access_status and access_status not in ("captured", "capture_incomplete"):
            continue
        page_url = str(record.get("source_url") or "")
        page_assets = record.get("asset_metadata") or []
        if not isinstance(page_assets, list):
            continue
        for asset_index, asset in enumerate(page_assets):
            if not isinstance(asset, dict):
                continue
            asset_reference_count += 1
            asset_type = str(asset.get("asset_type") or "other")[:40]
            asset_type_counts[asset_type] = asset_type_counts.get(asset_type, 0) + 1
            asset_url = str(asset.get("url") or "").strip()
            if not asset_url:
                assets_without_url_count += 1
            refs = [ref for ref in (asset.get("component_refs") or []) if isinstance(ref, dict)]
            if refs:
                associated_reference_count += 1
            identity = asset_url or f"__missing_url__:{page_url}:{asset_index}"
            if asset_url:
                unique_entry = unique_assets.setdefault(identity, {
                    "asset_type": asset_type, "associated": False,
                })
                if refs:
                    unique_entry["associated"] = True

            for ref in refs[:12]:
                component_id = str(ref.get("component_id") or "")[:80]
                if not component_id:
                    continue
                key = (page_url, component_id)
                entry = component_index.setdefault(key, {
                    "source_url": page_url,
                    "component_id": component_id,
                    "component_node_index": ref.get("component_node_index"),
                    "component_tag": str(ref.get("component_tag") or "")[:40],
                    "component_role": str(ref.get("component_role") or "")[:40],
                    "component_class_hint": str(ref.get("component_class_hint") or "")[:100],
                    "component_bounds": ref.get("component_bounds") if isinstance(ref.get("component_bounds"), dict) else {},
                    "component_type": str(ref.get("component_type") or "unknown")[:40],
                    "component_label": str(ref.get("component_label") or "")[:120],
                    "component_heading": str(ref.get("component_heading") or "")[:120],
                    "asset_count": 0, "reference_count": 0, "asset_types": {},
                })
                association_key = (page_url, identity, component_id)
                if association_key not in component_asset_keys:
                    component_asset_keys.add(association_key)
                    entry["asset_count"] += 1
                    entry["asset_types"][asset_type] = entry["asset_types"].get(asset_type, 0) + 1
                    try:
                        entry["reference_count"] += max(1, min(1000, int(ref.get("reference_count") or 1)))
                    except (TypeError, ValueError, OverflowError):
                        entry["reference_count"] += 1

    unique_asset_count = len(unique_assets)
    associated_unique_asset_count = sum(bool(item["associated"]) for item in unique_assets.values())
    unassociated_unique_asset_count = unique_asset_count - associated_unique_asset_count
    components = sorted(
        component_index.values(),
        key=lambda item: (-item["asset_count"], item["source_url"], item["component_id"]),
    )
    return {
        "page_count": len(records),
        # Legacy reference counters are retained for existing report consumers.
        "asset_count": asset_reference_count,
        "associated_asset_count": associated_reference_count,
        "unassociated_asset_count": asset_reference_count - associated_reference_count,
        "association_rate": round(associated_reference_count / asset_reference_count, 4) if asset_reference_count else 0,
        "asset_reference_count": asset_reference_count,
        "assets_without_url_count": assets_without_url_count,
        "unique_asset_count": unique_asset_count,
        "associated_unique_asset_count": associated_unique_asset_count,
        "unassociated_unique_asset_count": unassociated_unique_asset_count,
        "unique_association_rate": round(associated_unique_asset_count / unique_asset_count, 4) if unique_asset_count else 0,
        "component_count": len(component_index),
        "asset_type_counts": asset_type_counts,
        "components": components[:100],
    }

def _spa_runtime_summary(records: list[dict]) -> dict:
    """Aggregate observed client-rendering and routing hints without assuming a framework."""
    frameworks = {}
    routing_modes = {}
    mounted_pages = 0
    route_link_count = 0
    diagnosed_pages = 0
    for record in records:
        info = record.get("spa_runtime")
        if not isinstance(info, dict):
            continue
        diagnosed_pages += 1
        framework = str(info.get("framework") or "unknown")[:40]
        mode = str(info.get("routing_mode") or "unknown")[:40]
        frameworks[framework] = frameworks.get(framework, 0) + 1
        routing_modes[mode] = routing_modes.get(mode, 0) + 1
        mounted_pages += bool(info.get("app_mount_detected"))
        route_link_count += max(0, min(int(info.get("client_route_link_count") or 0), 500))
    return {
        "page_count": len(records),
        "diagnosed_page_count": diagnosed_pages,
        "framework_counts": frameworks,
        "routing_mode_counts": routing_modes,
        "app_mount_pages": mounted_pages,
        "client_route_link_count": route_link_count,
    }


def _authentication_coverage_summary(records: list[dict]) -> dict:
    """Count authentication walls separately from usable page captures."""
    counts = {"login_required": 0, "not_detected": 0, "unknown": 0}
    for record in records:
        auth = record.get("authentication")
        status = str(auth.get("status") or "unknown") if isinstance(auth, dict) else "unknown"
        counts[status if status in counts else "unknown"] += 1
    total = len(records)
    return {
        "page_count": total,
        "status_counts": counts,
        "login_required_pages": counts["login_required"],
        "login_wall_rate": round(counts["login_required"] / total, 4) if total else 0,
    }


def _interaction_coverage_summary(records: list[dict]) -> dict:
    """Aggregate actual safe-probe attempts separately from skipped and capped candidates."""
    totals = {
        "page_count": len(records), "pages_with_interactions": 0,
        "pages_with_captured_states": 0, "safe_candidates": 0,
        "unsafe_candidates": 0, "attempted_candidates": 0,
        "captured_states": 0, "failed_probes": 0,
        "blocked_external_navigation": 0, "not_visible_or_disabled": 0,
        "skipped_candidates": 0, "probe_disabled_pages": 0,
        "pages_at_probe_limit": 0, "unattempted_safe_candidates": 0,
        "pagination_candidates": 0, "pagination_attempted": 0,
        "pagination_captured": 0, "pagination_skipped": 0,
        "pagination_discovered_pages": 0,
        "tab_candidates": 0, "tab_attempted": 0,
        "tab_captured": 0, "tab_skipped": 0,
        "pages_with_tab_states": 0,
        "captured_dialogs": 0, "captured_popup_panels": 0,
        "captured_tab_panels": 0, "captured_pagination_snapshots": 0,
        "pages_with_dialog_states": 0, "pages_with_popup_states": 0,
        "pages_with_pagination_states": 0,
    }
    for record in records:
        inventory = [
            item for item in (record.get("interaction_inventory") or [])
            if isinstance(item, dict)
        ]
        states = [
            item for item in (record.get("captured_states") or [])
            if isinstance(item, dict)
        ]
        tab_candidates = [
            item for item in inventory
            if item.get("decision") == "semantic_tab"
            or (item.get("decision") == "declared_ui_toggle"
                and str(item.get("toggle") or "").casefold() == "tab")
        ]
        tab_states = [
            item for item in states
            if isinstance(item.get("trigger"), dict)
            and (
                item["trigger"].get("decision") == "semantic_tab"
                or str(item["trigger"].get("toggle") or "").casefold() == "tab"
            )
        ]
        totals["tab_candidates"] += len(tab_candidates)
        totals["tab_attempted"] += sum(
            item.get("probe_result") == "captured"
            or str(item.get("probe_result") or "").startswith("failed:")
            for item in tab_candidates
        )
        totals["tab_captured"] += sum(item.get("probe_result") == "captured" for item in tab_candidates)
        totals["tab_skipped"] += sum(
            item.get("probe_result") in (
                "disabled_by_job_policy", "not_visible_or_disabled",
                "candidate_not_found_after_reload", "blocked_external_navigation",
            )
            for item in tab_candidates
        )
        if tab_states:
            totals["pages_with_tab_states"] += 1
        dialog_count = sum(
            len(state.get("dialogs") or []) for state in states
            if isinstance(state.get("dialogs"), list)
        )
        popup_count = sum(
            len(state.get("popup_panels") or []) for state in states
            if isinstance(state.get("popup_panels"), list)
        )
        tab_panel_count = sum(
            len(state.get("tab_panels") or []) for state in states
            if isinstance(state.get("tab_panels"), list)
        )
        pagination_state_count = sum(
            bool(state.get("pagination")) for state in states
        )
        totals["captured_dialogs"] += dialog_count
        totals["captured_popup_panels"] += popup_count
        totals["captured_tab_panels"] += tab_panel_count
        totals["captured_pagination_snapshots"] += pagination_state_count
        totals["pages_with_dialog_states"] += bool(dialog_count)
        totals["pages_with_popup_states"] += bool(popup_count)
        totals["pages_with_pagination_states"] += bool(pagination_state_count)
        pagination = record.get("pagination_probe_summary")
        if isinstance(pagination, dict):
            totals["pagination_candidates"] += max(0, int(pagination.get("candidate_count") or 0))
            totals["pagination_attempted"] += max(0, int(pagination.get("attempted") or 0))
            totals["pagination_captured"] += max(0, int(pagination.get("captured") or 0))
            totals["pagination_skipped"] += max(0, int(pagination.get("skipped") or 0))
            totals["pagination_discovered_pages"] += len(pagination.get("discovered_pages") or [])
        probe = record.get("interaction_probe_summary")
        if not isinstance(probe, dict):
            probe = {}
        if inventory:
            totals["pages_with_interactions"] += 1
        if states:
            totals["pages_with_captured_states"] += 1
        totals["safe_candidates"] += sum(bool(item.get("safe_to_probe")) for item in inventory)
        totals["unsafe_candidates"] += sum(not bool(item.get("safe_to_probe")) for item in inventory)
        if probe:
            totals["attempted_candidates"] += max(0, int(probe.get("attempted") or 0))
            totals["failed_probes"] += max(0, int(probe.get("failed") or 0))
            totals["skipped_candidates"] += max(0, int(probe.get("skipped") or 0))
            if not probe.get("enabled"):
                totals["probe_disabled_pages"] += 1
            if probe.get("limit_reached"):
                totals["pages_at_probe_limit"] += 1
        else:
            # Backward-compatible aggregation for page records created before probe summaries.
            for item in inventory:
                result = str(item.get("probe_result") or "")
                if result in ("captured", "blocked_external_navigation", "not_visible_or_disabled") or result.startswith("failed:"):
                    totals["attempted_candidates"] += 1
                if result.startswith("failed:"):
                    totals["failed_probes"] += 1
        for item in inventory:
            if item.get("probe_result") == "blocked_external_navigation":
                totals["blocked_external_navigation"] += 1
            elif item.get("probe_result") == "not_visible_or_disabled":
                totals["not_visible_or_disabled"] += 1
        totals["captured_states"] += len(states)
    totals["unattempted_safe_candidates"] = max(
        0, totals["safe_candidates"] - totals["attempted_candidates"] - totals["skipped_candidates"]
    )
    totals["probe_coverage_ratio"] = round(
        totals["attempted_candidates"] / totals["safe_candidates"], 4
    ) if totals["safe_candidates"] else 0
    totals["state_capture_ratio"] = round(
        totals["captured_states"] / totals["attempted_candidates"], 4
    ) if totals["attempted_candidates"] else 0
    return totals

def _hierarchy_integrity_summary(records: list[dict]) -> dict:
    """Summarize linked, root and detached pages using the same conservative rules as the tree."""
    tree = _build_site_hierarchy(records)
    counts = {"root": 0, "linked": 0, "missing_parent": 0, "invalid_parent_order": 0}
    def visit(nodes):
        for node in nodes:
            status = node.get("relationship_status", "root")
            counts[status] = counts.get(status, 0) + 1
            visit(node.get("children") or [])
    visit(tree)
    return {"page_count": sum(counts.values()), "relationship_counts": counts,
            "detached_page_count": counts["missing_parent"] + counts["invalid_parent_order"]}


def _layout_signature(record: dict) -> str:
    """Hash observed hierarchy and computed layout/style hints, excluding page text."""
    elements = []
    for item in (record.get("dom_elements") or [])[:180]:
        if not isinstance(item, dict):
            continue
        bounds = item.get("bounds") if isinstance(item.get("bounds"), dict) else {}
        layout = item.get("layout") if isinstance(item.get("layout"), dict) else {}
        visual = item.get("visual") if isinstance(item.get("visual"), dict) else {}
        elements.append({
            "node_index": item.get("node_index"),
            "parent_index": item.get("parent_index"),
            "tag": str(item.get("tag") or "")[:24],
            "role": str(item.get("role") or "")[:40],
            "class_hint": str(item.get("class_hint") or "")[:80],
            "bounds": {
                key: bounds.get(key) for key in ("x", "y", "width", "height")
            },
            "layout": {
                key: layout.get(key) for key in (
                    "display", "position", "flex_direction", "flex_wrap",
                    "grid_template_columns", "grid_template_rows", "gap",
                    "padding", "margin", "align_items", "justify_content", "overflow",
                )
            },
            "visual": {
                key: visual.get(key) for key in (
                    "color", "background_color", "font_family", "font_size",
                    "font_weight", "line_height", "border_radius", "border", "box_shadow",
                )
            },
        })
    projection = {
        "sections": sorted({
            (str(x.get("tag") or ""), str(x.get("role") or ""), str(x.get("class_hint") or "")[:80])
            for x in (record.get("sections") or []) if isinstance(x, dict)
        }),
        "elements": elements,
        "design": {
            key: (record.get("design_tokens") or {}).get(key)
            for key in ("body_font", "body_size", "body_background", "main_width")
        },
        "responsive_layout": [
            {
                "width": (item.get("viewport") or {}).get("width"),
                "height": (item.get("viewport") or {}).get("height"),
                "horizontal_overflow": bool(item.get("horizontal_overflow")),
                "components": [
                    {
                        key: component.get(key)
                        for key in (
                            "tag", "role", "class_hint", "display", "flex_direction",
                            "grid_template_columns", "gap",
                        )
                    }
                    for component in (item.get("components") or [])[:100]
                    if isinstance(component, dict)
                ],
            }
            for item in ((record.get("responsive_layout") or {}).get("snapshots") or [])[:3]
            if isinstance(item, dict)
        ],
    }
    raw = json.dumps(projection, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


async def _wait_for_page_ready(page, settle_ms: int, timeout_ms: int) -> dict:
    """Wait for SPA hydration and a stable DOM without requiring network-idle forever."""
    network_idle_waited = False
    try:
        await page.wait_for_load_state("networkidle", timeout=min(timeout_ms, 5000))
        network_idle_waited = True
    except Exception:
        pass

    deadline = asyncio.get_running_loop().time() + min(max(timeout_ms / 1000, 5), 10)
    previous = None
    stable_samples = 0
    samples = 0
    while asyncio.get_running_loop().time() < deadline:
        try:
            current = await page.evaluate("""() => {
              const body = document.body;
              const style = body ? getComputedStyle(body) : null;
              const bodyVisible = !!(body && body.getClientRects().length &&
                style.display !== 'none' && style.visibility !== 'hidden' &&
                Number(style.opacity || 1) > 0);
              return {
                ready: document.readyState,
                bodyVisible,
                text: bodyVisible ? (body.innerText || '').trim().length : 0,
                height: document.documentElement?.scrollHeight || 0,
                images: document.images?.length || 0,
                loadedImages: [...(document.images || [])].filter(i => i.complete && i.naturalWidth > 0).length
              };
            }""")
        except Exception:
            break
        samples += 1
        if current == previous and (current["ready"] == "complete" or current["text"] > 0):
            stable_samples += 1
        else:
            stable_samples = 0
        previous = current
        if stable_samples >= 3:
            break
        await page.wait_for_timeout(350)

    await page.wait_for_timeout(min(max(int(settle_ms), 1000), 3000))
    return {
        "network_idle": network_idle_waited,
        "stability_samples": samples,
        "dom_stable": stable_samples >= 3,
        "body_text_length": int((previous or {}).get("text") or 0),
        "document_height": int((previous or {}).get("height") or 0),
        "image_count": int((previous or {}).get("images") or 0),
        "loaded_image_count": int((previous or {}).get("loadedImages") or 0),
    }


def _response_content_type(response) -> str:
    """Read the main document MIME type safely, including navigation without a response."""
    headers = getattr(response, "headers", None) or {}
    if not isinstance(headers, dict):
        return ""
    return str(headers.get("content-type") or headers.get("Content-Type") or "")[:160]


def _is_html_document_content_type(content_type: str) -> bool:
    """Reject API/script payloads masquerading as successfully captured web pages."""
    value = str(content_type or "").split(";", 1)[0].strip().lower()
    if not value:
        return True  # Some valid origins omit Content-Type; DOM evidence still applies.
    return value in {"text/html", "application/xhtml+xml"}


def _looks_like_source_payload(value: str) -> bool:
    """Detect a source-code dump rendered as page text, without treating ordinary prose as code."""
    sample = str(value or "")[:12000]
    if len(sample) < 160:
        return False
    signals = (
        r"\b(?:const|let|var)\s+[$\w]+\s*=",
        r"\bfunction\s*[$\w]*\s*\(",
        r"\bdocument\.(?:querySelector|addEventListener|createElement)",
        r"\bwindow\.(?:location|addEventListener|__)",
        r"\b(?:import|export)\s+(?:default|[$\w*{])",
        r"=>\s*[{(]",
    )
    hits = sum(1 for pattern in signals if re.search(pattern, sample))
    code_markers = sum(sample.count(token) for token in ("{", "}", ";", "=>", "})();", "</script>"))
    return hits >= 2 and code_markers >= 5


def _classify_page(record: dict, url: str) -> list[str]:
    """Provide transparent keyword-based page labels; this is classification, not an AI claim."""
    parsed = urlparse(url)
    haystack = " ".join([
        str(record.get("title", "")), parsed.path,
        " ".join(str(x) for x in record.get("headings", [])[:80]),
        " ".join(str(x) for x in record.get("text_blocks", [])[:80]),
        " ".join(str(x.get("label", "")) for x in record.get("controls", [])[:100]),
        " ".join(str(x.get("label", "")) for x in record.get("links", [])[:100]),
    ]).lower()
    rules = [
        ("宠物与成长", ("宠物", "成长档案", "pet", "growth")),
        ("商城与商品", ("商城", "小卖部", "商品", "购物", "shop", "store", "product", "cart")),
        ("排行榜与竞赛", ("排行榜", "排名", "排行", "leaderboard", "ranking", "competition")),
        ("社区与互动", ("社区", "动态", "评论", "评价", "community", "feed", "comment")),
        ("教师与班级管理", ("教师", "老师", "班级", "阅卷", "teacher", "classroom", "grading")),
        ("学生与学习任务", ("学生", "作业", "学习任务", "student", "assignment", "lesson")),
        ("家长与家庭管理", ("家长", "家庭", "parent", "family")),
        ("帮助与文档", ("帮助", "文档", "教程", "常见问题", "help", "documentation", "guide", "faq")),
        ("账户与设置", ("登录", "注册", "个人中心", "设置", "账户", "login", "sign-in", "profile", "settings")),
        ("产品与营销页面", ("产品", "方案", "价格", "product", "solution", "pricing", "features")),
    ]
    labels = [label for label, terms in rules if any(term in haystack for term in terms)]
    return labels or ["其他页面"]


def _derive_content_modules(record: dict) -> list[str]:
    """Derive module names from this site's own headings, section titles and navigation labels."""
    candidates = []
    title = str(record.get('title') or '').strip()
    if title:
        candidates.append(title[:100])
    candidates.extend(str(value).strip() for value in (record.get('headings') or [])[:40])
    candidates.extend(str(item.get('heading') or '').strip() for item in (record.get('sections') or [])[:60] if isinstance(item, dict))
    candidates.extend(str(item.get('label') or '').strip() for item in (record.get('links') or [])[:80] if isinstance(item, dict))
    ignored = {'首页', '返回', '更多', '查看详情', '了解更多', '登录', '注册', '退出', 'home', 'back', 'more', 'next', 'previous'}
    result = []
    seen = set()
    for value in candidates:
        clean = re.sub(r'\s+', ' ', value).strip(' -|·:：')
        key = clean.casefold()
        if len(clean) < 2 or key in seen or key in ignored:
            continue
        if clean.startswith(('http://', 'https://', 'javascript:')):
            continue
        seen.add(key)
        result.append(clean[:100])
        if len(result) >= 30:
            break
    return result


def _derive_layout_tree(record: dict) -> dict:
    """Build a bounded, evidence-backed DOM/layout tree from visible element observations."""
    elements = []
    seen_indexes = set()
    for item in (record.get("dom_elements") or []):
        if not isinstance(item, dict):
            continue
        index = item.get("node_index")
        if not isinstance(index, int) or isinstance(index, bool) or index < 0 or index >= 180 or index in seen_indexes:
            continue
        seen_indexes.add(index)
        elements.append(item)
        if len(elements) >= 180:
            break
    def bounded_int(value):
        try:
            return max(-100000, min(100000, int(value or 0)))
        except (TypeError, ValueError, OverflowError):
            return 0
    nodes = {}
    roots = []
    for item in elements:
        index = item["node_index"]
        bounds = item.get("bounds") if isinstance(item.get("bounds"), dict) else {}
        layout = item.get("layout") if isinstance(item.get("layout"), dict) else {}
        visual = item.get("visual") if isinstance(item.get("visual"), dict) else {}
        node = {
            "id": "dom-%d" % index,
            "tag": str(item.get("tag") or "unknown")[:24],
            "role": str(item.get("role") or "")[:40],
            "label": str(item.get("label") or item.get("text") or "")[:120],
            "class_hint": str(item.get("class_hint") or "")[:100],
            "interactive": bool(item.get("interactive")),
            "bounds": {
                key: bounded_int(bounds.get(key))
                for key in ("x", "y", "width", "height")
            },
            "layout": {
                key: str(layout.get(key) or "")[:160]
                for key in (
                    "display", "position", "flex_direction", "flex_wrap",
                    "grid_template_columns", "grid_template_rows", "gap",
                    "padding", "margin", "align_items", "justify_content", "overflow",
                )
            },
            "visual": {
                key: str(visual.get(key) or "")[:160]
                for key in (
                    "color", "background_color", "font_family", "font_size",
                    "font_weight", "line_height", "border_radius", "border", "box_shadow",
                )
            },
            "children": [],
        }
        nodes[index] = node
    for item in elements:
        index = item["node_index"]
        parent_index = item.get("parent_index")
        if isinstance(parent_index, int) and parent_index in nodes and parent_index != index:
            nodes[parent_index]["children"].append(nodes[index])
        else:
            roots.append(nodes[index])
    return {
        "schema": "visible_dom_layout_tree_v1",
        "node_count": len(nodes),
        "root_count": len(roots),
        "truncated": len(record.get("dom_elements") or []) >= 180,
        "nodes": roots[:40],
    }


def _derive_structural_understanding(record: dict, url: str) -> dict:
    """Describe page archetypes from observed structure, never from a site-specific taxonomy."""
    sections = [item for item in (record.get("sections") or []) if isinstance(item, dict)]
    controls = [item for item in (record.get("controls") or []) if isinstance(item, dict)]
    links = [item for item in (record.get("links") or []) if isinstance(item, dict)]
    navigation = [item for item in (record.get("navigation") or []) if isinstance(item, dict)]
    assets = [item for item in (record.get("asset_metadata") or []) if isinstance(item, dict)]
    elements = [item for item in (record.get("dom_elements") or []) if isinstance(item, dict)]
    headings = [str(item).strip() for item in (record.get("headings") or []) if str(item).strip()]
    tags = [str(item.get("tag") or "").casefold() for item in elements]
    roles = [str(item.get("role") or "").casefold() for item in sections + elements]
    classes = " ".join(str(item.get("class_hint") or "").casefold() for item in sections + elements)
    path_parts = [part for part in urlparse(url).path.split("/") if part]
    form_count = tags.count("form")
    table_count = tags.count("table") + sum(1 for item in elements if "grid" in str(item.get("role") or "").casefold())
    image_count = sum(1 for item in assets if str(item.get("asset_type") or "").casefold() in ("image", "img"))
    evidence = {
        "heading_count": len(headings),
        "section_count": len(sections),
        "navigation_landmark_count": len(navigation),
        "navigation_link_count": sum(len(item.get("links") or []) for item in navigation),
        "link_count": len(links),
        "control_count": len(controls),
        "form_count": form_count,
        "table_or_grid_count": table_count,
        "image_asset_count": image_count,
        "path_segment_count": len(path_parts),
        "semantic_roles": sorted(set(role for role in roles if role)),
    }
    archetypes = []

    def add(label: str, confidence: float, basis: list[str]):
        if basis:
            archetypes.append({
                "label": label,
                "confidence": round(min(0.99, max(0.35, confidence)), 2),
                "evidence": basis[:5],
            })

    nav_links = evidence["navigation_link_count"]
    if nav_links >= 3:
        add("navigation_hub", 0.55 + min(nav_links, 20) / 50, [f"navigation_links:{nav_links}"])
    if form_count or sum(1 for item in controls if item.get("inside_form")) >= 2:
        add("form_workflow", 0.62 + min(form_count, 3) * 0.08, [f"forms:{form_count}", f"controls:{len(controls)}"])
    if table_count:
        add("data_table_or_grid", 0.7, [f"tables_or_grids:{table_count}"])
    if image_count >= 3:
        add("media_rich_page", 0.58 + min(image_count, 12) / 40, [f"image_assets:{image_count}"])
    if len(sections) >= 3 and len(headings) >= 2:
        add("sectioned_content", 0.6 + min(len(sections), 12) / 40, [f"sections:{len(sections)}", f"headings:{len(headings)}"])
    if any("article" in role for role in roles) or "article" in tags:
        add("article_content", 0.78, ["semantic_article"])
    if any("dialog" in role for role in roles):
        add("dialog_state_present", 0.75, ["visible_dialog_role"])
    if not archetypes and (headings or sections or links or controls):
        add("general_content_page", 0.45, ["observed_page_structure"])
    return {
        "understanding_method": "structural_evidence_v1",
        "page_archetypes": archetypes,
        "classification_evidence": evidence,
        "understanding_confidence": round(max((item["confidence"] for item in archetypes), default=0.0), 2),
    }


async def _responsive_layout_snapshot(page, width: int, height: int) -> dict:
    """Measure rendered layout at one viewport without clicking controls or collecting form values."""
    await page.set_viewport_size({"width": int(width), "height": int(height)})
    await page.wait_for_timeout(120)
    result = await page.evaluate("""() => {
      const visible = el => {
        if (!el || !el.getClientRects().length) return false;
        const style = getComputedStyle(el);
        return style.display !== 'none' && style.visibility !== 'hidden' &&
          Number(style.opacity || 1) > 0;
      };
      const nodes = [...document.querySelectorAll('body *')].filter(visible).slice(0, 100);
      const components = nodes.map((el, index) => {
        const style = getComputedStyle(el), rect = el.getBoundingClientRect();
        return {
          node_index: index,
          tag: el.tagName.toLowerCase(),
          role: el.getAttribute('role') || '',
          class_hint: String(el.className?.baseVal || el.className || '').slice(0, 80),
          bounds: {
            x: Math.round(rect.x), y: Math.round(rect.y),
            width: Math.round(rect.width), height: Math.round(rect.height)
          },
          display: style.display, position: style.position,
          flex_direction: style.flexDirection,
          grid_template_columns: style.gridTemplateColumns,
          gap: style.gap, font_size: style.fontSize,
          visible: rect.width > 0 && rect.height > 0
        };
      });
      return {
        viewport: {width: window.innerWidth, height: window.innerHeight},
        document: {
          width: Math.max(document.documentElement.scrollWidth, document.body?.scrollWidth || 0),
          height: Math.max(document.documentElement.scrollHeight, document.body?.scrollHeight || 0)
        },
        horizontal_overflow: Math.max(document.documentElement.scrollWidth, document.body?.scrollWidth || 0) > window.innerWidth + 2,
        visible_node_count: nodes.length,
        grid_node_count: components.filter(item => item.display === 'grid' || item.display === 'inline-grid').length,
        flex_node_count: components.filter(item => item.display === 'flex' || item.display === 'inline-flex').length,
        components
      };
    }""")
    result["viewport"]["requested_width"] = int(width)
    result["viewport"]["requested_height"] = int(height)
    return result


def _summarize_responsive_snapshots(snapshots: list[dict]) -> dict:
    """Compare bounded responsive observations by stable per-snapshot component descriptors."""
    valid = [item for item in snapshots if isinstance(item, dict) and isinstance(item.get("viewport"), dict)]
    widths = [int(item["viewport"].get("width") or 0) for item in valid]
    overflow_widths = [
        int(item["viewport"].get("width") or 0)
        for item in valid if item.get("horizontal_overflow")
    ]
    layout_keys = {}
    for snapshot in valid:
        width = int(snapshot["viewport"].get("width") or 0)
        for component in snapshot.get("components", [])[:100]:
            if not isinstance(component, dict):
                continue
            key = (
                str(component.get("tag") or ""),
                str(component.get("role") or ""),
                str(component.get("class_hint") or ""),
                int(component.get("node_index") or 0),
            )
            layout = {
                name: component.get(name)
                for name in ("display", "flex_direction", "grid_template_columns", "gap")
            }
            layout_keys.setdefault(key, {})[width] = layout
    changed_components = []
    for key, observations in layout_keys.items():
        signatures = {
            json.dumps(value, ensure_ascii=False, sort_keys=True)
            for value in observations.values()
        }
        if len(signatures) > 1:
            changed_components.append({
                "tag": key[0], "role": key[1], "class_hint": key[2],
                "observed_widths": sorted(observations),
            })
    return {
        "schema": "responsive_layout_observation_v1",
        "viewport_count": len(valid),
        "observed_widths": sorted(set(widths)),
        "horizontal_overflow_widths": sorted(set(overflow_widths)),
        "overflow_detected": bool(overflow_widths),
        "components_with_layout_changes": changed_components[:60],
        "layout_change_component_count": len(changed_components),
        "complete": len(valid) >= 2,
    }


async def _page_inventory(
    page, url: str, allow: set[str], prefixes: tuple[str, ...],
    resource_scopes: dict[str, tuple[str, ...]],
) -> dict:
    """Inventory visible text, semantic and custom DOM, controls, and authorized asset metadata."""
    observed = await page.evaluate("""() => {
      const visible = el => {
        if (!el || !el.getClientRects().length) return false;
        const style = getComputedStyle(el);
        return style.visibility !== 'hidden' && style.display !== 'none' &&
          Number(style.opacity || 1) > 0;
      };
      const clean = value => String(value || '').replace(/\\s+/g, ' ').trim();
      const text = el => clean(
        el?.innerText || el?.getAttribute?.('aria-label') ||
        el?.getAttribute?.('title') || el?.getAttribute?.('alt') || ''
      ).slice(0, 160);
      const heading = el => text(el.querySelector(
        'h1,h2,h3,h4,[role="heading"],[class*="title"],[class*="heading"]'
      ));
      const semanticSections = [...document.querySelectorAll(
        'header,nav,main,aside,footer,section,article,[role="dialog"],[aria-modal="true"]'
      )];
      const visibleDialogs = [...document.querySelectorAll(
        '[role="dialog"],[aria-modal="true"],.modal.show,[data-state="open"],' +
        '[data-radix-dialog-content]'
      )].filter(visible).slice(0,10).map(el => ({
        role:el.getAttribute('role') || '',
        heading:heading(el),
        label:clean(el.getAttribute('aria-label') || el.getAttribute('aria-labelledby') || '').slice(0,120),
        text_preview:clean(el.innerText || '').slice(0,400),
        controls:[...el.querySelectorAll('button,[role="button"],[role="tab"],input,select,textarea')]
          .filter(visible).slice(0,15).map(control => ({
            tag:control.tagName.toLowerCase(),
            role:control.getAttribute('role') || '',
            label:text(control),
            type:control.getAttribute('type') || '',
            disabled:!!control.disabled,
            expanded:control.getAttribute('aria-expanded')
          })),
        link_count:el.querySelectorAll('a[href],[role="link"]').length
      }));
      const customSections = [...document.querySelectorAll(
        '[data-section],[class*="section"],[class*="panel"],[class*="card"]'
      )];
      const sections = [...new Set([...semanticSections, ...customSections])]
        .filter(visible).slice(0, 160).map(el => ({
          tag:el.tagName.toLowerCase(),role:el.getAttribute('role'),
          heading:heading(el),class_hint:String(el.className || '').slice(0,100),
          text_preview:clean(el.innerText || '').slice(0,180)
        }));
      const linkMap = new Map();
      const linkSelector = 'a[href],[role="link"][href],[role="link"][data-href],[data-href],button[data-route],[role="button"][data-route],[data-to],router-link[to],[routerlink]';
      [...document.querySelectorAll(linkSelector)].filter(visible).slice(0,800).forEach(el => {
        const routeAttributes = ['href','data-href','data-route','data-to','routerlink','to'];
        const hrefSource = routeAttributes.find(name => el.hasAttribute(name) && el.getAttribute(name));
        const raw = hrefSource ? el.getAttribute(hrefSource) : '';
        let href = '';
        try { href = new URL(raw, document.baseURI).href; } catch (_) {}
        if (!href || linkMap.has(href)) return;
        const label = text(el);
        linkMap.set(href, {
          href,label,role:el.getAttribute('role'),
          rel:el.getAttribute('rel') || '',class_hint:String(el.className || '').slice(0,100),
          href_source:hrefSource || 'unknown',
          pagination:!!(/(下一页|上一页|前一页|翻页|页码|next page|previous page|pagination|^(next|prev|older|newer|[›»‹«])$)/i.test(label) || /next|prev|pagination|page-link/i.test(String(el.className || '') + ' ' + (el.getAttribute('rel') || '')))
        });
      });
      const visibleLinkElements = [...document.querySelectorAll(linkSelector)].filter(visible);
      const links = [...linkMap.values()].slice(0,400);
      const routerAttributeCandidateCount = visibleLinkElements.filter(el =>
        ['data-href','data-route','data-to','routerlink','to'].some(name => el.hasAttribute(name) && el.getAttribute(name))
      ).length;
      const paginationCandidateCount = [...document.querySelectorAll(
        'a[rel="next"],a[rel="prev"],[aria-label*="next" i],[aria-label*="previous" i],' +
        '[aria-label*="下一页"],[aria-label*="上一页"],.pagination a,.page-link,' +
        '[aria-label*="page" i],[aria-label*="页"],[data-page][data-href],' +
        'button[aria-label*="下一页"],button[aria-label*="上一页"]'
      )].filter(visible).length;
      const visibleDialogCount = [...document.querySelectorAll(
        '[role="dialog"],[aria-modal="true"],.modal.show,[data-state="open"]'
      )].filter(visible).length;
      const visibleTabCount = [...document.querySelectorAll('[role="tab"]')].filter(visible).length;
      const expandedControlCount = [...document.querySelectorAll('[aria-expanded="true"]')].filter(visible).length;
      const navigation = [...document.querySelectorAll('nav,[role="navigation"],header nav,aside nav')]
        .filter(visible).slice(0,40).map((nav,index)=>({
          index, label:clean(nav.getAttribute('aria-label') || nav.innerText || '').slice(0,500),
          links:[...nav.querySelectorAll('a[href],[role="link"][href],[role="link"][data-href],[data-href],button[data-route],[role="button"][data-route],[data-to],router-link[to],[routerlink]')]
            .filter(visible).slice(0,80).map(el=>{
              const routeAttributes=['href','data-href','data-route','data-to','routerlink','to'];
              const hrefSource=routeAttributes.find(name=>el.hasAttribute(name) && el.getAttribute(name));
              const raw=hrefSource ? el.getAttribute(hrefSource) : '';
              let href='';try{href=new URL(raw,document.baseURI).href;}catch(_){}
              return {label:text(el),href,href_source:hrefSource || 'unknown'};
            }).filter(item=>item.href)
        }));
      const pagination = [...document.querySelectorAll(
        'a[rel="next"],a[rel="prev"],[aria-label*="next" i],[aria-label*="previous" i],'
        + '[aria-label*="下一页"],[aria-label*="上一页"],.pagination a,.page-link,'
        + '[aria-label*="page" i],[aria-label*="页"],[data-page][data-href],'
        + 'button[aria-label*="下一页"],button[aria-label*="上一页"]'
      )].filter(visible).slice(0,160).map(el=>({
        tag:el.tagName.toLowerCase(),label:text(el),href:el.href || el.getAttribute('data-href') || '',
        disabled:!!el.disabled || el.getAttribute('aria-disabled')==='true',
        current:el.getAttribute('aria-current') || '',rel:el.getAttribute('rel') || '',page:el.getAttribute('data-page') || ''
      }));
      const controlSelector = [
        'button','[role="button"]','[role="tab"]','input','select','textarea',
        '[tabindex]:not([tabindex="-1"])','[aria-haspopup]','[aria-expanded]','[onclick]'
      ].join(',');
      const controls = [...document.querySelectorAll(controlSelector)]
        .filter(visible).slice(0,300).map(el => ({
          tag:el.tagName.toLowerCase(),role:el.getAttribute('role'),
          label:clean(el.getAttribute('aria-label') || el.innerText ||
            el.getAttribute('placeholder') || el.getAttribute('title') ||
            el.getAttribute('alt') || '').slice(0,120),
          type:el.getAttribute('type'),disabled:!!el.disabled,
          tabindex:el.getAttribute('tabindex'),
          expanded:el.hasAttribute('aria-expanded') ? el.getAttribute('aria-expanded') : null
        }));
      const bodyElement = document.body;
      const bodyStyle = bodyElement ? getComputedStyle(bodyElement) : null;
      const bodyVisible = !!(bodyElement && bodyElement.getClientRects().length &&
        bodyStyle.display !== 'none' && bodyStyle.visibility !== 'hidden' &&
        Number(bodyStyle.opacity || 1) > 0);
      const cloakAttributes = ['un-cloak','v-cloak','x-cloak','data-cloak']
        .filter(name => bodyElement?.hasAttribute(name));
      const rawBodyText = bodyVisible ? (bodyElement.innerText || '') : '';
      const rawLines = rawBodyText
        .replace(/\\r/g, '').split(/\\n+/).map(clean).filter(line => line.length > 1);
      const textBlocks = rawLines.slice(0,120).map(line => line.slice(0,320));

      const directText = el => [...el.childNodes]
        .filter(node => node.nodeType === Node.TEXT_NODE)
        .map(node => node.nodeValue || '').join(' ');
      const visibleDomElements = [...document.querySelectorAll('body *')]
        .filter(visible).slice(0,180);
      const visibleDomIndex = new Map(visibleDomElements.map((el,index)=>[el,index]));
      const domElements = visibleDomElements.map((el,index) => {
          const direct = clean(directText(el));
          const role = el.getAttribute('role') || '';
          const aria = el.getAttribute('aria-label') || el.getAttribute('title') || '';
          const style = getComputedStyle(el);
          const rect = el.getBoundingClientRect();
          const interactive = ['pointer','grab'].includes(style.cursor) ||
            ['button','tab','menuitem','link'].includes(role) ||
            el.hasAttribute('onclick') || el.hasAttribute('tabindex');
          const parentIndex = visibleDomIndex.has(el.parentElement)
            ? visibleDomIndex.get(el.parentElement) : -1;
          return {
            node_index:index,parent_index:parentIndex,
            tag:el.tagName.toLowerCase(),role,
            text:direct.slice(0,180),label:clean(aria).slice(0,120),
            class_hint:String(el.className?.baseVal || el.className || '').slice(0,100),
            interactive,
            bounds:{
              x:Math.round(rect.x),y:Math.round(rect.y),
              width:Math.round(rect.width),height:Math.round(rect.height)
            },
            layout:{
              display:style.display,position:style.position,
              flex_direction:style.flexDirection,flex_wrap:style.flexWrap,
              grid_template_columns:style.gridTemplateColumns,
              grid_template_rows:style.gridTemplateRows,
              gap:style.gap,padding:style.padding,margin:style.margin,
              align_items:style.alignItems,justify_content:style.justifyContent,
              overflow:style.overflow
            },
            visual:{
              color:style.color,background_color:style.backgroundColor,
              font_family:style.fontFamily,font_size:style.fontSize,
              font_weight:style.fontWeight,line_height:style.lineHeight,
              border_radius:style.borderRadius,border:style.border,
              box_shadow:style.boxShadow
            }
          };
        }).filter(item => item.text.length > 1 || item.label || item.role || item.interactive);

      const assetMap = new Map();
      const absoluteUrl = value => {
        try { return new URL(String(value || '').trim(), document.baseURI).href; }
        catch (_) { return ''; }
      };
      const assetType = (assetUrl, kind) => {
        const path = (() => { try { return new URL(assetUrl).pathname.toLowerCase(); } catch (_) { return ''; } })();
        const ext = (path.match(/\\.([a-z0-9]{2,5})$/) || [,''])[1];
        if (kind === 'media' || kind === 'media_source' || /\\.(mp4|webm|mov|mp3|wav|ogg|m4a)$/i.test(path)) return 'audio_video';
        if (kind === 'svg_image' || ext === 'svg') return 'vector_icon';
        if (/\\.(woff2?|ttf|otf|eot)$/i.test(path)) return 'font';
        if (kind === 'background_image') return 'background';
        if (/\\.(png|jpe?g|gif|webp|avif|bmp|ico)$/i.test(path) || kind === 'image') return 'image';
        return 'other';
      };
      const componentIds = new WeakMap();
      let nextComponentId = 0;
      const componentContext = element => {
        if (!element || element.nodeType !== 1) return null;
        const scope = element.closest(
          'figure,section,article,main,header,footer,nav,aside,[role="region"],' +
          '[role="main"],[role="complementary"],[role="tabpanel"],[role="list"],[role="group"]'
        ) || element.parentElement || document.body;
        if (!scope) return null;
        if (!componentIds.has(scope)) componentIds.set(scope, 'component-' + (++nextComponentId));
        const heading = scope.querySelector('h1,h2,h3,h4,h5,h6,[role="heading"]');
        const label = clean(scope.getAttribute('aria-label') ||
          (heading ? (heading.innerText || heading.textContent || '') : '') ||
          scope.getAttribute('title') || '').slice(0,120);
        let indexedScope = scope;
        while (indexedScope && !visibleDomIndex.has(indexedScope)) {
          indexedScope = indexedScope.parentElement;
        }
        const componentRect = scope.getBoundingClientRect();
        return {
          component_id:componentIds.get(scope),
          component_node_index:indexedScope ? visibleDomIndex.get(indexedScope) : null,
          component_tag:scope.tagName.toLowerCase(),
          component_role:clean(scope.getAttribute('role') || '').slice(0,40),
          component_class_hint:String(scope.className?.baseVal || scope.className || '').slice(0,100),
          component_bounds:{
            x:Math.round(componentRect.x),y:Math.round(componentRect.y),
            width:Math.round(componentRect.width),height:Math.round(componentRect.height)
          },
          component_type:clean(scope.getAttribute('role') || scope.tagName.toLowerCase()).slice(0,40),
          component_label:label,
          component_heading:heading ? clean(heading.innerText || heading.textContent || '').slice(0,120) : ''
        };
      };
      const addAsset = (rawUrl, kind, width, height, alt, loadStatus='unknown', ownerElement=null) => {
        const assetUrl = absoluteUrl(rawUrl);
        if (!assetUrl || /^(data|blob):/i.test(assetUrl)) return;
        const item = assetMap.get(assetUrl) || {
          url:assetUrl,kind,asset_type:assetType(assetUrl, kind),
          extension:((new URL(assetUrl).pathname.toLowerCase().match(/\\.([a-z0-9]{2,5})$/) || [,''])[1]),
          width:width||0,height:height||0,
          alt:alt||'',reference_count:0,load_status:loadStatus,
          source_page_url:location.href,component_refs:[]
        };
        item.reference_count += 1;
        if (item.load_status === 'unknown' && loadStatus !== 'unknown') item.load_status = loadStatus;
        if (!item.width && width) item.width = width;
        if (!item.height && height) item.height = height;
        if (!item.alt && alt) item.alt = alt;
        const component = componentContext(ownerElement);
        if (component) {
          const existing = item.component_refs.find(ref => ref.component_id === component.component_id);
          if (existing) existing.reference_count += 1;
          else if (item.component_refs.length < 12) item.component_refs.push({...component,reference_count:1});
        }
        assetMap.set(assetUrl,item);
      };
      const addSrcset = (value, kind, alt, ownerElement=null) => {
        String(value || '').split(',').slice(0, 30).forEach(candidate => {
          const raw = candidate.trim().split(/\\s+/)[0];
          if (raw) addAsset(raw, kind, 0, 0, alt || '', 'unknown', ownerElement);
        });
      };
      document.querySelectorAll('img').forEach(el => {
        addAsset(el.currentSrc || el.src || el.getAttribute('src'),
          'image', el.naturalWidth, el.naturalHeight, el.alt,
          el.complete ? (el.naturalWidth > 0 ? 'loaded' : 'failed') : 'pending', el);
        addAsset(el.getAttribute('data-src') || el.getAttribute('data-original') ||
          el.getAttribute('data-lazy-src'), 'lazy_data_attribute', 0, 0, el.alt, 'unknown', el);
        addSrcset(el.getAttribute('srcset'), 'image_srcset', el.alt, el);
        addSrcset(el.getAttribute('data-srcset') || el.getAttribute('data-lazy-srcset'),
          'lazy_srcset', el.alt, el);
      });
      document.querySelectorAll('video,audio').forEach(el => {
        addAsset(el.currentSrc || el.src, 'media', el.videoWidth || 0, el.videoHeight || 0,
          el.getAttribute('aria-label') || '',
          el.readyState >= 2 ? 'loaded' : (el.error ? 'failed' : 'pending'), el);
        if (el.tagName.toLowerCase() === 'video')
          addAsset(el.getAttribute('poster'), 'video_poster', 0, 0, el.getAttribute('aria-label') || '', 'unknown', el);
      });
      document.querySelectorAll('video source,audio source,picture source').forEach(el => {
        addAsset(el.getAttribute('src') || el.src, 'media_source', 0, 0, el.getAttribute('type'), 'unknown', el.parentElement || el);
        addSrcset(el.getAttribute('srcset'), 'media_srcset', el.getAttribute('type'), el.parentElement || el);
      });
      document.querySelectorAll('[data-src],[data-original],[data-lazy-src],[data-background]').forEach(el => {
        const raw = el.getAttribute('data-src') || el.getAttribute('data-original') ||
          el.getAttribute('data-lazy-src') || el.getAttribute('data-background');
        addAsset(raw, 'lazy_data_attribute', 0, 0, el.getAttribute('alt') || el.getAttribute('aria-label') || '', 'unknown', el);
        addSrcset(el.getAttribute('data-srcset') || el.getAttribute('data-lazy-srcset'),
          'lazy_srcset', el.getAttribute('alt') || '', el);
      });
      document.querySelectorAll('link[rel~="icon"],link[rel="preload"][as="image"]').forEach(el =>
        addAsset(el.href || el.getAttribute('href'), 'document_resource_hint', 0, 0, el.getAttribute('rel') || '', 'unknown', el)
      );
      document.querySelectorAll('svg image').forEach(el => addAsset(
        el.getAttribute('href') || el.getAttribute('xlink:href') || '',
        'svg_image',0,0,el.getAttribute('aria-label') || '', 'unknown', el
      ));
      const urlPattern = /url\\((?:"|')?(.*?)(?:"|')?\\)/g;
      [...document.querySelectorAll('body *')].filter(visible).slice(0,1400).forEach(el => {
        const style = getComputedStyle(el);
        const cssImageSources = [
          [style.backgroundImage, 'background_image'],
          [style.maskImage || style.webkitMaskImage, 'css_mask_image'],
          [style.borderImageSource, 'css_border_image'],
          [style.listStyleImage, 'css_list_image']
        ];
        for (const [imageValue, assetKind] of cssImageSources) {
          let match;
          while ((match = urlPattern.exec(imageValue || '')) !== null) {
            addAsset(match[1], assetKind, 0, 0, '', 'unknown', el);
          }
          urlPattern.lastIndex = 0;
        }
        for (const pseudo of ['::before', '::after']) {
          const pseudoStyle = getComputedStyle(el, pseudo);
          const pseudoImages = [
            [pseudoStyle.backgroundImage, 'css_pseudo_background'],
            [pseudoStyle.maskImage || pseudoStyle.webkitMaskImage, 'css_pseudo_mask']
          ];
          for (const [imageValue, assetKind] of pseudoImages) {
            let match;
            while ((match = urlPattern.exec(imageValue || '')) !== null) {
              addAsset(match[1], assetKind, 0, 0, '', 'unknown', el);
            }
            urlPattern.lastIndex = 0;
          }
        }
      });

      const root = document.documentElement;
      const scriptSources = [...document.scripts].map(script => script.src || '').filter(Boolean);
      const frameworkEvidence = [];
      if (scriptSources.some(src => /react|next\\.js/i.test(src)) || document.querySelector('[data-reactroot],#__next')) frameworkEvidence.push('react');
      if (scriptSources.some(src => /vue/i.test(src)) || document.querySelector('[data-v-app],#app[data-v-app]')) frameworkEvidence.push('vue');
      if (scriptSources.some(src => /angular/i.test(src)) || document.querySelector('[ng-version],[ng-app]')) frameworkEvidence.push('angular');
      if (scriptSources.some(src => /svelte/i.test(src)) || document.querySelector('[class*="svelte-"]')) frameworkEvidence.push('svelte');
      if (scriptSources.some(src => /ember/i.test(src)) || document.querySelector('.ember-view')) frameworkEvidence.push('ember');
      const appMount = document.querySelector('#app,#root,#__next,[data-reactroot],[data-v-app],[ng-version],main,[role="main"]');
      const hashRouteCount = [...document.querySelectorAll('a[href]')].filter(a => /^#\\//.test(a.getAttribute('href') || '')).length;
      const historyRouteCount = [...document.querySelectorAll('[data-route],[data-href],[data-to],router-link[to],[routerlink]')].filter(visible).length;
      const routingMode = hashRouteCount ? 'hash_router' : (historyRouteCount ? 'history_or_attribute_router' : 'standard_or_unknown');
      const spaRuntime = {
        framework: frameworkEvidence.length ? frameworkEvidence.join('+') : 'unknown',
        framework_evidence: frameworkEvidence,
        routing_mode: routingMode,
        app_mount_detected: !!appMount,
        app_mount_tag: appMount ? appMount.tagName.toLowerCase() : '',
        client_route_link_count: hashRouteCount + historyRouteCount,
        script_count: scriptSources.length,
        script_framework_hints: scriptSources.filter(src => /react|vue|angular|svelte|ember|next\\.js/i.test(src)).length
      };
      const body = getComputedStyle(document.body);
      const main = document.querySelector('main') || document.body;
      const mainStyle = getComputedStyle(main);
      const cssTokens = {};
      for (const name of ['--primary','--primary-color','--brand-primary','--surface',
        '--background','--border','--radius','--spacing']) {
        const value = getComputedStyle(root).getPropertyValue(name).trim();
        if (value) cssTokens[name] = value.slice(0,80);
      }
      return {
        title:document.title,
        _discovery_dom_metrics:{
          visible_link_candidate_count:visibleLinkElements.length,
          link_records_truncated:visibleLinkElements.length > 400,
          router_attribute_candidate_count:routerAttributeCandidateCount,
          pagination_candidate_count:paginationCandidateCount,
          navigation_landmark_count:navigation.length,
          visible_dialog_count:visibleDialogCount,
          visible_tab_count:visibleTabCount,
          expanded_control_count:expandedControlCount
        },
        body_visible:bodyVisible,
        body_visibility_reason:bodyVisible ? '' : 'body_hidden_or_not_rendered',
        cloak_attributes:cloakAttributes,
        headings:[...document.querySelectorAll(
          'h1,h2,h3,h4,[role="heading"],[class*="title"],[class*="Title"],[class*="heading"],[class*="Heading"]'
        )].filter(visible).map(text).filter(Boolean).slice(0,140),
        text_blocks:textBlocks,dom_elements:domElements,
        sections,links,navigation,pagination,controls,dialogs:visibleDialogs,design_tokens:{
          body_font:body.fontFamily,body_size:body.fontSize,body_color:body.color,
          body_background:body.backgroundColor,main_background:mainStyle.backgroundColor,
          main_width:main.getBoundingClientRect().width,css_variables:cssTokens,
          root_background:getComputedStyle(root).backgroundColor
        },
        asset_metadata:[...assetMap.values()].slice(0,500),
        spa_runtime:spaRuntime,
        viewport:{width:innerWidth,height:innerHeight},
        document_height:root.scrollHeight
      };
    }""")
    normalized_links = []
    external_links = []
    invalid_link_count = 0
    same_origin_candidate_count = 0
    out_of_scope_link_count = 0
    for item in observed["links"]:
        try:
            href = normalize_discovery_url(item.get("href", ""))
        except ValueError:
            invalid_link_count += 1
            continue
        if origin(href) in allow:
            same_origin_candidate_count += 1
            if allowed_url(href, allow, prefixes):
                normalized_links.append({**item, "href": href})
            else:
                out_of_scope_link_count += 1
        else:
            parsed_href = urlparse(href)
            if parsed_href.scheme in {"http", "https"} and parsed_href.hostname:
                external_links.append({
                    "url": redact_route_url(href),
                    "origin": origin(href),
                    "label": redact_text(item.get("label", ""))[:120],
                })
    raw_links = normalized_links
    # SPA router controls are navigation evidence too: queue only explicit route
    # attributes discovered inside semantic navigation landmarks, never click them.
    route_links = []
    for landmark in observed.get("navigation") or []:
        for item in landmark.get("links") or []:
            raw_route = item.get("href") or ""
            try:
                route_url = normalize_discovery_url(raw_route)
            except ValueError:
                continue
            if origin(route_url) != origin(url) or not allowed_url(route_url, allow, prefixes):
                continue
            route_links.append({
                "href": route_url,
                "label": redact_text(item.get("label") or "")[:120],
                "role": "navigation_route",
                "href_source": item.get("href_source") or "unknown",
                "pagination": False,
                "discovery_source": "semantic_navigation_route",
            })
    merged_links = {item["href"]: item for item in raw_links}
    for item in route_links:
        merged_links.setdefault(item["href"], item)
    raw_links = list(merged_links.values())[:500]
    dom_metrics = observed.pop("_discovery_dom_metrics", {})
    observed["link_discovery_audit"] = {
        "visible_link_candidate_count": int(dom_metrics.get("visible_link_candidate_count") or 0),
        "link_records_truncated": bool(dom_metrics.get("link_records_truncated")),
        "router_attribute_candidate_count": int(dom_metrics.get("router_attribute_candidate_count") or 0),
        "pagination_candidate_count": int(dom_metrics.get("pagination_candidate_count") or 0),
        "navigation_landmark_count": int(dom_metrics.get("navigation_landmark_count") or 0),
        "visible_dialog_count": int(dom_metrics.get("visible_dialog_count") or 0),
        "visible_tab_count": int(dom_metrics.get("visible_tab_count") or 0),
        "expanded_control_count": int(dom_metrics.get("expanded_control_count") or 0),
        "same_origin_candidate_count": same_origin_candidate_count,
        "authorized_internal_link_count": len(raw_links),
        "out_of_scope_link_count": out_of_scope_link_count,
        "external_link_count": len(external_links),
        "invalid_link_count": invalid_link_count,
    }
    observed["_queue_links"] = [item["href"] for item in raw_links]
    observed["pagination_links"] = [
        {"href": item["href"], "label": item.get("label", "")}
        for item in raw_links if item.get("pagination")
    ]
    observed["links"] = [
        {**item, "href": redact_route_url(item["href"])} for item in raw_links
    ]
    observed["external_links"] = list({
        item["url"]: item for item in external_links
    }.values())[:100]
    observed["asset_metadata"] = [
        {**item, "url": redact_route_url(item["url"])}
        for item in observed["asset_metadata"]
        if allowed_resource_url(item["url"], origin(url), resource_scopes)
    ]
    asset_type_counts = {}
    for asset in observed.get("asset_metadata", []):
        asset_type = asset.get("asset_type") or "other"
        asset_type_counts[asset_type] = asset_type_counts.get(asset_type, 0) + 1
    assets = observed.get("asset_metadata", [])
    load_counts = {"loaded": 0, "failed": 0, "pending": 0, "unknown": 0}
    duplicate_references = 0
    missing_dimensions = 0
    for asset in assets:
        status = str(asset.get("load_status") or "unknown")
        load_counts[status if status in load_counts else "unknown"] += 1
        duplicate_references += max(0, int(asset.get("reference_count") or 1) - 1)
        if asset.get("asset_type") == "image" and not (asset.get("width") and asset.get("height")):
            missing_dimensions += 1
    observed["asset_summary"] = {
        "total": len(assets),
        "type_counts": asset_type_counts,
        "unique_urls": len({item.get("url") for item in assets if item.get("url")}),
        "load_status_counts": load_counts,
        "duplicate_references": duplicate_references,
        "images_missing_dimensions": missing_dimensions,
        "failed_assets": [
            {"url": item.get("url", ""), "kind": item.get("kind", ""), "asset_type": item.get("asset_type", "")}
            for item in assets if item.get("load_status") == "failed"
        ][:100],
    }
    for key in (
        "sections", "headings", "links", "navigation", "pagination", "controls", "dialogs", "asset_metadata",
        "design_tokens", "text_blocks", "dom_elements"
    ):
        observed[key] = redact_metadata(observed[key])
    observed.update({
        "source_url": redact_route_url(url),
        "captured_at": datetime.now(timezone.utc).isoformat(),
        "access_status": "captured",
        "capture_scope": "visible_text_custom_dom_and_allowlisted_resource_metadata",
        "page_categories": _classify_page(observed, url),
        "classification_method": "keyword_rules_v1",
    })
    observed["asset_component_summary"] = _asset_component_summary([observed])
    observed["layout_tree"] = _derive_layout_tree(observed)
    observed["structural_understanding"] = _derive_structural_understanding(observed, url)
    return observed

def _build_asset_inventory(records):
    """Aggregate unique, URL-addressable assets across captured pages."""
    inventory = {}
    seen_urls = set()
    seen_type_urls = set()
    total_references = 0
    for record in records:
        if not isinstance(record, dict) or record.get("access_status") not in ("captured", "capture_incomplete"):
            continue
        for asset in record.get("asset_metadata") or []:
            if not isinstance(asset, dict):
                continue
            url = str(asset.get("url") or "").strip()
            if not url:
                continue
            asset_type = str(asset.get("asset_type") or "other")[:40]
            total_references += 1
            seen_urls.add(url)
            typed_key = (asset_type, url)
            if typed_key in seen_type_urls:
                continue
            seen_type_urls.add(typed_key)
            entry = inventory.setdefault(asset_type, {"count": 0, "examples": []})
            entry["count"] += 1
            if len(entry["examples"]) < 12:
                entry["examples"].append({
                    "url": url,
                    "extension": asset.get("extension", ""),
                    "width": asset.get("width", 0),
                    "height": asset.get("height", 0),
                    "alt": asset.get("alt", ""),
                })
    return inventory, {
        "unique_asset_count": len(seen_urls),
        "type_count": len(inventory),
        "total_references": total_references,
        "duplicate_reference_count": max(0, total_references - len(seen_urls)),
    }


def _summarize_link_discovery(records):
    """Aggregate bounded evidence about links, router attributes and discoverable UI states."""
    count_fields = (
        "visible_link_candidate_count", "router_attribute_candidate_count",
        "pagination_candidate_count", "navigation_landmark_count",
        "visible_dialog_count", "visible_tab_count", "expanded_control_count",
        "same_origin_candidate_count", "authorized_internal_link_count",
        "out_of_scope_link_count", "external_link_count", "invalid_link_count",
    )
    totals = {field: 0 for field in count_fields}
    pages_with = {
        "link_records_truncated": 0,
        "pages_with_visible_dialogs": 0,
        "pages_with_tabs": 0,
        "pages_with_router_attributes": 0,
        "pages_with_pagination": 0,
    }
    evidence_pages = 0
    def safe_count(value):
        try:
            return max(0, min(1_000_000, int(value or 0)))
        except (TypeError, ValueError, OverflowError):
            return 0
    for record in records:
        if not isinstance(record, dict):
            continue
        audit = record.get("link_discovery_audit")
        if not isinstance(audit, dict):
            continue
        evidence_pages += 1
        for field in count_fields:
            totals[field] += safe_count(audit.get(field))
        if audit.get("link_records_truncated"):
            pages_with["link_records_truncated"] += 1
        if safe_count(audit.get("visible_dialog_count")) > 0:
            pages_with["pages_with_visible_dialogs"] += 1
        if safe_count(audit.get("visible_tab_count")) > 0:
            pages_with["pages_with_tabs"] += 1
        if safe_count(audit.get("router_attribute_candidate_count")) > 0:
            pages_with["pages_with_router_attributes"] += 1
        if safe_count(audit.get("pagination_candidate_count")) > 0:
            pages_with["pages_with_pagination"] += 1
    return {
        "evidence_page_count": evidence_pages,
        **totals,
        **pages_with,
        "scope_notice": "Counts describe visible DOM evidence on captured pages, not proof that every route or hidden state was discovered.",
    }


async def collect(args):
    try:
        from playwright.async_api import async_playwright
    except ImportError as exc:
        raise RuntimeError(
            "Install optional dependencies: pip install -r requirements-reference-capture.txt"
        ) from exc

    start = normalize_discovery_url(args.start_url)
    allow = {origin(normalize_url(value)) for value in args.allow_origin}
    allow.add(origin(start))
    prefixes = tuple(args.path_prefix)
    resource_scopes = {
        str(key): tuple(value)
        for key, value in (getattr(args, "resource_scopes", {}) or {}).items()
    }
    out = Path(args.output).resolve()
    out.mkdir(parents=True, exist_ok=True)
    robots_cache = {}
    sitemap_candidates = []
    sitemap_seen = set()

    async def robots_permits(url, context):
        base = origin(url)
        if base not in robots_cache:
            parser = RobotFileParser()
            try:
                robots_page = await context.new_page()
                response = await robots_page.goto(
                    base + "/robots.txt", wait_until="domcontentloaded",
                    timeout=args.timeout_ms
                )
                if response is None or response.status >= 500 or response.status in (401, 403):
                    robots_cache[base] = None
                elif response.status == 404:
                    parser.parse([])
                    robots_cache[base] = parser
                elif response.status >= 400:
                    robots_cache[base] = None
                else:
                    robots_text = await response.text()
                    parser.parse(robots_text.splitlines())
                    for line in robots_text.splitlines():
                        match = re.match(r"\s*sitemap\s*:\s*(\S+)", line, re.I)
                        if match:
                            sitemap_candidates.append(match.group(1).strip())
                    robots_cache[base] = parser
                await robots_page.close()
            except Exception:
                robots_cache[base] = None
        parser = robots_cache[base]
        return bool(parser and parser.can_fetch(args.user_agent, url))

    queue = [(start, 0, "")]
    visited = set()
    queued = {start}
    records = []
    frontier_audit = {
        "candidate_count": 0, "queued_count": 0,
        "rejected": {}, "by_source": {},
    }
    checkpoint_path = getattr(args, "resume_state_path", None)
    checkpoint_scope = _capture_checkpoint_scope(args, start, allow, prefixes, resource_scopes)
    resumed = False
    if checkpoint_path:
        checkpoint = _load_capture_checkpoint(
            checkpoint_path, checkpoint_scope, allow, prefixes,
            int(args.max_pages), int(args.max_depth),
        )
        if checkpoint is not None:
            queue = checkpoint["queue"]
            visited = checkpoint["visited"]
            queued = checkpoint["queued"]
            records = checkpoint["records"]
            frontier_audit = checkpoint.get("frontier_audit") or frontier_audit
            resumed = True
            _restore_checkpoint_screenshots(records, out)
    resumed_pages = len(records) if resumed else 0

    def save_checkpoint():
        if checkpoint_path:
            _save_capture_checkpoint(
                checkpoint_path, checkpoint_scope, queue, visited, queued, records,
                frontier_audit=frontier_audit,
            )

    def enqueue_discovered(candidate_url: str, depth: int, parent_url: str = "", source: str = "navigation") -> bool:
        """Add one canonical, authorized URL once; audit bounded frontier decisions."""
        if depth > args.max_depth:
            _record_frontier_decision(frontier_audit, "depth_limit", source)
            return False
        if len(visited) + len(queue) >= args.max_pages:
            _record_frontier_decision(frontier_audit, "page_limit", source)
            return False
        try:
            canonical = normalize_discovery_url(candidate_url)
        except ValueError:
            _record_frontier_decision(frontier_audit, "invalid_url", source)
            return False
        if canonical in visited or canonical in queued:
            _record_frontier_decision(frontier_audit, "duplicate", source)
            return False
        if not allowed_url(canonical, allow, prefixes):
            _record_frontier_decision(frontier_audit, "out_of_scope", source)
            return False
        queued.add(canonical)
        queue.append((canonical, depth, parent_url))
        _record_frontier_decision(frontier_audit, "queued", source)
        return True

    class CaptureCancelled(RuntimeError):
        pass

    def report_progress(url):
        save_checkpoint()
        callback = getattr(args, "progress_callback", None)
        if callable(callback):
            callback(len(records), redact_route_url(url))
        cancel_check = getattr(args, "cancel_check", None)
        if callable(cancel_check) and cancel_check():
            raise CaptureCancelled("capture_cancelled")

    async with async_playwright() as p:
        launch_args = []
        resolver_host = getattr(args, "resolved_host_host", None)
        resolver_ip = getattr(args, "resolved_host_ip", None)
        if resolver_host or resolver_ip:
            import ipaddress
            parsed_host = urlparse(start).hostname
            try:
                address = ipaddress.ip_address(resolver_ip or "")
            except ValueError as exc:
                raise ValueError("invalid_pinned_dns_address") from exc
            if (
                not resolver_host or resolver_host.lower() != (parsed_host or "").lower()
                or not address.is_global
            ):
                raise ValueError("invalid_pinned_dns_mapping")
            launch_args.append(
                f"--host-resolver-rules=MAP {resolver_host} {address.compressed},EXCLUDE localhost"
            )
        browser = await p.chromium.launch(headless=not args.headed, args=launch_args)
        context = await browser.new_context(
            viewport={"width": args.width, "height": args.height},
            user_agent=args.user_agent, accept_downloads=False,
            service_workers="block",
        )
        # Observe client-side route transitions without clicking controls or
        # collecting query strings that may contain identifiers or secrets.
        await context.add_init_script("""(() => {
          if (window.__zhixuWsiRouteObserverInstalled) return;
          Object.defineProperty(window, '__zhixuWsiRouteObserverInstalled', {value:true});
          const events = [];
          const safePath = value => {
            try {
              const url = new URL(value, location.href);
              if (url.origin !== location.origin) return '';
              let path = url.pathname;
              if (/^#\\/!?/.test(url.hash || '')) path += url.hash.split('?')[0];
              return path.slice(0, 500);
            } catch (_) { return ''; }
          };
          const record = (kind, from, to) => {
            const destination = safePath(to);
            if (!destination || events.length >= 100) return;
            events.push({kind, from:safePath(from), to:destination});
          };
          for (const method of ['pushState', 'replaceState']) {
            const original = history[method];
            history[method] = function(state, title, url) {
              const from = location.href;
              const result = original.apply(this, arguments);
              record(method, from, url == null ? location.href : url);
              return result;
            };
          }
          addEventListener('popstate', () => record('popstate', '', location.href));
          addEventListener('hashchange', event => record('hashchange', event.oldURL, event.newURL));
          Object.defineProperty(window, '__zhixuWsiRouteEvents', {value:events});
        })();""")

        async def route_guard(route):
            request = route.request
            request_url = request.url
            if request_url.startswith(("data:", "blob:")):
                await route.continue_()
                return
            try:
                parsed_request = urlparse(normalize_url(request_url))
                is_robots = (
                    origin(request_url) in allow
                    and parsed_request.path == "/robots.txt"
                )
            except ValueError:
                is_robots = False

            if is_robots:
                await route.continue_()
                return

            if request.is_navigation_request():
                permitted = allowed_url(request_url, allow, prefixes)
            else:
                # Cross-origin scripts, styles, images, fonts, media and fetch/XHR
                # are allowed only inside separately registered resource scopes.
                permitted = (
                    allowed_url(request_url, allow, prefixes)
                    or allowed_resource_url(request_url, origin(start), resource_scopes)
                )

            if not permitted:
                if request.resource_type in {"script", "stylesheet", "image", "font", "media", "xhr", "fetch"}:
                    blocked = network_audit["blocked"]
                    if len(blocked) < 500:
                        try:
                            safe_url = redact_route_url(normalize_url(request_url))
                        except ValueError:
                            safe_url = origin(request_url)
                        blocked.append({
                            "url": safe_url,
                            "resource_type": request.resource_type,
                            "reason": "not_in_authorized_resource_scope",
                        })
                await route.abort()
                return
            await route.continue_()

        await context.route("**/*", route_guard)
        page = await context.new_page()
        network_audit = {"responses": [], "failures": [], "blocked": []}

        def audit_allowed_resource(request_url):
            try:
                return allowed_resource_url(request_url, origin(start), resource_scopes)
            except (TypeError, ValueError):
                return False

        def record_resource_response(response):
            request = response.request
            if request.resource_type not in {"image", "media", "font", "stylesheet", "script"}:
                return
            if not audit_allowed_resource(response.url):
                return
            if len(network_audit["responses"]) >= 1000:
                return
            try:
                safe_url = redact_route_url(normalize_url(response.url))
            except ValueError:
                return
            network_audit["responses"].append({
                "url": safe_url,
                "resource_type": request.resource_type,
                "status": int(response.status),
                "ok": bool(response.ok),
                "from_service_worker": bool(response.from_service_worker),
            })

        def record_resource_failure(request):
            if request.resource_type not in {"image", "media", "font", "stylesheet", "script"}:
                return
            if not audit_allowed_resource(request.url) or len(network_audit["failures"]) >= 500:
                return
            try:
                safe_url = redact_route_url(normalize_url(request.url))
            except ValueError:
                return
            network_audit["failures"].append({
                "url": safe_url,
                "resource_type": request.resource_type,
                "failure": str(request.failure or "request_failed")[:160],
            })

        page.on("response", record_resource_response)
        page.on("requestfailed", record_resource_failure)

        if args.wait_for_manual_login:
            if not args.headed:
                raise ValueError("--wait-for-manual-login requires --headed")
            await page.goto(start, wait_until="domcontentloaded", timeout=args.timeout_ms)
            print(
                "请在打开的浏览器中自行完成正常登录。不要提供或导出密码、Cookie、验证码或令牌。"
                "遇到访问拒绝或 CAPTCHA 时请停止，不要尝试绕过。完成后回到终端按 Enter。",
                file=sys.stderr,
            )
            input()

        # Load robots.txt first; the cached policy is reused for each resumed URL.
        await robots_permits(start, context)
        # Sitemap discovery runs once. A valid checkpoint already contains the
        # remaining frontier, so re-fetching sitemaps would waste time on resume.
        if not resumed:
            sitemap_candidates.append(origin(start) + "/sitemap.xml")
            sitemap_queue = list(sitemap_candidates)
            sitemap_page = await context.new_page()
            while sitemap_queue and len(visited) + len(queue) < args.max_pages:
                sitemap_url = sitemap_queue.pop(0)
                try:
                    sitemap_url = normalize_url(sitemap_url)
                except ValueError:
                    continue
                if sitemap_url in sitemap_seen or not allowed_url(sitemap_url, allow, prefixes):
                    continue
                sitemap_seen.add(sitemap_url)
                try:
                    sitemap_response = await sitemap_page.goto(
                        sitemap_url, wait_until="domcontentloaded", timeout=args.timeout_ms
                    )
                    if sitemap_response is None or sitemap_response.status >= 400:
                        continue
                    xml_text = await sitemap_response.text()
                    if len(xml_text.encode("utf-8")) > 2_000_000:
                        continue
                    root = ET.fromstring(xml_text)
                    for element in root.iter():
                        if element.tag.rsplit("}", 1)[-1].lower() not in ("loc",):
                            continue
                        loc = (element.text or "").strip()
                        if not loc:
                            continue
                        try:
                            loc = normalize_url(loc)
                        except ValueError:
                            continue
                        if not allowed_url(loc, allow, prefixes):
                            continue
                        if urlparse(loc).path.lower().endswith(".xml"):
                            if len(sitemap_seen) + len(sitemap_queue) < 20:
                                sitemap_queue.append(loc)
                        else:
                            enqueue_discovered(loc, 1, start, "sitemap")
                except Exception:
                    continue
            await sitemap_page.close()
            save_checkpoint()

        while queue and len(visited) < args.max_pages:
            url, depth, parent_url = queue.pop(0)
            url = normalize_discovery_url(url)
            if url in visited or not allowed_url(url, allow, prefixes):
                continue
            visited.add(url)
            if not await robots_permits(url, context):
                records.append({"source_url": redact_route_url(url), "access_status": "robots_disallowed"})
                report_progress(url)
                continue
            try:
                network_audit["responses"].clear()
                network_audit["failures"].clear()
                network_audit["blocked"].clear()
                response = await page.goto(
                    url, wait_until="domcontentloaded", timeout=args.timeout_ms
                )
                if response is None or response.status >= 400:
                    records.append({
                        "source_url": redact_route_url(url), "access_status": "http_error",
                        "http_status": response.status if response else None,
                    })
                    report_progress(url)
                    continue
                readiness = await _wait_for_page_ready(page, args.settle_ms, args.timeout_ms)
                scroll_capture = await _scroll_page(page, args.max_scroll_steps, args.scroll_step_delay_ms)
                observed = await _page_inventory(page, url, allow, prefixes, resource_scopes)
                observed["spa_route_transitions"] = await page.evaluate(
                    "() => ({observed:!!window.__zhixuWsiRouteObserverInstalled, "
                    "events:(window.__zhixuWsiRouteEvents || []).slice(0,100)})"
                )
                base_width, base_height = int(args.width), int(args.height)
                viewport_specs = []
                for width, height in ((base_width, base_height), (768, 1024), (390, 844)):
                    if width not in {item[0] for item in viewport_specs}:
                        viewport_specs.append((width, height))
                responsive_snapshots = []
                original_scroll_y = await page.evaluate("() => window.scrollY")
                try:
                    for viewport_width, viewport_height in viewport_specs:
                        await page.evaluate("() => window.scrollTo(0, 0)")
                        responsive_snapshots.append(
                            await _responsive_layout_snapshot(page, viewport_width, viewport_height)
                        )
                finally:
                    await page.set_viewport_size({"width": base_width, "height": base_height})
                    await page.wait_for_timeout(80)
                    await page.evaluate("(scrollY) => window.scrollTo(0, scrollY)", original_scroll_y)
                observed["responsive_layout"] = {
                    "snapshots": responsive_snapshots,
                    "summary": _summarize_responsive_snapshots(responsive_snapshots),
                }
                observed["readiness"] = readiness
                observed["authentication"] = _detect_authentication_wall(
                    url, observed.get("title") or "",
                    observed.get("headings") or [],
                    observed.get("text_blocks") or [],
                    observed.get("controls") or [],
                )
                observed["network_resource_audit"] = {
                    "response_count": len(network_audit["responses"]),
                    "failure_count": len(network_audit["failures"]),
                    "blocked_request_count": len(network_audit["blocked"]),
                    "http_error_count": sum(1 for item in network_audit["responses"] if item["status"] >= 400),
                    "responses": list(network_audit["responses"]),
                    "failures": list(network_audit["failures"]),
                    "blocked_requests": list(network_audit["blocked"]),
                }
                observed["scroll_capture"] = scroll_capture
                observed["site_level"] = depth + 1
                observed["parent_url"] = redact_route_url(parent_url) if parent_url else ""
                observed["hierarchy_path"] = [redact_route_url(parent_url), redact_route_url(url)] if parent_url else [redact_route_url(url)]
                observed["discovery_source"] = "start_url" if not parent_url else "internal_link_or_safe_interaction"
                structure_counts = {
                    "headings": len(observed.get("headings") or []),
                    "sections": len(observed.get("sections") or []),
                    "controls": len(observed.get("controls") or []),
                    "assets": len(observed.get("asset_metadata") or []),
                    "links": len(observed.get("links") or []),
                    "text_blocks": len(observed.get("text_blocks") or []),
                    "dom_elements": len(observed.get("dom_elements") or []),
                }
                body_text_length = int(readiness.get("body_text_length") or 0)
                body_visible = bool(observed.get("body_visible"))
                response_content_type = _response_content_type(response)
                text_evidence = " ".join(str(item) for item in (observed.get("text_blocks") or []))
                source_payload = _looks_like_source_payload(text_evidence)
                html_document = _is_html_document_content_type(response_content_type)
                observed["response_content_type"] = response_content_type[:160]
                observed["content_validation"] = {
                    "html_document": html_document,
                    "source_payload_suspected": source_payload,
                }
                substantive = body_visible and (
                    html_document and not source_payload and (
                        structure_counts["headings"] >= 1
                        or structure_counts["sections"] >= 2
                        or structure_counts["controls"] >= 2
                        or structure_counts["assets"] >= 2
                        or structure_counts["links"] >= 1
                        or (structure_counts["text_blocks"] >= 1 and body_text_length >= 80)
                    )
                )
                if observed["authentication"]["login_wall_detected"]:
                    substantive = False
                    quality_reason = "检测到登录验证页面；当前页面不能作为已登录业务页面的有效采集结果。请在授权浏览器中完成登录后重新采集。"
                elif substantive:
                    quality_reason = ""
                elif not body_visible:
                    quality_reason = "页面主体仍被隐藏或未完成渲染；请检查 cloak 属性、跨域脚本/样式依赖及其明确授权范围。"
                elif not html_document:
                    quality_reason = "响应不是 HTML 页面（Content-Type: %s）；可能采集到了脚本、JSON 或其他接口响应。" % (response_content_type or "missing")
                elif source_payload:
                    quality_reason = "页面正文疑似为 JavaScript/源代码文本，而非已渲染的网页内容；不能计为成功采集。"
                else:
                    quality_reason = "页面加载后仍未提取到可用文本块、结构、控件或资源；请检查渲染方式和资源访问权限。"
                observed["quality"] = {
                    "level": "usable" if substantive else "incomplete",
                    "counts": structure_counts,
                    "body_text_length": body_text_length,
                    "reason": quality_reason,
                }
                if observed["authentication"]["login_wall_detected"]:
                    observed["access_status"] = "authentication_required"
                elif not substantive:
                    observed["access_status"] = "capture_incomplete"
                filename = safe_filename(url)
                if args.demo_data_confirmed:
                    screenshot = f"{filename}.png"
                    await page.screenshot(
                        path=str(out / screenshot), full_page=True,
                        animations="disabled", timeout=args.timeout_ms,
                    )
                    observed["screenshot_reference"] = screenshot
                else:
                    observed["screenshot_reference"] = None
                    observed["screenshot_skipped_reason"] = (
                        "Set --demo-data-confirmed only when the authorized page contains "
                        "synthetic/demo data and no real student, parent or teacher records."
                    )

                interaction_candidates = await page.locator(INTERACTIVE_SELECTOR).evaluate_all(
                    """els => els.filter(el => el.getClientRects().length).slice(0,100).map((el, visibleIndex) => {
                      const probeId = 'zhixu-probe-' + visibleIndex;
                      el.setAttribute('data-zhixu-probe-id', probeId);
                      return {
                      probe_id:probeId, dom_index:els.indexOf(el),
                      tag:el.tagName.toLowerCase(),role:el.getAttribute('role'),
                      label:(el.getAttribute('aria-label') || el.innerText ||
                        el.getAttribute('title') || '').trim().slice(0,120),
                      type:el.getAttribute('type'),disabled:!!el.disabled,
                      inside_form:!!el.closest('form'),
                      has_popup:!!el.getAttribute('aria-haspopup'),
                      popup_type:el.getAttribute('aria-haspopup') || '',
                      pagination_context:!!el.closest(
                        "nav[aria-label*='pagination' i], [class*='pagination' i], [class*='pager' i]"
                      ) || !!el.closest("a[rel='next'], a[rel='prev']"),
                      controls:el.getAttribute('aria-controls'),
                      expanded:el.hasAttribute('aria-expanded') ? el.getAttribute('aria-expanded') : null,
                      toggle:el.getAttribute('data-bs-toggle') || el.getAttribute('data-toggle') || ''
                    };
                    })"""
                )
                inventory = []
                for candidate in interaction_candidates:
                    safe, reason = classify_interaction(candidate)
                    candidate["safe_to_probe"] = safe
                    candidate["decision"] = reason
                    inventory.append(candidate)
                observed["interaction_inventory"] = redact_metadata(inventory)
                observed["captured_states"] = []
                probe_counts = {"attempted": 0, "captured": 0, "failed": 0, "skipped": 0}
                safe_items = [item for item in inventory if item.get("safe_to_probe")]
                if args.probe_interactions:
                    for candidate in safe_items[:args.max_interactions]:
                        try:
                            # A prior probe may navigate/reload the document. Re-attach the
                            # candidate marker by its bounded DOM index before every click.
                            attached = await page.locator(INTERACTIVE_SELECTOR).evaluate_all(
                                """(els, args) => {
                                  const el = els[args.domIndex];
                                  if (!el || !el.getClientRects().length) return false;
                                  el.setAttribute('data-zhixu-probe-id', args.probeId);
                                  return true;
                                }""",
                                {"domIndex": int(candidate.get("dom_index") or 0),
                                 "probeId": candidate["probe_id"]},
                            )
                            if not attached:
                                candidate["probe_result"] = "candidate_not_found_after_reload"
                                probe_counts["skipped"] += 1
                                continue
                            locator = page.locator(
                                '[data-zhixu-probe-id="%s"]' % candidate["probe_id"]
                            )
                            if not await locator.is_visible() or not await locator.is_enabled():
                                candidate["probe_result"] = "not_visible_or_disabled"
                                probe_counts["skipped"] += 1
                                continue
                            probe_counts["attempted"] += 1
                            try:
                                await locator.click(timeout=1500)
                                candidate["probe_method"] = "playwright_click"
                            except Exception:
                                # Only the already-classified safe disclosure control is activated.
                                await locator.evaluate("(element) => element.click()")
                                candidate["probe_method"] = "dom_click_fallback"
                            await page.wait_for_timeout(min(args.interaction_settle_ms, 1500))
                            current_url = normalize_discovery_url(page.url)
                            if not allowed_url(current_url, allow, prefixes):
                                candidate["probe_result"] = "blocked_external_navigation"
                                probe_counts["skipped"] += 1
                                await page.goto(url, wait_until="domcontentloaded", timeout=args.timeout_ms)
                                await page.wait_for_timeout(min(args.settle_ms, 1000))
                                continue
                            if current_url != url:
                                if candidate.get("decision") == "read_only_pagination_navigation":
                                    candidate["discovered_page"] = redact_route_url(current_url)
                                    discovery_source = "pagination"
                                else:
                                    discovery_source = "interaction"
                                if depth < args.max_depth and current_url not in visited:
                                    enqueue_discovered(current_url, depth + 1, url, discovery_source)
                            state_key = hashlib.sha256(
                                f"{url}|{candidate['dom_index']}|{candidate.get('label','')}".encode("utf-8")
                            ).hexdigest()[:10]
                            state = await _state_snapshot(
                                page, candidate.get("label") or f"control-{candidate['dom_index']}", state_key
                            )
                            state["trigger"] = {
                                "tag": candidate.get("tag"), "role": candidate.get("role"),
                                "label": redact_text(candidate.get("label") or ""),
                                "decision": candidate.get("decision"),
                                "toggle": candidate.get("toggle") or "",
                            }
                            if args.demo_data_confirmed:
                                state_image = f"{filename}-state-{state_key}.png"
                                await page.screenshot(
                                    path=str(out / state_image), full_page=True,
                                    animations="disabled", timeout=args.timeout_ms,
                                )
                                state["screenshot_reference"] = state_image
                            else:
                                state["screenshot_reference"] = None
                            state_links = []
                            for link in state.get("links", []):
                                try:
                                    href = normalize_discovery_url(link.get("href", ""))
                                except ValueError:
                                    continue
                                if allowed_url(href, allow, prefixes):
                                    state_links.append({"href": redact_route_url(href), "label": redact_text(link.get("label", ""))})
                                    if depth < args.max_depth and href not in visited:
                                        enqueue_discovered(href, depth + 1, url, "interaction")
                            state["links"] = state_links
                            state["url"] = redact_route_url(current_url)
                            observed["captured_states"].append(redact_metadata(state))
                            candidate["probe_result"] = "captured"
                            probe_counts["captured"] += 1
                            await page.goto(url, wait_until="domcontentloaded", timeout=args.timeout_ms)
                            await page.wait_for_timeout(min(args.settle_ms, 1000))
                        except Exception as exc:
                            candidate["probe_result"] = f"failed:{type(exc).__name__}"
                            candidate["probe_error"] = redact_text(str(exc))[:180]
                            probe_counts["failed"] += 1
                            try:
                                await page.goto(url, wait_until="domcontentloaded", timeout=args.timeout_ms)
                                await page.wait_for_timeout(min(args.settle_ms, 1000))
                            except Exception:
                                pass
                else:
                    probe_counts["skipped"] = len(safe_items)
                    for candidate in safe_items:
                        candidate["probe_result"] = "disabled_by_job_policy"

                pagination_candidates = [
                    item for item in inventory
                    if item.get("decision") == "read_only_pagination_navigation"
                ]
                observed["pagination_probe_summary"] = {
                    "candidate_count": len(pagination_candidates),
                    "attempted": sum(
                        item.get("probe_result") in ("captured", "blocked_external_navigation")
                        or str(item.get("probe_result") or "").startswith("failed:")
                        for item in pagination_candidates
                    ),
                    "captured": sum(item.get("probe_result") == "captured" for item in pagination_candidates),
                    "skipped": sum(
                        item.get("probe_result") in (
                            "disabled_by_job_policy", "not_visible_or_disabled",
                            "candidate_not_found_after_reload", "blocked_external_navigation",
                        )
                        for item in pagination_candidates
                    ),
                    "discovered_pages": [
                        item["discovered_page"] for item in pagination_candidates
                        if item.get("discovered_page")
                    ],
                }
                observed["interaction_probe_summary"] = {
                    "enabled": bool(args.probe_interactions),
                    "candidate_count": len(inventory),
                    "safe_candidate_count": len(safe_items),
                    "limit": int(args.max_interactions),
                    "attempted": probe_counts["attempted"],
                    "captured": probe_counts["captured"],
                    "failed": probe_counts["failed"],
                    "skipped": probe_counts["skipped"],
                    "limit_reached": bool(args.probe_interactions and len(safe_items) > args.max_interactions),
                    "captured_state_count": len(observed["captured_states"]),
                }
                observed["interaction_inventory"] = redact_metadata(inventory)
                discovered_links = observed.pop("_queue_links", [])
                # Observed SPA route transitions are passive evidence; enqueue them
                # only through the same bounded authorization frontier as links.
                route_events = (
                    observed.get("spa_route_transitions", {}).get("events") or []
                )
                for route_event in route_events[:100]:
                    try:
                        route_url = spa_route_event_url(url, route_event)
                    except (TypeError, ValueError):
                        continue
                    discovered_links.append({
                        "url": route_url,
                        "source": "spa_runtime",
                    })
                observed["spa_route_transitions"]["queued_route_count"] = 0
                observed['selected_capture_modules'] = ['auto_detected_from_site_content']
                observed['content_modules'] = _derive_content_modules(observed)
                observed.update(_derive_structural_understanding(observed, url))
                observed['layout_signature'] = _layout_signature(observed)
                # Keep the per-page JSON artifact identical to the enriched manifest record.
                # Internal crawl frontier URLs are deliberately excluded from persisted output.
                (out / f"{filename}.json").write_text(
                    json.dumps(observed, ensure_ascii=False, indent=2), encoding="utf-8"
                )
                records.append(observed)
                if depth < args.max_depth:
                    for discovered in discovered_links:
                        if isinstance(discovered, dict):
                            target = discovered.get("url") or ""
                            source = discovered.get("source") or "navigation"
                        else:
                            target, source = discovered, "navigation"
                        if target not in visited and enqueue_discovered(
                            target, depth + 1, url, source
                        ) and source == "spa_runtime":
                            observed["spa_route_transitions"]["queued_route_count"] += 1
                # Rewrite the page artifact after frontier decisions so it matches
                # the enriched manifest record, including the queued route count.
                (out / f"{filename}.json").write_text(
                    json.dumps(observed, ensure_ascii=False, indent=2), encoding="utf-8"
                )
                # Persist the page record and all links it discovered as one checkpoint.
                report_progress(url)
            except CaptureCancelled:
                raise
            except Exception as exc:
                records.append({
                    "source_url": redact_route_url(url), "access_status": "capture_failed",
                    "failure_type": type(exc).__name__,
                })
                report_progress(url)
        await context.close()
        await browser.close()

    template_groups = {}
    for item in records:
        if item.get("access_status") not in ("captured", "capture_incomplete"):
            continue
        signature = item.get("layout_signature") or _layout_signature(item)
        group = template_groups.setdefault(signature, {"page_count": 0, "examples": []})
        group["page_count"] += 1
        if len(group["examples"]) < 8:
            group["examples"].append({
                "title": item.get("title") or "",
                "url": item.get("source_url") or "",
            })
        item["template_group"] = signature

    asset_inventory, asset_summary = _build_asset_inventory(records)

    detected_modules = {}
    for item in records:
        if item.get('access_status') not in ('captured', 'capture_incomplete'):
            continue
        for label in item.get('content_modules') or []:
            entry = detected_modules.setdefault(label, {'page_count': 0, 'examples': []})
            entry['page_count'] += 1
            if len(entry['examples']) < 5 and item.get('source_url'):
                entry['examples'].append({'title': item.get('title') or '', 'url': item['source_url']})
    detected_categories = {}
    for item in records:
        for label in item.get('page_categories') or ['未分类']:
            detected_categories[label] = detected_categories.get(label, 0) + 1
    hierarchy = [{
        'url': item.get('source_url', ''), 'title': item.get('title', ''),
        'level': item.get('site_level', 1), 'parent_url': item.get('parent_url', ''),
        'categories': item.get('page_categories', []),
        'content_modules': item.get('content_modules', []),
        'discovery_source': item.get('discovery_source', 'unknown'),
    } for item in records if item.get('source_url')]
    hierarchy_tree = _build_site_hierarchy(records)

    manifest = {
        "schema_version": 2,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "start_url": redact_route_url(start), "allowed_origins": sorted(allow),
        "page_count": len(records),
        "resume_summary": {
            "enabled": bool(checkpoint_path),
            "resumed": resumed,
            "previously_completed_pages": resumed_pages,
            "remaining_queue_at_manifest": len(queue),
        },
        "asset_inventory": asset_inventory,
        "asset_summary": asset_summary,
        "asset_component_summary": _asset_component_summary(records),
        "template_groups": template_groups,
        "template_summary": {
            "template_count": len(template_groups),
            "reused_page_count": sum(max(0, group["page_count"] - 1) for group in template_groups.values()),
        },
        "site_hierarchy": hierarchy,
        "site_hierarchy_tree": hierarchy_tree,
        "hierarchy_integrity_summary": _hierarchy_integrity_summary(records),
        "interaction_coverage_summary": _interaction_coverage_summary(records),
        "authentication_coverage_summary": _authentication_coverage_summary(records),
        "spa_runtime_summary": _spa_runtime_summary(records),
        "detected_modules": detected_modules,
        "detected_categories": detected_categories,
        "hierarchy_summary": {"max_level": max([item.get("site_level", 1) for item in records] or [0]), "module_count": len(detected_modules)},
        "navigation_summary": {
            "landmark_count": sum(len(item.get("navigation") or []) for item in records),
            "link_count": sum(sum(len(nav.get("links") or []) for nav in item.get("navigation") or []) for item in records),
        },
        "pagination_summary": {
            "candidate_count": sum(len(item.get("pagination") or []) for item in records),
            "link_count": sum(len(item.get("pagination_links") or []) for item in records),
        },
        "link_discovery_summary": _summarize_link_discovery(records),
        "discovery_summary": {
            "sitemap_candidates_checked": len(sitemap_seen),
            "queued_pages_from_sitemaps_and_navigation": int(frontier_audit.get("queued_count") or 0),
            "start_url_count": 1,
            "frontier_audit": frontier_audit,
            "link_evidence": _summarize_link_discovery(records),
            "discovery_methods": ["robots_sitemap_directives", "same_origin_sitemap_xml", "visible_navigation_links", "visible_router_attributes", "safe_interaction_navigation"],
            "limits": {"max_pages": int(args.max_pages), "max_depth": int(args.max_depth)},
        },
        "capture_options": {
            "module_discovery": "automatic_from_page_titles_headings_sections_and_navigation",
            "hierarchy_discovery": "automatic_from_internal_link_parentage_and_crawl_depth",
            "probe_interactions": bool(args.probe_interactions),
            "max_interactions": args.max_interactions,
            "max_scroll_steps": args.max_scroll_steps,
            "screenshots_enabled": bool(args.demo_data_confirmed),
        },
        "records": records,
        "notes": [
            "This inventory is not a source-code or asset download.",
            "Only visible semantic structure and allow-listed resource metadata are recorded.",
            "Site-specific modules are derived from observed page titles, headings, sections and navigation labels; no fixed module catalog is imposed.",
            "Hierarchy levels reflect the observed authorized internal-link discovery path and configured crawl depth.",
            "Safe UI probing is limited to tabs, disclosure controls and declared modal/dropdown toggles.",
            "Potential business actions are never clicked; they are listed for manual review.",
            "Screenshots require explicit demo-data confirmation and must not contain real student data.",
            "Inaccessible, robots-disallowed and unvisited pages are not represented as captured.",
            "Review licenses before using third-party visual assets; prefer original Zhixu AI assets.",
        ],
    }
    development_backlog = generate_site_feature_backlog(manifest)
    manifest["development_backlog_summary"] = {
        "task_count": development_backlog["task_count"],
        "task_type_counts": development_backlog["task_type_counts"],
    }
    (out / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (out / "development_tasks.json").write_text(
        json.dumps(development_backlog, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    if args.compare_to:
        previous = json.loads(Path(args.compare_to).resolve().read_text(encoding="utf-8"))
        diff = compare_manifests(manifest, previous)
        (out / "version_diff.json").write_text(
            json.dumps(diff, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    if args.target_manifest:
        target = json.loads(Path(args.target_manifest).resolve().read_text(encoding="utf-8"))
        mapping = []
        if args.mapping_file:
            mapping = json.loads(Path(args.mapping_file).resolve().read_text(encoding="utf-8"))
            if not isinstance(mapping, list):
                raise ValueError("Mapping file must contain a JSON array")
        feature_report = compare_site_features(manifest, target)
        (out / "feature_gap_report.json").write_text(
            json.dumps(feature_report, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        tasks = generate_development_tasks(manifest, target, mapping)
        (out / "development_mapping_tasks.json").write_text(
            json.dumps(tasks, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    return manifest


def main():
    parser = argparse.ArgumentParser(
        description="Authorized page discovery and interaction inventory for Zhixu AI"
    )
    parser.add_argument("--start-url", required=True)
    parser.add_argument("--allow-origin", action="append", default=[])
    parser.add_argument("--path-prefix", action="append", default=[])
    parser.add_argument("--output", default="reference-capture")
    parser.add_argument("--max-pages", type=int, default=30)
    parser.add_argument("--max-depth", type=int, default=2)
    parser.add_argument("--width", type=int, default=1440)
    parser.add_argument("--height", type=int, default=1000)
    parser.add_argument("--timeout-ms", type=int, default=20000)
    parser.add_argument("--settle-ms", type=int, default=700)
    parser.add_argument("--user-agent", default="ZhixuWebsiteIntelligence/1.0 (authorized inventory)")
    parser.add_argument("--headed", action="store_true")
    parser.add_argument("--wait-for-manual-login", action="store_true")
    parser.add_argument("--probe-interactions", action="store_true")
    parser.add_argument("--max-interactions", type=int, default=8)
    parser.add_argument("--interaction-settle-ms", type=int, default=350)
    parser.add_argument("--max-scroll-steps", type=int, default=12)
    parser.add_argument("--scroll-step-delay-ms", type=int, default=120)
    parser.add_argument("--demo-data-confirmed", action="store_true")
    parser.add_argument("--compare-to")
    parser.add_argument("--target-manifest")
    parser.add_argument("--mapping-file")
    args = parser.parse_args()
    if not 1 <= args.max_pages <= 100 or not 0 <= args.max_depth <= 5:
        parser.error("--max-pages must be 1..100 and --max-depth must be 0..5")
    if not 640 <= args.width <= 2560 or not 480 <= args.height <= 1800:
        parser.error("viewport is outside safe bounds")
    if not 0 <= args.max_interactions <= 20:
        parser.error("--max-interactions must be 0..20")
    if not 1 <= args.max_scroll_steps <= 30 or not 50 <= args.scroll_step_delay_ms <= 1000:
        parser.error("--max-scroll-steps must be 1..30 and --scroll-step-delay-ms must be 50..1000")
    if args.wait_for_manual_login and not args.headed:
        parser.error("--wait-for-manual-login requires --headed")
    result = asyncio.run(collect(args))
    print(json.dumps({
        "page_count": result["page_count"],
        "output": str(Path(args.output).resolve()),
        "screenshots_enabled": bool(args.demo_data_confirmed),
    }))


if __name__ == "__main__":
    main()
