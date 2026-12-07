"""Isolated MySQL-backed browser worker for authorized Website Intelligence jobs.

The worker never accepts arbitrary URLs: it revalidates the stored target, explicit
path allowlist, public DNS result and job consent before launching Chromium.
"""
from __future__ import annotations

import argparse
import asyncio
from concurrent.futures import ThreadPoolExecutor
import hashlib
import ipaddress
import json
import logging
import os
import re
import signal
import socket
import threading
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlsplit

from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

from tools import reference_site_capture as capture
from zhixu_website_intelligence import (
    normalize_capture_url,
    normalize_origin,
    normalize_path_prefixes,
    validate_job_limits,
)


LOG = logging.getLogger("zhixu.wsi.worker")
SHUTDOWN_EVENT = threading.Event()
MAX_ATTEMPTS = 3
LEASE_SECONDS = 180
RETRY_DELAYS = (30, 120, 300)
METADATA_LIMIT = 58000
METADATA_FIELDS = (
    "title", "headings", "sections", "links", "external_links", "page_categories", "classification_method", "understanding_method", "page_archetypes", "classification_evidence", "understanding_confidence", "controls", "design_tokens",
    "text_blocks", "dom_elements", "asset_metadata", "viewport", "document_height",
    "site_level", "parent_url", "hierarchy_path", "discovery_source",
    "content_modules", "selected_capture_modules",
    "navigation", "pagination", "pagination_links", "dialogs", "link_discovery_audit",
    "spa_runtime", "layout_tree", "structural_understanding",
    "navigation_summary", "pagination_summary", "asset_summary", "asset_component_summary",
    "layout_signature", "template_group",
    "scroll_capture", "interaction_inventory", "interaction_probe_summary", "pagination_probe_summary", "captured_states", "capture_scope",
    "readiness", "quality", "content_validation", "response_content_type", "network_resource_audit", "screenshot_reference", "screenshot_skipped_reason",
)


def local_now() -> datetime:
    return datetime.now().astimezone().replace(tzinfo=None)


def create_database_engine():
    required = ("MYSQL_USER", "MYSQL_PASSWORD", "MYSQL_DATABASE")
    missing = [key for key in required if not os.environ.get(key)]
    if missing:
        raise RuntimeError("missing_mysql_environment:" + ",".join(missing))
    url = URL.create(
        "mysql+pymysql",
        username=os.environ["MYSQL_USER"],
        password=os.environ["MYSQL_PASSWORD"],
        host=os.environ.get("MYSQL_HOST", "zhixu-mysql"),
        port=int(os.environ.get("MYSQL_PORT", "3306")),
        database=os.environ["MYSQL_DATABASE"],
        query={"charset": "utf8mb4"},
    )
    return create_engine(
        url, pool_pre_ping=True, pool_recycle=1800,
        pool_size=2, max_overflow=2, pool_timeout=20,
    )


def load_authorized_resource_scopes(engine, primary_origin: str) -> dict[str, tuple[str, ...]]:
    """Load only currently active, explicitly registered origins for static assets."""
    scopes = {}
    now = local_now()
    with engine.connect() as conn:
        rows = conn.execute(text("""
            SELECT origin, path_prefixes_json
              FROM zhixu_website_capture_target
             WHERE is_active = 1
               AND (authorization_expires_at IS NULL OR authorization_expires_at >= :now)
        """), {"now": now}).mappings().all()
    for row in rows:
        registered_origin = normalize_origin(row["origin"])
        if registered_origin == primary_origin:
            continue
        try:
            raw_prefixes = json.loads(row["path_prefixes_json"] or "[]")
            scopes[registered_origin] = normalize_path_prefixes(raw_prefixes)
        except (TypeError, ValueError):
            LOG.warning("Ignoring invalid resource authorization scope for %s", registered_origin)
    return scopes


def resolve_public_ipv4(host: str) -> str:
    """Resolve once and reject mixed/private DNS answers before Chromium is started."""
    if not isinstance(host, str) or not host or len(host) > 253:
        raise ValueError("invalid_target_hostname")
    try:
        results = socket.getaddrinfo(
            host, 443, family=socket.AF_INET, type=socket.SOCK_STREAM
        )
    except OSError as exc:
        raise ValueError("target_dns_resolution_failed") from exc
    addresses = sorted({item[4][0] for item in results})
    if not addresses:
        raise ValueError("target_dns_no_ipv4_address")
    parsed = [ipaddress.ip_address(item) for item in addresses]
    if any(
        not address.is_global or address.is_private or address.is_loopback
        or address.is_link_local or address.is_multicast or address.is_reserved
        or address.is_unspecified
        for address in parsed
    ):
        raise ValueError("target_dns_resolved_to_non_public_address")
    return addresses[0]


def intersect_path_prefixes(job_prefixes, target_prefixes):
    """Return the narrower intersection of job-time and currently authorized paths."""
    result = []
    for job_prefix in job_prefixes:
        for target_prefix in target_prefixes:
            if job_prefix == "/":
                candidate = target_prefix
            elif target_prefix == "/":
                candidate = job_prefix
            elif job_prefix == target_prefix:
                candidate = job_prefix
            elif job_prefix.startswith(target_prefix.rstrip("/") + "/"):
                candidate = job_prefix
            elif target_prefix.startswith(job_prefix.rstrip("/") + "/"):
                candidate = target_prefix
            else:
                continue
            if candidate not in result:
                result.append(candidate)
    if not result:
        raise ValueError("job_path_scope_no_longer_authorized")
    return tuple(result)


def _json_object(raw, field_name):
    try:
        value = json.loads(raw or "")
    except (TypeError, ValueError) as exc:
        raise ValueError("invalid_" + field_name) from exc
    if not isinstance(value, (dict, list)):
        raise ValueError("invalid_" + field_name)
    return value


def schedule_due_monitor_jobs(engine, *, limit=4, now=None):
    """Queue periodic recaptures only for active, unexpired, explicitly authorized targets."""
    now = now or local_now()
    limit = max(1, min(10, int(limit)))
    created = []
    with engine.begin() as conn:
        rows = conn.execute(text("""
            SELECT
                t.id AS target_id, t.origin, t.path_prefixes_json AS target_path_prefixes_json,
                t.created_by_id, t.monitor_interval_hours,
                j.start_url, j.path_prefixes_json AS job_path_prefixes_json,
                j.max_pages, j.max_depth, j.capture_modules_json
              FROM zhixu_website_capture_target t
              JOIN zhixu_website_capture_job j
                ON j.id = (
                    SELECT j2.id
                      FROM zhixu_website_capture_job j2
                     WHERE j2.target_id = t.id
                       AND j2.status = 'succeeded'
                     ORDER BY j2.finished_at DESC, j2.id DESC
                     LIMIT 1
                )
             WHERE t.monitor_enabled = 1
               AND t.is_active = 1
               AND (t.authorization_expires_at IS NULL OR t.authorization_expires_at >= :now)
               AND t.monitor_next_at IS NOT NULL
               AND t.monitor_next_at <= :now
               AND NOT EXISTS (
                    SELECT 1 FROM zhixu_website_capture_job active_job
                     WHERE active_job.target_id = t.id
                       AND active_job.status IN ('queued', 'running')
               )
             ORDER BY t.monitor_next_at ASC, t.id ASC
             LIMIT :limit FOR UPDATE SKIP LOCKED
        """), {"now": now, "limit": limit}).mappings().all()
        for row in rows:
            target_id = int(row["target_id"])
            try:
                target_prefixes = normalize_path_prefixes(
                    json.loads(row["target_path_prefixes_json"] or "[]")
                )
                start_url = normalize_capture_url(
                    row["start_url"], row["origin"], target_prefixes
                )
                job_prefixes = normalize_path_prefixes(
                    json.loads(row["job_path_prefixes_json"] or "[]")
                )
                max_pages, max_depth = validate_job_limits(
                    row["max_pages"], row["max_depth"]
                )
                modules = json.loads(row["capture_modules_json"] or '["auto"]')
                if not isinstance(modules, list) or not modules:
                    modules = ["auto"]
                modules_json = json.dumps(modules, ensure_ascii=False)
            except (TypeError, ValueError, json.JSONDecodeError) as exc:
                LOG.warning(
                    "Skipping scheduled monitor for target %s due to invalid stored scope (%s)",
                    target_id, type(exc).__name__,
                )
                conn.execute(text("""
                    UPDATE zhixu_website_capture_target
                       SET monitor_next_at = DATE_ADD(:now, INTERVAL monitor_interval_hours HOUR),
                           monitor_last_change_summary = '自动监测未创建：授权路径或采集配置无效，请检查站点登记。',
                           updated_at = :now
                     WHERE id = :target_id AND monitor_enabled = 1
                """), {"now": now, "target_id": target_id})
                continue
            job_key = "WSI-" + uuid.uuid4().hex[:16].upper()
            inserted = conn.execute(text("""
                INSERT INTO zhixu_website_capture_job (
                    job_key, target_id, created_by_id, start_url, path_prefixes_json,
                    max_pages, max_depth, probe_interactions, screenshots_enabled,
                    demo_data_confirmed, capture_modules_json, trigger_type, status,
                    progress_total, progress_completed, attempt_count, created_at, updated_at
                ) VALUES (
                    :job_key, :target_id, :created_by_id, :start_url, :path_prefixes_json,
                    :max_pages, :max_depth, 0, 0, 0, :capture_modules_json, 'monitor',
                    'queued', 0, 0, 0, :now, :now
                )
            """), {
                "job_key": job_key, "target_id": target_id,
                "created_by_id": row["created_by_id"],
                "start_url": start_url,
                "path_prefixes_json": json.dumps(job_prefixes, ensure_ascii=False),
                "max_pages": max_pages, "max_depth": max_depth,
                "capture_modules_json": modules_json, "now": now,
            })
            job_id = int(inserted.lastrowid)
            conn.execute(text("""
                UPDATE zhixu_website_capture_target
                   SET monitor_last_job_id = :job_id,
                       monitor_next_at = DATE_ADD(:now, INTERVAL monitor_interval_hours HOUR),
                       monitor_last_change_summary = '定期采集任务已排队，等待版本比较。',
                       updated_at = :now
                 WHERE id = :target_id AND monitor_enabled = 1
            """), {"now": now, "job_id": job_id, "target_id": target_id})
            created.append(job_key)
    return created


def record_monitor_result(engine, job, manifest=None, *, error_summary=""):
    """Persist a concise change alert for the target after an automatic monitoring run."""
    if str(job.get("trigger_type") or "") != "monitor":
        return
    target_id = int(job["target_id"])
    now = local_now()
    detected = False
    if error_summary:
        summary_text = "自动监测失败：" + str(error_summary)
    else:
        diff = (manifest or {}).get("version_diff_summary") or {}
        if not diff.get("available"):
            summary_text = "自动检查完成，但没有可用的历史成功基线。"
        else:
            added = max(0, int(diff.get("added", 0)))
            removed = max(0, int(diff.get("removed", 0)))
            changed = max(0, int(diff.get("changed", 0)))
            detected = bool(added or removed or changed)
            summary_text = (
                f"发现网站结构变化：新增 {added}、删除 {removed}、变更 {changed}。"
                if detected else "本次自动检查未发现页面结构变化。"
            )
    with engine.begin() as conn:
        conn.execute(text("""
            UPDATE zhixu_website_capture_target
               SET monitor_last_at = :now,
                   monitor_last_change_detected = :detected,
                   monitor_last_change_summary = :summary,
                   updated_at = :now
             WHERE id = :target_id
        """), {
            "detected": detected, "summary": summary_text[:500],
            "now": now, "target_id": target_id,
        })


def claim_next_job(engine, worker_id: str, now: datetime | None = None):
    """Claim one ready job atomically; MySQL 8 SKIP LOCKED permits multiple workers."""
    now = now or local_now()
    with engine.begin() as conn:
        conn.execute(text("""
            UPDATE zhixu_website_capture_job j
            JOIN zhixu_website_capture_target t ON t.id = j.target_id
               SET j.status = 'cancelled',
                   j.error_code = 'authorization_unavailable',
                   j.error_summary = '参考站点授权已撤销或过期，任务已取消。',
                   j.finished_at = :now, j.updated_at = :now,
                   j.worker_id = NULL, j.lease_expires_at = NULL
             WHERE j.status = 'queued'
               AND (t.is_active = 0 OR
                    (t.authorization_expires_at IS NOT NULL AND t.authorization_expires_at < :now))
        """), {"now": now})
        conn.execute(text("""
            UPDATE zhixu_website_capture_job j
            JOIN zhixu_website_capture_target t ON t.id = j.target_id
               SET j.status = 'cancelled',
                   j.error_code = 'authorization_unavailable',
                   j.error_summary = '参考站点授权已撤销或过期，任务已停止。',
                   j.finished_at = :now, j.updated_at = :now,
                   j.worker_id = NULL, j.lease_expires_at = NULL
             WHERE j.status = 'running' AND j.lease_expires_at <= :now
               AND (t.is_active = 0 OR
                    (t.authorization_expires_at IS NOT NULL AND t.authorization_expires_at < :now))
        """), {"now": now})
        conn.execute(text("""
            UPDATE zhixu_website_capture_job
               SET status = 'cancelled',
                   error_code = 'cancelled_after_worker_loss',
                   error_summary = '管理员已请求停止，工作进程租约到期后自动结束。',
                   finished_at = :now, updated_at = :now,
                   worker_id = NULL, lease_expires_at = NULL
             WHERE status = 'running' AND lease_expires_at <= :now
               AND cancel_requested_at IS NOT NULL
        """), {"now": now})
        conn.execute(text("""
            UPDATE zhixu_website_capture_job
               SET status = 'failed',
                   error_code = 'worker_attempts_exhausted',
                   error_summary = '工作进程多次中断，任务已停止；请检查后重新创建。',
                   finished_at = :now, updated_at = :now,
                   worker_id = NULL, lease_expires_at = NULL
             WHERE status = 'running' AND lease_expires_at <= :now
               AND attempt_count >= :max_attempts
        """), {"now": now, "max_attempts": MAX_ATTEMPTS})
        row = conn.execute(text("""
            SELECT
                j.id, j.job_key, j.target_id, j.start_url,
                j.path_prefixes_json AS job_path_prefixes_json,
                j.max_pages, j.max_depth, j.probe_interactions,
                j.screenshots_enabled, j.demo_data_confirmed, j.capture_modules_json,
                j.attempt_count, j.created_by_id, j.trigger_type,
                t.origin AS target_origin,
                t.path_prefixes_json AS target_path_prefixes_json,
                t.is_active AS target_is_active,
                t.authorization_expires_at
              FROM zhixu_website_capture_job j
              JOIN zhixu_website_capture_target t ON t.id = j.target_id
             WHERE (
                    (j.status = 'queued' AND
                     (j.next_attempt_at IS NULL OR j.next_attempt_at <= :now))
                    OR
                    (j.status = 'running' AND j.lease_expires_at <= :now)
                   )
               AND j.attempt_count < :max_attempts
               AND j.cancel_requested_at IS NULL
               AND COALESCE(j.trigger_type, 'manual') <> 'browser_extension'
               AND t.is_active = 1
               AND (t.authorization_expires_at IS NULL OR t.authorization_expires_at >= :now)
             ORDER BY j.created_at ASC, j.id ASC
             LIMIT 1 FOR UPDATE SKIP LOCKED
        """), {"now": now, "max_attempts": MAX_ATTEMPTS}).mappings().first()
        if row is None:
            return None
        row = dict(row)
        result = conn.execute(text("""
            UPDATE zhixu_website_capture_job
               SET status = 'running', worker_id = :worker_id,
                   lease_expires_at = :lease_until, next_attempt_at = NULL,
                   attempt_count = attempt_count + 1,
                   progress_total = max_pages, progress_completed = 0,
                   current_url = '', error_code = NULL, error_summary = '',
                   started_at = COALESCE(started_at, :now), updated_at = :now
             WHERE id = :job_id
               AND (
                    status = 'queued'
                    OR (status = 'running' AND lease_expires_at <= :now)
               )
        """), {
            "worker_id": worker_id, "lease_until": now + timedelta(seconds=LEASE_SECONDS),
            "job_id": row["id"], "now": now,
        })
        if result.rowcount != 1:
            return None
        row["attempt_count"] = int(row["attempt_count"] or 0) + 1
        return row


def update_progress(engine, job_id: int, worker_id: str, completed: int, current_url: str):
    with engine.begin() as conn:
        result = conn.execute(text("""
            UPDATE zhixu_website_capture_job
               SET progress_completed = :completed,
                   current_url = :current_url, updated_at = :now
             WHERE id = :job_id AND status = 'running' AND worker_id = :worker_id
               AND lease_expires_at > :now
        """), {
            "completed": max(0, int(completed)),
            "current_url": str(current_url or "")[:2048],
            "now": local_now(), "job_id": job_id, "worker_id": worker_id,
        })
        return result.rowcount == 1


def heartbeat_loop(engine, job, worker_id, stop_event, cancel_event, state):
    interval = max(5, LEASE_SECONDS // 3)
    while not stop_event.wait(interval):
        now = local_now()
        try:
            with engine.begin() as conn:
                row = conn.execute(text("""
                    SELECT j.cancel_requested_at, t.is_active, t.authorization_expires_at
                      FROM zhixu_website_capture_job j
                      JOIN zhixu_website_capture_target t ON t.id = j.target_id
                     WHERE j.id = :job_id AND j.status = 'running'
                       AND j.worker_id = :worker_id
                """), {"job_id": job["id"], "worker_id": worker_id}).mappings().first()
                if row is None:
                    state["reason"] = "lease_lost"
                    cancel_event.set()
                    return
                if row["cancel_requested_at"] is not None:
                    state["reason"] = "cancelled"
                    cancel_event.set()
                    return
                if not row["is_active"]:
                    state["reason"] = "authorization_revoked"
                    cancel_event.set()
                    return
                if row["authorization_expires_at"] and row["authorization_expires_at"] < now:
                    state["reason"] = "authorization_expired"
                    cancel_event.set()
                    return
                result = conn.execute(text("""
                    UPDATE zhixu_website_capture_job
                       SET lease_expires_at = :lease_until, updated_at = :now
                     WHERE id = :job_id AND status = 'running' AND worker_id = :worker_id
                """), {
                    "lease_until": now + timedelta(seconds=LEASE_SECONDS),
                    "now": now, "job_id": job["id"], "worker_id": worker_id,
                })
                if result.rowcount != 1:
                    state["reason"] = "lease_lost"
                    cancel_event.set()
                    return
        except Exception:
            LOG.exception("Worker heartbeat failed for job %s", job["job_key"])
            state["reason"] = "lease_lost"
            cancel_event.set()
            return


def _bounded_metadata(record: dict) -> str:
    safe = capture.redact_metadata(record if isinstance(record, dict) else {})
    safe.pop("_queue_links", None)
    projection = {key: safe[key] for key in METADATA_FIELDS if key in safe}
    for key in ("links", "asset_metadata", "controls", "sections", "headings",
                "interaction_inventory", "captured_states", "text_blocks", "dom_elements"):
        if isinstance(projection.get(key), list):
            projection[key] = projection[key][:80]
    encoded = json.dumps(projection, ensure_ascii=False, separators=(",", ":"))
    if len(encoded.encode("utf-8")) <= METADATA_LIMIT:
        return encoded
    for key in (
        "captured_states", "dom_elements", "asset_metadata", "links",
        "controls", "sections", "headings", "text_blocks"
    ):
        if isinstance(projection.get(key), list):
            projection[key] = projection[key][:10]
            encoded = json.dumps(projection, ensure_ascii=False, separators=(",", ":"))
            if len(encoded.encode("utf-8")) <= METADATA_LIMIT:
                return encoded
    return json.dumps({
        "title": capture.redact_text(str(record.get("title") or "")),
        "metadata_truncated": True,
        "capture_scope": "visible_semantic_structure_and_allowlisted_resource_metadata",
    }, ensure_ascii=False, separators=(",", ":"))



def assess_page_structural_quality(record):
    """Require rendered structural evidence; long source-code text is not a usable page."""
    if not isinstance(record, dict):
        return {"level": "incomplete", "score": 0, "reason": "页面记录格式无效", "evidence": {}}
    existing = record.get("quality")
    if isinstance(existing, dict) and existing.get("level") in {
        "incomplete", "poor", "failed", "capture_incomplete"
    }:
        return existing
    metadata = record.get("metadata") if isinstance(record.get("metadata"), dict) else record

    def items(name):
        value = metadata.get(name)
        return value if isinstance(value, list) else []

    headings = items("headings")
    sections = items("sections")
    links = items("links")
    text_blocks = items("text_blocks")
    dom = items("dom_elements")
    assets = items("asset_metadata")
    controls = items("controls")
    navigation = items("navigation")
    pagination = items("pagination")
    title = str(record.get("title") or metadata.get("title") or "").strip()
    readiness = metadata.get("readiness") if isinstance(metadata.get("readiness"), dict) else {}
    try:
        body_length = max(0, min(10_000_000, int(
            readiness.get("body_text_length")
            or metadata.get("body_text_length")
            or metadata.get("text_length")
            or sum(len(str(item)) for item in text_blocks)
        )))
    except (TypeError, ValueError, OverflowError):
        body_length = 0

    structural_count = (
        len(headings) + len(sections) + len(links) + len(dom)
        + len(controls) + len(navigation) + len(pagination)
    )
    source_sample = "\n".join(str(item) for item in text_blocks[:40])
    source_payload = bool(capture._looks_like_source_payload(source_sample))
    visible_content = len(text_blocks) >= 3 and (body_length >= 160 or (bool(headings) and bool(sections) and sum(len(str(item)) for item in text_blocks[:20]) >= 8))
    asset_evidence = len(assets) >= 2
    evidence = {
        "title": bool(title),
        "headings": len(headings),
        "sections": len(sections),
        "links": len(links),
        "text_blocks": len(text_blocks),
        "dom_elements": len(dom),
        "controls": len(controls),
        "navigation": len(navigation),
        "pagination": len(pagination),
        "assets": len(assets),
        "structural_count": structural_count,
        "body_text_length": body_length,
        "source_payload_detected": source_payload,
    }
    score = min(
        100,
        (15 if title else 0)
        + min(15, len(headings) * 3)
        + min(15, len(sections) * 2)
        + min(10, len(links))
        + min(20, len(dom) // 2)
        + min(10, len(controls) * 2)
        + min(20, len(text_blocks) * 4)
        + min(5, len(assets))
    )
    reasons = []
    if not title:
        reasons.append("缺少有效页面标题")
    if structural_count < 2:
        reasons.append("缺少可验证的 DOM、栏目、链接或交互结构")
    if not visible_content and not asset_evidence:
        reasons.append("缺少足够的可见正文或素材证据")
    if source_payload:
        reasons.append("页面正文疑似脚本或源代码文本，不能作为页面内容验收")
    usable = bool(
        title and structural_count >= 2
        and (visible_content or asset_evidence)
        and not source_payload
        and score >= 25
    )
    result = {
        "level": "usable" if usable else "incomplete",
        "score": score,
        "reason": "" if usable else "；".join(reasons),
        "evidence": evidence,
        "assessment_version": "structural_evidence_v2",
    }
    record["quality"] = result
    return result

def _normalize_capture_record_status(record: dict) -> str:
    """Apply the same quality gate before DB ingestion and artifact/report persistence."""
    allowed = {
        "captured", "capture_incomplete", "authentication_required",
        "http_error", "robots_disallowed", "capture_failed",
    }
    access_status = str(record.get("access_status") or "capture_failed")
    if access_status not in allowed:
        access_status = "capture_failed"
    if access_status == "captured":
        quality = assess_page_structural_quality(record)
        if quality.get("level") != "usable":
            access_status = "capture_incomplete"
    record["access_status"] = access_status
    return access_status


def ingest_manifest(engine, job, worker_id, attempt_dir: Path, manifest: dict):
    artifact_root = Path(os.environ.get("WSI_ARTIFACT_DIR", "/data/wsi")).resolve()
    records = manifest.get("records")
    if not isinstance(records, list) or len(records) > int(job["max_pages"]):
        raise ValueError("invalid_capture_manifest_records")
    manifest_key = str(attempt_dir.relative_to(artifact_root) / "manifest.json")
    with engine.begin() as conn:
        control = conn.execute(text("""
            SELECT j.cancel_requested_at, j.lease_expires_at,
                   t.is_active, t.authorization_expires_at
              FROM zhixu_website_capture_job j
              JOIN zhixu_website_capture_target t ON t.id = j.target_id
             WHERE j.id = :job_id AND j.status = 'running' AND j.worker_id = :worker_id
             FOR UPDATE
        """), {"job_id": job["id"], "worker_id": worker_id}).mappings().first()
        if control is None or control["lease_expires_at"] <= local_now():
            raise RuntimeError("worker_lease_lost")
        if control["cancel_requested_at"] is not None:
            raise RuntimeError("job_cancel_requested")
        if not control["is_active"]:
            raise RuntimeError("target_authorization_revoked")
        if control["authorization_expires_at"] and control["authorization_expires_at"] < local_now():
            raise RuntimeError("target_authorization_expired")
        for record in records:
            if not isinstance(record, dict):
                continue
            raw_url = record.get("source_url") or job["start_url"]
            source_url = capture.redact_route_url(str(raw_url))
            source_hash = hashlib.sha256(source_url.encode("utf-8")).hexdigest()
            title = capture.redact_text(str(record.get("title") or ""))[:255]
            access_status = _normalize_capture_record_status(record)
            fingerprint = capture._fingerprint(record) if access_status == "captured" else None
            screenshot_key = None
            screenshot_ref = record.get("screenshot_reference")
            if job["screenshots_enabled"] and isinstance(screenshot_ref, str):
                filename = Path(screenshot_ref).name
                candidate = (attempt_dir / filename).resolve()
                if (
                    filename == screenshot_ref and filename.endswith(".png")
                    and candidate.parent == attempt_dir.resolve() and candidate.is_file()
                ):
                    screenshot_key = str(candidate.relative_to(artifact_root))
            metadata_json = _bounded_metadata(record)
            conn.execute(text("""
                INSERT INTO zhixu_website_capture_page
                    (job_id, source_url, source_url_hash, page_title, access_status,
                     fingerprint, metadata_json, screenshot_key, captured_at, created_at)
                VALUES
                    (:job_id, :source_url, :source_hash, :title, :access_status,
                     :fingerprint, :metadata_json, :screenshot_key, :now, :now)
                ON DUPLICATE KEY UPDATE
                    source_url = VALUES(source_url),
                    page_title = VALUES(page_title),
                    access_status = VALUES(access_status),
                    fingerprint = VALUES(fingerprint),
                    metadata_json = VALUES(metadata_json),
                    screenshot_key = VALUES(screenshot_key),
                    captured_at = VALUES(captured_at)
            """), {
                "job_id": job["id"], "source_url": source_url, "source_hash": source_hash,
                "title": title, "access_status": access_status,
                "fingerprint": fingerprint, "metadata_json": metadata_json,
                "screenshot_key": screenshot_key, "now": local_now(),
            })
    usable_count = sum(
        1 for item in records
        if isinstance(item, dict) and item.get("access_status") == "captured"
        and assess_page_structural_quality(item).get("level") == "usable"
    )
    incomplete_count = sum(
        1 for item in records if isinstance(item, dict) and (
            item.get("access_status") in {"capture_incomplete", "authentication_required"}
            or (item.get("access_status") == "captured"
                and assess_page_structural_quality(item).get("level") != "usable")
        )
    )
    return manifest_key, usable_count, incomplete_count


def classify_capture_failure(records):
    """Return a stable, actionable failure code without weakening page-quality checks."""
    records = [item for item in (records or []) if isinstance(item, dict)]
    statuses = {str(item.get("access_status") or "unknown") for item in records}
    if statuses == {"robots_disallowed"}:
        return "robots_disallowed"
    if statuses == {"http_error"}:
        codes = {str(item.get("http_status") or "") for item in records}
        if codes and codes <= {"404", "410"}:
            return "page_not_found"
        return "http_error"
    if statuses == {"authentication_required"}:
        return "authentication_required"
    if statuses and statuses <= {"capture_incomplete", "captured"}:
        return "capture_incomplete"
    if statuses == {"capture_failed"}:
        return "capture_failed"
    return "capture_quality_too_low"


def _finalize(engine, job, worker_id, status, *, manifest_key=None,
              progress_completed=None, error_code=None, error_summary=""):
    now = local_now()
    with engine.begin() as conn:
        result = conn.execute(text("""
            UPDATE zhixu_website_capture_job
               SET status = :status,
                   progress_completed = COALESCE(:progress_completed, progress_completed),
                   current_url = '', manifest_key = COALESCE(:manifest_key, manifest_key),
                   error_code = :error_code, error_summary = :error_summary,
                   progress_total = CASE
                       WHEN :status IN ('succeeded','failed') AND :progress_completed IS NOT NULL
                       THEN :progress_completed ELSE progress_total END,
                   finished_at = :now, updated_at = :now,
                   worker_id = NULL, lease_expires_at = NULL,
                   next_attempt_at = NULL
             WHERE id = :job_id AND status = 'running' AND worker_id = :worker_id
               AND lease_expires_at > :now
               AND (:status = 'cancelled' OR cancel_requested_at IS NULL)
        """), {
            "status": status, "progress_completed": progress_completed,
            "manifest_key": manifest_key, "error_code": error_code,
            "error_summary": str(error_summary or "")[:1000],
            "now": now, "job_id": job["id"], "worker_id": worker_id,
        })
        return result.rowcount == 1


def release_job_for_shutdown(engine, job, worker_id):
    """Return a live job to the queue without consuming a retry attempt during deploy."""
    now = local_now()
    with engine.begin() as conn:
        result = conn.execute(text("""
            UPDATE zhixu_website_capture_job
               SET status = 'queued', worker_id = NULL, lease_expires_at = NULL,
                   next_attempt_at = :next_attempt_at,
                   attempt_count = GREATEST(attempt_count - 1, 0),
                   current_url = '', error_code = 'worker_shutdown',
                   error_summary = '系统维护期间工作进程正常退出，任务已重新排队。',
                   finished_at = NULL, updated_at = :now
             WHERE id = :job_id AND status = 'running' AND worker_id = :worker_id
               AND cancel_requested_at IS NULL
        """), {
            "next_attempt_at": now + timedelta(seconds=5),
            "now": now, "job_id": job["id"], "worker_id": worker_id,
        })
        return result.rowcount == 1


def _friendly_capture_error(error_code):
    """Translate technical exception names into actionable, non-sensitive operator guidance."""
    code = str(error_code or "").lower()
    known = {
        "timeouterror": ("page_timeout", "页面加载超时。请检查目标网站响应速度、网络连通性，必要时降低页面上限后重试。"),
        "targetclosederror": ("browser_closed", "浏览器页面或上下文提前关闭。请检查 Worker 内存、浏览器进程和容器资源后重试。"),
        "browsererror": ("browser_error", "浏览器启动或执行失败。请检查 Chromium 依赖、Worker 日志及容器资源。"),
        "connectionerror": ("network_connection_error", "连接目标网站失败。请检查 DNS、网络出口、目标站点状态及防火墙规则。"),
        "connecterror": ("network_connection_error", "无法连接目标网站。请检查 DNS、网络出口和目标站点可用性。"),
        "sslerror": ("tls_error", "HTTPS/TLS 握手失败。请检查目标站点证书链、TLS 配置及系统 CA 证书。"),
        "httperror": ("http_error", "目标网站返回 HTTP 错误。请检查页面状态码、访问限制及授权路径。"),
        "valueerror": ("capture_configuration_error", "采集参数或授权范围配置无效。请检查起始 URL、域名和允许路径。"),
        "runtimeerror": ("capture_runtime_error", "采集运行过程发生异常。请结合本任务 Worker 日志和采集清单定位具体页面。"),
    }
    return known.get(code, (code[:64] or "capture_error",
                            "采集执行遇到未分类异常。请查看 Worker 日志中的异常类型和任务清单，再决定是否重试。"))


def _schedule_retry(engine, job, worker_id, error_code):
    attempt = int(job["attempt_count"])
    now = local_now()
    friendly_code, friendly_summary = _friendly_capture_error(error_code)
    if attempt < MAX_ATTEMPTS:
        delay = RETRY_DELAYS[min(attempt - 1, len(RETRY_DELAYS) - 1)]
        status = "queued"
        next_attempt = now + timedelta(seconds=delay)
        summary = friendly_summary + " 系统已安排自动重试。"
    else:
        status = "failed"
        next_attempt = None
        summary = friendly_summary + " 已达到最大重试次数，任务停止。"
    with engine.begin() as conn:
        result = conn.execute(text("""
            UPDATE zhixu_website_capture_job
               SET status = :status, worker_id = NULL, lease_expires_at = NULL,
                   next_attempt_at = :next_attempt_at, error_code = :error_code,
                   error_summary = :error_summary, current_url = '',
                   finished_at = :finished_at, updated_at = :now
             WHERE id = :job_id AND status = 'running' AND worker_id = :worker_id
               AND lease_expires_at > :now AND cancel_requested_at IS NULL
        """), {
            "status": status, "next_attempt_at": next_attempt,
            "error_code": friendly_code, "error_summary": summary,
            "finished_at": now if status == "failed" else None,
            "now": now, "job_id": job["id"], "worker_id": worker_id,
        })
        updated = result.rowcount == 1
    if updated and status == "failed":
        record_monitor_result(engine, job, error_summary=summary)
    return updated


def summarize_capture_diagnostics(records):
    """Produce actionable, privacy-safe reasons when no page is structurally usable."""
    records = [item for item in (records or []) if isinstance(item, dict)]
    if not records:
        return "没有生成任何页面记录。请检查入口 URL、授权路径范围、robots 规则和 Worker 网络连接。"
    counts = {}
    examples = []
    for item in records:
        status = str(item.get("access_status") or "unknown")
        counts[status] = counts.get(status, 0) + 1
        if len(examples) >= 4:
            continue
        title = capture.redact_text(str(item.get("title") or ""))[:80]
        quality = item.get("quality") if isinstance(item.get("quality"), dict) else {}
        reason = str(quality.get("reason") or item.get("failure_type") or "")
        http_status = item.get("http_status")
        if status == "http_error":
            detail = "HTTP " + str(http_status or "响应错误")
        elif status == "robots_disallowed":
            detail = "robots.txt 不允许采集"
        elif status == "capture_incomplete":
            detail = reason or "页面已打开，但未达到结构质量标准"
        elif status == "capture_failed":
            detail = str(item.get("failure_type") or "页面采集异常")
        else:
            detail = reason or status
        examples.append((title or str(item.get("source_url") or "页面")[:100], detail[:180]))
    summary = "页面结果：" + "、".join(
        "%s %s 个" % (name, count) for name, count in sorted(counts.items())
    ) + "。"
    if examples:
        summary += " 诊断：" + "；".join(
            "%s：%s" % (title, reason) for title, reason in examples
        )
    statuses = set(counts)
    if statuses == {"robots_disallowed"}:
        summary += (
            " 处理建议：目标站点 robots.txt 明确禁止自动采集；本任务不会绕过该规则。"
            "请联系站点管理员取得允许采集的入口或正式授权后，再按其提供的范围重新登记。"
        )
    elif statuses == {"http_error"}:
        codes = sorted({str(item.get("http_status") or "") for item in records if item.get("http_status")})
        summary += (
            " 处理建议：核对完整页面 URL（包括文件名、大小写和路径），"
            "并确认页面当前可公开访问；HTTP 错误不会通过扩大授权路径自动修复。"
        )
        if codes:
            summary += " HTTP 状态：" + "、".join(codes[:5]) + "。"
    elif statuses <= {"capture_incomplete", "captured"}:
        summary += (
            " 处理建议：页面已响应，但结构证据不足；检查页面是否依赖客户端渲染、"
            "是否需要在正常登录的浏览器中由扩展采集，以及是否触发了懒加载。"
        )
    elif "robots_disallowed" in statuses:
        summary += (
            " 处理建议：部分页面被 robots.txt 禁止；不会尝试绕过。"
            "请联系站点管理员确认可采集路径，并仅重新登记明确允许的范围。"
        )
    else:
        summary += (
            " 请核对入口 URL 是否有多余空格/字符、允许路径前缀是否覆盖页面、"
            "Worker 网络连接及页面是否依赖客户端脚本。需要登录的页面请使用正常登录的授权浏览器会话；"
            "不得绕过验证码、访问限制或 robots 规则。"
        )
    return summary[:950]


def _build_next_capture_plan(records, manifest, status_counts, usable, incomplete, failed):
    """Recommend a safe next capture step from observed statuses and crawl-frontier evidence."""
    def bounded_count(value):
        try:
            return max(0, min(10_000_000, int(value or 0)))
        except (TypeError, ValueError, OverflowError):
            return 0

    discovery = manifest.get("discovery_summary") or {}
    discovery = discovery if isinstance(discovery, dict) else {}
    frontier = discovery.get("frontier_audit") or {}
    frontier = frontier if isinstance(frontier, dict) else {}
    rejected = frontier.get("rejected") or {}
    rejected = rejected if isinstance(rejected, dict) else {}
    limits = discovery.get("limits") or {}
    limits = limits if isinstance(limits, dict) else {}
    resume = manifest.get("resume_summary") or {}
    resume = resume if isinstance(resume, dict) else {}

    page_limit_hits = bounded_count(rejected.get("page_limit"))
    depth_limit_hits = bounded_count(rejected.get("depth_limit"))
    out_of_scope_hits = bounded_count(rejected.get("out_of_scope"))
    remaining_frontier = bounded_count(resume.get("remaining_queue_at_manifest"))
    max_pages = min(100, bounded_count(limits.get("max_pages")))
    max_depth = min(5, bounded_count(limits.get("max_depth")))
    auth_required = bounded_count(status_counts.get("authentication_required"))
    robots_blocked = bounded_count(status_counts.get("robots_disallowed"))
    incomplete_pages = bounded_count(status_counts.get("capture_incomplete"))
    http_errors = bounded_count(status_counts.get("http_error"))
    runtime_failures = bounded_count(status_counts.get("capture_failed"))

    evidence_fields = {
        "headings": "页面标题",
        "sections": "页面区块",
        "navigation": "导航",
        "controls": "交互控件",
        "assets": "媒体资源",
        "links": "站内链接",
        "design_tokens": "设计参数",
        "content_modules": "内容模块",
    }
    missing_evidence = {}
    pages_with_evidence_gaps = []
    for record in records:
        if not isinstance(record, dict) or record.get("access_status") != "captured":
            continue
        missing = [
            field for field in evidence_fields
            if not (record.get("asset_metadata") if field == "assets" else record.get(field))
        ]
        if missing:
            raw_url = str(record.get("source_url") or record.get("url") or "")
            try:
                safe_url = capture.redact_route_url(raw_url)[:500] if raw_url else ""
            except ValueError:
                safe_url = ""
            pages_with_evidence_gaps.append({
                "url": safe_url,
                "title": capture.redact_text(str(record.get("title") or ""))[:100],
                "missing_fields": missing,
            })
            for field in missing:
                missing_evidence[field] = missing_evidence.get(field, 0) + 1

    recommendations = []

    def add(code, priority, title, reason, action):
        recommendations.append({
            "code": code,
            "priority": priority,
            "title": title,
            "reason": reason,
            "action": action,
        })

    if auth_required:
        add(
            "authorized_session_required", "high", "对需要登录的页面使用正常授权会话",
            f"发现 {auth_required} 个页面需要登录验证；这些页面不能计入有效业务页面。",
            "由有权访问该站点的管理员在自己的 Chrome 正常登录会话中启动授权采集；不要导出密码、Cookie 或浏览器存储，也不要绕过验证码或访问控制。",
        )
    if incomplete_pages:
        add(
            "recapture_incomplete_pages", "high", "复采结构不完整的页面",
            f"有 {incomplete_pages} 个页面访问成功但结构证据不足，不能按完整页面验收。",
            "先查看页面质量原因，再在相同授权范围内重新采集；必要时检查客户端渲染、页面稳定时间和懒加载资源。",
        )
    if pages_with_evidence_gaps:
        top_missing = sorted(missing_evidence.items(), key=lambda item: (-item[1], item[0]))[:5]
        detail = "、".join("%s %s 页" % (evidence_fields[field], count) for field, count in top_missing)
        add(
            "fill_evidence_gaps", "medium", "按页面补齐结构证据缺口",
            f"有 {len(pages_with_evidence_gaps)} 个已成功读取页面缺少部分结构证据；主要缺口：{detail}。不同页面类型可能不包含全部证据，需结合页面用途复核。",
            "先打开下方缺口页面清单核对页面类型，再在相同 origin 和已授权路径内安排定向复采；不自动扩大路径、不触发高风险业务操作。",
        )
    if http_errors or runtime_failures:
        add(
            "review_failed_pages", "medium", "检查失败页面后再决定是否重试",
            f"发现 HTTP 错误 {http_errors} 个、采集运行失败 {runtime_failures} 个。",
            "先核对完整页面 URL、HTTP 状态和 Worker 日志；仅对确认属于临时故障的页面安排重试，不要重复请求明确拒绝访问的页面。",
        )
    if robots_blocked:
        add(
            "respect_robots_policy", "info", "处理 robots.txt 禁止访问的页面",
            f"有 {robots_blocked} 个页面被 robots.txt 规则禁止。",
            "系统不会绕过 robots.txt；保持跳过状态。如确需采集，请联系站点管理员确认许可及规则。",
        )
    if page_limit_hits or remaining_frontier:
        suggested_pages = min(100, max(max_pages + 10, max_pages * 2)) if max_pages else None
        if max_pages >= 100:
            action = "已达到单任务 100 页上限；可将授权范围内不同入口拆分为多个任务，逐个确认起始 URL 和路径白名单。"
        else:
            action = f"确认仍有待处理页面后，可将下一轮页面上限调整为 {suggested_pages}；任务仍受原 origin、路径白名单和系统 100 页上限约束。"
        add(
            "increase_page_limit", "medium", "处理页面数量上限造成的未采集队列",
            f"页面上限拒绝候选 {page_limit_hits} 个，结束时仍排队 {remaining_frontier} 个；这不代表这些页面已采集。",
            action,
        )
    if depth_limit_hits:
        if max_depth >= 5:
            action = "已达到系统最大发现深度 5；如需继续，可在现有授权路径内选择更深层的具体页面作为新入口，不能自动扩大授权路径。"
        else:
            action = f"确认深层页面仍属于已授权路径后，可将下一轮发现深度从 {max_depth} 调整为 {max_depth + 1}。"
        add(
            "increase_discovery_depth", "medium", "处理发现深度限制",
            f"有 {depth_limit_hits} 个候选页面因超过当前发现深度而未入队。",
            action,
        )
    if out_of_scope_hits:
        add(
            "review_authorized_scope", "info", "人工复核授权范围外的页面线索",
            f"发现 {out_of_scope_hits} 个候选链接超出当前 origin 或路径白名单，系统已跳过。",
            "只有在取得明确授权后，管理员才可单独登记相应 origin 或调整路径白名单；系统不会自动扩展授权。",
        )
    if not recommendations and usable:
        add(
            "compare_or_monitor_baseline", "info", "进入跨站对比或建立版本基线",
            "本轮未发现需要立即复采的失败页面、未处理队列或范围限制证据。",
            "可将本次结果作为待审核基线，与另一份已授权网站采集结果进行页面/组件差异比较，或启用定期版本监测。",
        )
    if not usable and not recommendations:
        add(
            "inspect_capture_setup", "high", "检查入口和采集配置",
            "本轮没有可用页面，也没有足够的状态证据自动确定原因。",
            "检查入口 URL、授权 origin 与路径前缀、Worker 健康状态和任务日志；修正后再手动重试。",
        )

    needs_follow_up = any(item["priority"] in {"high", "medium"} for item in recommendations)
    if not usable:
        plan_status = "no_usable_pages"
    elif needs_follow_up:
        plan_status = "needs_follow_up"
    elif any(item["code"] in {"respect_robots_policy", "review_authorized_scope"} for item in recommendations):
        plan_status = "scope_limited"
    else:
        plan_status = "ready_for_comparison"

    return {
        "status": plan_status,
        "summary": {
            "no_usable_pages": "本轮没有可用于验收的完整页面，需要先处理采集问题。",
            "needs_follow_up": "本轮发现未完成项，建议按下列顺序继续采集。",
            "scope_limited": "本轮存在授权或访问边界限制，需要人工确认，系统不会自动扩大范围。",
            "ready_for_comparison": "本轮采集质量达到当前证据标准，可以进入跨站比较或版本监测。",
        }[plan_status],
        "evidence": {
            "page_count": len(records),
            "usable_pages": bounded_count(usable),
            "incomplete_pages": bounded_count(incomplete),
            "failed_pages": bounded_count(failed),
            "remaining_frontier": remaining_frontier,
            "page_limit_rejections": page_limit_hits,
            "depth_limit_rejections": depth_limit_hits,
            "out_of_scope_candidates": out_of_scope_hits,
            "pages_with_evidence_gaps": len(pages_with_evidence_gaps),
            "missing_evidence_counts": missing_evidence,
        },
        "evidence_gap_pages": pages_with_evidence_gaps[:100],
        "suggested_next_run": {
            "max_pages": min(100, max(max_pages + 10, max_pages * 2)) if (page_limit_hits or remaining_frontier) and max_pages and max_pages < 100 else None,
            "max_depth": max_depth + 1 if depth_limit_hits and max_depth < 5 else None,
        },
        "recommendations": recommendations[:8],
        "automatic_actions_taken": [],
        "authorization_scope_changed": False,
    }


def build_capture_report(job: dict, manifest: dict) -> dict:
    """Build a compact, privacy-conscious summary for administrators."""
    records = [item for item in (manifest.get("records") or []) if isinstance(item, dict)]
    status_counts = {}
    category_counts = {}
    module_counts = {}
    usable = incomplete = failed = 0
    for item in records:
        status = str(item.get("access_status") or "unknown")
        status_counts[status] = status_counts.get(status, 0) + 1
        if status == "captured":
            usable += 1
        elif status in {"capture_incomplete", "authentication_required"}:
            incomplete += 1
        else:
            failed += 1
        for category in item.get("page_categories") or []:
            key = str(category)[:80]
            category_counts[key] = category_counts.get(key, 0) + 1
        for module in item.get("content_modules") or []:
            key = str(module)[:100]
            module_counts[key] = module_counts.get(key, 0) + 1
    assets = manifest.get("asset_summary") or {}
    hierarchy = manifest.get("hierarchy_summary") or {}
    diff = manifest.get("version_diff_summary") or {"available": False}
    usable_records = [item for item in records if item.get("access_status") == "captured"]
    evidence_fields = {
        "headings": lambda item: item.get("headings"),
        "sections": lambda item: item.get("sections"),
        "navigation": lambda item: item.get("navigation"),
        "controls": lambda item: item.get("controls"),
        "dialogs": lambda item: item.get("dialogs") or item.get("captured_states"),
        "assets": lambda item: item.get("asset_metadata"),
        "links": lambda item: item.get("links"),
        "design_tokens": lambda item: item.get("design_tokens"),
        "readiness": lambda item: item.get("readiness"),
        "scroll_capture": lambda item: item.get("scroll_capture"),
        "content_modules": lambda item: item.get("content_modules"),
        "layout_tree": lambda item: item.get("layout_tree", {}).get("nodes") if isinstance(item.get("layout_tree"), dict) else None,
        "responsive_layout": lambda item: item.get("responsive_layout", {}).get("snapshots") if isinstance(item.get("responsive_layout"), dict) else None,
    }
    evidence_coverage = {}
    for field, getter in evidence_fields.items():
        observed = sum(1 for item in usable_records if getter(item))
        evidence_coverage[field] = {
            "pages_with_evidence": observed,
            "usable_page_denominator": len(usable_records),
            "coverage_ratio": round(observed / len(usable_records), 4) if usable_records else 0,
        }
    layout_summary = {
        "pages_with_layout_tree": 0,
        "node_count": 0,
        "grid_node_count": 0,
        "flex_node_count": 0,
        "interactive_node_count": 0,
    }
    responsive_summary = {
        "pages_with_responsive_observations": 0,
        "pages_with_horizontal_overflow": 0,
        "viewport_observation_count": 0,
        "layout_change_component_count": 0,
        "observed_widths": set(),
        "overflow_widths": set(),
    }
    for item in usable_records:
        responsive = item.get("responsive_layout") if isinstance(item.get("responsive_layout"), dict) else {}
        snapshots = responsive.get("snapshots") if isinstance(responsive.get("snapshots"), list) else []
        summary = responsive.get("summary") if isinstance(responsive.get("summary"), dict) else {}
        if snapshots:
            responsive_summary["pages_with_responsive_observations"] += 1
        if summary.get("overflow_detected"):
            responsive_summary["pages_with_horizontal_overflow"] += 1
        responsive_summary["viewport_observation_count"] += len(snapshots)
        responsive_summary["layout_change_component_count"] += int(summary.get("layout_change_component_count") or 0)
        responsive_summary["observed_widths"].update(summary.get("observed_widths") or [])
        responsive_summary["overflow_widths"].update(summary.get("horizontal_overflow_widths") or [])
    responsive_summary["observed_widths"] = sorted(responsive_summary["observed_widths"])
    responsive_summary["overflow_widths"] = sorted(responsive_summary["overflow_widths"])
    for item in usable_records:
        tree = item.get("layout_tree") if isinstance(item.get("layout_tree"), dict) else {}
        roots = tree.get("nodes") if isinstance(tree.get("nodes"), list) else []
        if roots:
            layout_summary["pages_with_layout_tree"] += 1
        stack = list(roots[:40])
        while stack and layout_summary["node_count"] < 100000:
            node = stack.pop()
            if not isinstance(node, dict):
                continue
            layout_summary["node_count"] += 1
            layout = node.get("layout") if isinstance(node.get("layout"), dict) else {}
            display = str(layout.get("display") or "").casefold()
            layout_summary["grid_node_count"] += display == "grid"
            layout_summary["flex_node_count"] += display in {"flex", "inline-flex"}
            layout_summary["interactive_node_count"] += bool(node.get("interactive"))
            stack.extend((node.get("children") or [])[:180])
    quality_levels = {}
    pages_without_core_structure = 0
    for item in records:
        quality = item.get("quality") if isinstance(item.get("quality"), dict) else {}
        level = str(quality.get("level") or "unrated")[:40]
        quality_levels[level] = quality_levels.get(level, 0) + 1
        if item.get("access_status") == "captured" and not (
            item.get("headings") or item.get("sections") or item.get("content_modules")
        ):
            pages_without_core_structure += 1
    return {
        "schema_version": 1,
        "report_type": "website_capture_summary",
        "job_key": str(job.get("job_key") or ""),
        "target_origin": str(job.get("target_origin") or ""),
        "trigger_type": str(job.get("trigger_type") or "manual"),
        "generated_at": manifest.get("created_at"),
        "result": {
            "page_count": len(records), "usable_pages": usable,
            "incomplete_pages": incomplete, "failed_pages": failed,
            "status_counts": status_counts,
        },
        "site_structure": {
            "max_level": int(hierarchy.get("max_level") or 0),
            "module_count": int(hierarchy.get("module_count") or 0),
            "hierarchy_node_count": len(manifest.get("site_hierarchy") or []),
            "hierarchy_integrity": manifest.get("hierarchy_integrity_summary") or {
                "page_count": len(manifest.get("site_hierarchy") or []),
                "relationship_counts": {}, "detached_page_count": 0,
            },
            "interaction_coverage": manifest.get("interaction_coverage_summary") or {
                "page_count": len(records), "safe_candidates": 0,
                "attempted_candidates": 0, "captured_states": 0,
            },
            "authentication_coverage": manifest.get("authentication_coverage_summary") or {
                "page_count": len(records), "login_required_pages": 0,
                "status_counts": {"unknown": len(records)},
            },
            "spa_runtime": manifest.get("spa_runtime_summary") or {
                "page_count": len(records), "diagnosed_page_count": 0,
                "framework_counts": {}, "routing_mode_counts": {},
                "app_mount_pages": 0, "client_route_link_count": 0,
            },
            "layout_summary": layout_summary,
            "responsive_layout_summary": responsive_summary,
            "category_counts": category_counts, "module_counts": module_counts,
        },
        "assets": {
            "unique_asset_count": int(assets.get("unique_asset_count") or 0),
            "type_count": int(assets.get("type_count") or 0),
            "total_references": int(assets.get("total_references") or 0),
            "duplicate_reference_count": int(assets.get("duplicate_reference_count") or 0),
            "by_type": manifest.get("asset_inventory") or {},
            "component_association": manifest.get("asset_component_summary") or {
                "asset_count": 0, "associated_asset_count": 0,
                "unassociated_asset_count": 0, "association_rate": 0,
                "asset_reference_count": 0, "assets_without_url_count": 0,
                "unique_asset_count": 0, "associated_unique_asset_count": 0,
                "unassociated_unique_asset_count": 0, "unique_association_rate": 0,
                "component_count": 0, "components": [],
            },
        },
        "version_diff": diff,
        "resume": manifest.get("resume_summary") or {"enabled": False, "resumed": False},
        "discovery": manifest.get("discovery_summary") or {
            "frontier_audit": {"candidate_count": 0, "queued_count": 0, "rejected": {}, "by_source": {}},
            "limits": {},
        },
        "next_capture_plan": _build_next_capture_plan(
            records, manifest, status_counts, usable, incomplete, failed
        ),
        "quality": {
            "usable_ratio": round(usable / len(records), 4) if records else 0,
            "partial": bool(incomplete or failed),
            "quality_level_counts": quality_levels,
            "pages_without_core_structure": pages_without_core_structure,
            "evidence_coverage": evidence_coverage,
            "coverage_denominator": "captured_pages_only",
            "coverage_notice": "覆盖率表示已采集页面中观察到该类证据的比例；页面类型不同会导致合理差异，不代表全站完整度或视觉验收通过。",
        },
    }


def _attach_previous_version_diff(engine, job, artifact_root: Path, attempt_dir: Path, manifest: dict):
    """Compare this successful capture with the latest successful run for the same authorized target."""
    with engine.connect() as conn:
        previous = conn.execute(text("""
            SELECT manifest_key FROM zhixu_website_capture_job
             WHERE target_id = :target_id AND id != :job_id
               AND status = 'succeeded' AND manifest_key IS NOT NULL
             ORDER BY finished_at DESC, id DESC LIMIT 1
        """), {"target_id": job["target_id"], "job_id": job["id"]}).mappings().first()
    if not previous:
        manifest["version_diff_summary"] = {"available": False, "reason": "no_previous_successful_capture"}
        return None
    key = str(previous.get("manifest_key") or "")
    previous_path = (artifact_root / key).resolve()
    if artifact_root.resolve() not in previous_path.parents or not previous_path.is_file():
        manifest["version_diff_summary"] = {"available": False, "reason": "previous_manifest_missing"}
        return None
    try:
        old_manifest = json.loads(previous_path.read_text(encoding="utf-8"))
        diff = capture.compare_manifests(manifest, old_manifest)
    except (OSError, TypeError, ValueError, KeyError) as exc:
        LOG.warning("Could not compare previous WSI manifest for %s: %s", job.get("job_key"), type(exc).__name__)
        manifest["version_diff_summary"] = {"available": False, "reason": "previous_manifest_invalid"}
        return None
    diff_path = attempt_dir / "version_diff.json"
    diff_path.write_text(json.dumps(diff, ensure_ascii=False, indent=2), encoding="utf-8")
    summary = dict(diff.get("summary") or {})
    manifest["version_diff_summary"] = {
        "available": True, "previous_manifest_key": key,
        "added": int(summary.get("added", 0)),
        "removed": int(summary.get("removed", 0)),
        "changed": int(summary.get("changed", 0)),
        "unchanged": int(summary.get("unchanged", 0)),
        "layout_changed": int(summary.get("layout_changed", 0)),
        "states_added": int(summary.get("states_added", 0)),
        "states_removed": int(summary.get("states_removed", 0)),
        "states_changed": int(summary.get("states_changed", 0)),
        "report_file": "version_diff.json",
    }
    return diff



def evaluate_feature_gap_resolution(
    reference_manifest: dict,
    verification_manifest: dict,
    source_url: str,
    target_url: str,
    gap_field: str,
    expected_features: list,
) -> dict:
    """Assess whether previously observed target gaps now appear in a fresh target capture."""
    supported_fields = {"headings", "sections", "navigation", "controls", "assets", "modules"}
    expected = list(dict.fromkeys(
        str(item).strip()[:200] for item in (expected_features or [])
        if isinstance(item, str) and item.strip()
    ))[:25]
    if gap_field not in supported_fields or not expected:
        return {
            "status": "not_applicable",
            "gap_field": gap_field,
            "expected_count": len(expected),
            "found_count": 0,
            "remaining_count": len(expected),
            "reason": "No machine-checkable feature list is attached to this task.",
        }

    reference_records = [
        item for item in (reference_manifest.get("records") or [])
        if isinstance(item, dict) and item.get("source_url")
    ]
    verification_records = [
        item for item in (verification_manifest.get("records") or [])
        if isinstance(item, dict) and item.get("source_url")
    ]
    reference_page = next(
        (item for item in reference_records if item.get("source_url") == source_url), None
    )
    verification_page = next(
        (item for item in verification_records if item.get("source_url") == target_url), None
    )
    if reference_page is None or verification_page is None:
        return {
            "status": "inconclusive",
            "gap_field": gap_field,
            "expected_count": len(expected),
            "found_count": 0,
            "remaining_count": len(expected),
            "reason": "Reference page or target verification page was not captured at the expected URL.",
        }

    reference_quality = reference_page.get("quality") if isinstance(reference_page.get("quality"), dict) else {}
    verification_quality = verification_page.get("quality") if isinstance(verification_page.get("quality"), dict) else {}
    if (
        reference_page.get("access_status") != "captured"
        or verification_page.get("access_status") != "captured"
        or reference_quality.get("level") != "usable"
        or verification_quality.get("level") != "usable"
    ):
        return {
            "status": "inconclusive",
            "gap_field": gap_field,
            "expected_count": len(expected),
            "found_count": 0,
            "remaining_count": len(expected),
            "reason": "Reference or verification page quality is not usable.",
            "verification_quality": verification_quality.get("level"),
        }

    observed = capture._feature_values(verification_page, gap_field)
    found = sorted(set(expected) & observed)
    remaining = sorted(set(expected) - observed)
    if not remaining:
        status = "candidate_resolved"
    elif found:
        status = "partially_resolved"
    else:
        status = "still_missing"
    result = {
        "status": status,
        "gap_field": gap_field,
        "expected_count": len(expected),
        "found_count": len(found),
        "remaining_count": len(remaining),
        "found_features": found,
        "remaining_features": remaining,
        "verification_quality": verification_quality.get("level"),
        "reason": "Automated evidence comparison only; administrator acceptance is still required.",
    }
    if gap_field == "assets":
        expected_component = [item for item in expected if item.startswith("component_context|")]
        found_component = [item for item in found if item.startswith("component_context|")]
        remaining_component = [item for item in remaining if item.startswith("component_context|")]
        result["component_asset_verification"] = {
            "expected_count": len(expected_component),
            "found_count": len(found_component),
            "remaining_count": len(remaining_component),
            "found_evidence": found_component,
            "remaining_evidence": remaining_component,
        }
    return result


def evaluate_page_mapping_resolution(verification_manifest: dict, target_url: str) -> dict:
    """Confirm that a manually mapped target route is reachable and captured with usable quality."""
    records = [
        item for item in (verification_manifest.get("records") or [])
        if isinstance(item, dict) and item.get("source_url")
    ]
    page = next((item for item in records if item.get("source_url") == target_url), None)
    if page is None:
        return {
            "status": "inconclusive",
            "gap_field": "page_mapping",
            "expected_count": 1,
            "found_count": 0,
            "remaining_count": 1,
            "reason": "The manually mapped target URL was not captured.",
        }
    quality = page.get("quality") if isinstance(page.get("quality"), dict) else {}
    if page.get("access_status") != "captured" or quality.get("level") != "usable":
        return {
            "status": "inconclusive",
            "gap_field": "page_mapping",
            "expected_count": 1,
            "found_count": 0,
            "remaining_count": 1,
            "verification_quality": quality.get("level"),
            "reason": "The manually mapped target page is not captured at usable quality.",
        }
    return {
        "status": "candidate_resolved",
        "gap_field": "page_mapping",
        "expected_count": 1,
        "found_count": 1,
        "remaining_count": 0,
        "target_page_title": str(page.get("title") or "")[:180],
        "verification_quality": quality.get("level"),
        "reason": "The manually confirmed target route was captured with usable quality; administrator acceptance is still required.",
    }


def persist_task_verification_result(engine, job, artifact_root: Path, verification_manifest: dict):
    """Compare a deployed task against its reference and target baselines, then persist review evidence."""
    if str(job.get("trigger_type") or "") != "task_verify":
        return 0
    verify_key = str(job.get("job_key") or "")
    if not verify_key.startswith("WSI-V-"):
        return 0
    with engine.connect() as conn:
        tasks = conn.execute(text("""
            SELECT id, task_key, description, status
              FROM zhixu_engineering_task
             WHERE module_id = 'website_intelligence'
               AND status = 'deployed'
               AND description LIKE '%采集任务：%'
             ORDER BY id ASC
        """)).mappings().all()
        sources = conn.execute(text("""
            SELECT id, job_key, manifest_key, worker_id
              FROM zhixu_website_capture_job
             WHERE status = 'succeeded' AND manifest_key IS NOT NULL
        """)).mappings().all()
    source_by_key = {str(item["job_key"]): item for item in sources}
    persisted = 0

    def load_manifest(source_row):
        if str(source_row["worker_id"] or "") == "chrome-extension":
            with engine.connect() as conn:
                page_rows = conn.execute(text("""
                    SELECT source_url, page_title, access_status, metadata_json
                      FROM zhixu_website_capture_page
                     WHERE job_id = :job_id
                     ORDER BY id ASC
                     LIMIT 500
                """), {"job_id": source_row["id"]}).mappings().all()
            records = []
            for page_row in page_rows:
                try:
                    metadata = json.loads(page_row["metadata_json"] or "{}")
                    if not isinstance(metadata, dict):
                        metadata = {}
                except (TypeError, ValueError):
                    metadata = {}
                records.append({
                    "source_url": page_row["source_url"],
                    "title": page_row["page_title"],
                    "access_status": page_row["access_status"],
                    **metadata,
                })
            return {
                "schema_version": 1,
                "source": "zhixu_ai_chrome_extension",
                "page_count": len(records),
                "records": records,
            }
        source_path = (artifact_root / str(source_row["manifest_key"])).resolve()
        if artifact_root.resolve() not in source_path.parents or not source_path.is_file():
            return None
        payload = json.loads(source_path.read_text(encoding="utf-8"))
        if not isinstance(payload, dict) or not isinstance(payload.get("records"), list):
            return None
        return payload

    for task in tasks:
        expected_key = "WSI-V-" + hashlib.sha256(
            str(task["task_key"]).encode("utf-8")
        ).hexdigest()[:16].upper()
        if expected_key != verify_key:
            continue
        if "[WSI复验结果]" in str(task["description"] or ""):
            continue
        description = str(task["description"] or "")
        source_match = re.search(r"采集任务：([A-Z0-9][A-Z0-9._-]{1,39})", description)
        source_row = source_by_key.get(source_match.group(1)) if source_match else None
        if source_row is None:
            continue
        target_match = re.search(r"目标采集任务：([A-Z0-9][A-Z0-9._-]{1,39})", description)
        target_row = source_by_key.get(target_match.group(1)) if target_match else None
        if target_match and target_row is None:
            continue
        baseline_row = target_row or source_row
        source_url_match = re.search(r"来源页面：([^\r\n]+)", description)
        target_url_match = re.search(r"目标页面：([^\r\n]+)", description)
        source_url = source_url_match.group(1).strip() if source_url_match else ""
        target_url = target_url_match.group(1).strip() if target_url_match else ""
        try:
            reference_manifest = load_manifest(source_row)
            baseline_manifest = load_manifest(baseline_row)
            if reference_manifest is None or baseline_manifest is None:
                continue
            if target_row and target_url:
                baseline_page_records = [
                    item for item in (baseline_manifest.get("records") or [])
                    if isinstance(item, dict) and item.get("source_url") == target_url
                ]
                verification_page_records = [
                    item for item in (verification_manifest.get("records") or [])
                    if isinstance(item, dict) and item.get("source_url") == target_url
                ]
                baseline_page_manifest = {**baseline_manifest, "records": baseline_page_records}
                verification_page_manifest = {**verification_manifest, "records": verification_page_records}
                diff = capture.compare_manifests(
                    verification_page_manifest, baseline_page_manifest
                )
            else:
                diff = capture.compare_manifests(verification_manifest, baseline_manifest)
        except (OSError, TypeError, ValueError, KeyError):
            LOG.exception("Could not compare WSI verification %s with task %s",
                          verify_key, task["task_key"])
            continue

        summary = diff.get("summary") if isinstance(diff.get("summary"), dict) else {}
        added = int(summary.get("added", 0) or 0)
        removed = int(summary.get("removed", 0) or 0)
        changed = int(summary.get("changed", 0) or 0)
        unchanged = int(summary.get("unchanged", 0) or 0)
        field_match = re.search(r"差异字段：([a-z_]+)", description)
        expected_match = re.search(r"预期差异：([^\r\n]+)", description)
        gap_field = field_match.group(1).strip() if field_match else ""
        try:
            expected_features = json.loads(expected_match.group(1)) if expected_match else []
        except (TypeError, ValueError):
            expected_features = []
        if not isinstance(expected_features, list):
            expected_features = []

        if target_row and gap_field != "page_mapping":
            gap_resolution = evaluate_feature_gap_resolution(
                reference_manifest, verification_manifest,
                source_url, target_url, gap_field, expected_features,
            )
        elif target_row and gap_field == "page_mapping":
            gap_resolution = evaluate_page_mapping_resolution(
                verification_manifest, target_url
            )
        else:
            gap_resolution = {
                "status": "not_applicable",
                "expected_count": 0,
                "found_count": 0,
                "remaining_count": 0,
                "reason": "Legacy capture task has no cross-site expected-feature mapping.",
            }

        report_dir = (artifact_root / "task-verifications" / str(task["task_key"])).resolve()
        if artifact_root.resolve() not in report_dir.parents:
            continue
        report_dir.mkdir(parents=True, exist_ok=True)
        report_path = report_dir / (verify_key + ".json")
        payload = {
            "schema_version": 2,
            "task_key": str(task["task_key"]),
            "source_job_key": str(source_row["job_key"]),
            "baseline_job_key": str(baseline_row["job_key"]),
            "verification_job_key": verify_key,
            "source_manifest_key": str(source_row["manifest_key"]),
            "baseline_manifest_key": str(baseline_row["manifest_key"]),
            "verification_manifest_key": str(job.get("manifest_key") or ""),
            "source_page_url": source_url,
            "target_page_url": target_url,
            "comparison_scope": "target_page" if target_row and target_url else "full_manifest",
        "summary": {"added": added, "removed": removed, "changed": changed, "unchanged": unchanged},
            "gap_resolution": gap_resolution,
            "review_required": True,
            "automated_acceptance": False,
            "comparison": diff,
        }
        temp_path = report_path.with_suffix(".json.tmp")
        temp_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(temp_path, report_path)
        result_line = (
            "\n[WSI复验结果] 复验任务：" + verify_key
            + "；原始任务：" + str(source_row["job_key"])
            + "；目标基线：" + str(baseline_row["job_key"])
            + f"；新增 {added}、删除 {removed}、变更 {changed}、未变更 {unchanged}"
            + "；差异复验：" + str(gap_resolution.get("status") or "inconclusive")
            + f"（匹配 {int(gap_resolution.get('found_count') or 0)}/{int(gap_resolution.get('expected_count') or 0)}）"
            + "；报告地址：/admin/engineering/tasks/" + str(task["task_key"]) + "/wsi-verification-report/view"
            + "；自动比对仅提供证据，必须由管理员人工验收。"
        )
        with engine.begin() as conn:
            updated = conn.execute(text("""
                UPDATE zhixu_engineering_task
                   SET description = CONCAT(description, :result_line),
                       updated_at = :now
                 WHERE id = :task_id AND status = 'deployed'
                   AND description NOT LIKE '%[WSI复验结果]%'
            """), {
                "result_line": result_line,
                "now": local_now(),
                "task_id": task["id"],
            })
            if updated.rowcount == 1:
                persisted += 1
                LOG.info("Persisted WSI verification evidence for task %s", task["task_key"])
    return persisted



def build_auto_engineering_tasks(job, manifest):
    """Create evidence-backed review tasks after a whole-site capture; never assert unverified feature gaps."""
    records = manifest.get("records") if isinstance(manifest.get("records"), list) else []
    captured = [r for r in records if isinstance(r, dict) and r.get("access_status") == "captured"]
    incomplete = [r for r in records if isinstance(r, dict) and r.get("access_status") != "captured"]
    archetypes, modules, layouts, asset_types = {}, {}, {}, {}
    for record in captured:
        for item in record.get("page_archetypes") or []:
            label = str(item.get("label") or item.get("name") or "").strip() if isinstance(item, dict) else str(item).strip()
            if label:
                archetypes[label] = archetypes.get(label, 0) + 1
        for item in record.get("content_modules") or []:
            label = str(item).strip()
            if label:
                modules[label] = modules.get(label, 0) + 1
        signature = str(record.get("layout_signature") or record.get("template_group") or "").strip()
        if signature:
            layouts[signature] = layouts.get(signature, 0) + 1
        for item in record.get("asset_metadata") or []:
            if isinstance(item, dict):
                kind = str(item.get("asset_type") or "other")[:40]
                asset_types[kind] = asset_types.get(kind, 0) + 1
    discovery = manifest.get("discovery_summary") if isinstance(manifest.get("discovery_summary"), dict) else {}
    frontier = discovery.get("frontier_audit") if isinstance(discovery.get("frontier_audit"), dict) else {}
    rejected = frontier.get("rejected") if isinstance(frontier.get("rejected"), dict) else {}
    resume = manifest.get("resume_summary") if isinstance(manifest.get("resume_summary"), dict) else {}
    origin = str(job.get("target_origin") or "")[:250]
    start_url = capture.redact_route_url(str(job.get("start_url") or ""))[:1000]
    job_key = str(job.get("job_key") or "")
    digest = hashlib.sha256(job_key.encode("utf-8")).hexdigest()[:20].upper()
    page_lines = []
    for record in captured[:60]:
        url = capture.redact_route_url(str(record.get("source_url") or ""))[:1000]
        title = capture.redact_text(str(record.get("title") or ""))[:120]
        if url:
            page_lines.append((title + " | " + url).strip(" |"))
    def top_counts(values, limit=16):
        return "、".join("%s(%s)" % (key, values[key]) for key in sorted(values, key=lambda x: (-values[x], x))[:limit]) or "未识别"
    summary = {
        "discovered_pages": len(records),
        "usable_pages": len(captured),
        "incomplete_pages": len(incomplete),
        "page_archetypes": top_counts(archetypes),
        "content_modules": top_counts(modules),
        "layout_groups": len(layouts),
        "asset_types": top_counts(asset_types),
        "frontier_candidates": int(frontier.get("candidate_count") or 0),
        "frontier_queued": int(resume.get("remaining_queue_at_manifest") or 0),
        "frontier_queued_total": int(frontier.get("queued_count") or 0),
        "page_limit_rejected": int(rejected.get("page_limit") or 0),
        "depth_limit_rejected": int(rejected.get("depth_limit") or 0),
    }
    tasks = [{
        "task_key": "WSI-SITE-" + digest,
        "title": ("全站页面结构与视觉映射审核：" + (origin or start_url))[:180],
        "priority": "P2",
        "description": "\n".join([
            "来源：网站智能采集中心自动生成",
            "采集任务：" + job_key,
            "网站源：" + origin,
            "入口页面：" + start_url,
            "采集摘要：" + json.dumps(summary, ensure_ascii=False),
            "识别页面类型：" + summary["page_archetypes"],
            "识别内容模块：" + summary["content_modules"],
            "页面清单（最多展示 60 页）：" + ("\n".join(page_lines) or "无可用页面"),
            "审核原则：本任务仅表示需要完成页面映射和差异审核；不得将参考站点存在的功能直接认定为知序 AI 缺失。必须关联知序 AI 目标页面并提供差异证据后，才能拆分实际开发任务。",
        ])[:8000],
        "acceptance_criteria": "\n".join([
            "- 核对采集覆盖率、页面层级、未访问页面和发现边界",
            "- 为每个已采集页面建立知序 AI 目标页面映射，无法映射的标记待确认",
            "- 比对布局、版式、字体、颜色、间距、导航、控件及弹窗状态",
            "- 核对图片、图标、字体、背景和其他资源清单及其组件归属",
            "- 仅将有证据证明的真实差异拆分为独立研发任务",
            "- 人工审核后再进入开发，不自动修改或验收代码",
        ]),
    }]
    if incomplete or summary["page_limit_rejected"] or summary["depth_limit_rejected"] or summary["frontier_queued"]:
        tasks.append({
            "task_key": "WSI-COVER-" + digest,
            "title": ("全站采集覆盖率与未完成页面复核：" + (origin or start_url))[:180],
            "priority": "P1" if incomplete else "P2",
            "description": "\n".join([
                "来源：网站智能采集中心自动生成",
                "采集任务：" + job_key,
                "覆盖摘要：" + json.dumps(summary, ensure_ascii=False),
                "未完成页面：" + "\n".join(
                    capture.redact_route_url(str(r.get("source_url") or ""))[:1000]
                    + " [" + str(r.get("access_status") or "unknown")[:40] + "]"
                    for r in incomplete[:40]
                ),
                "注意：不得绕过 robots.txt、登录、验证码、访问限制或管理员授权路径。",
            ])[:8000],
            "acceptance_criteria": "\n".join([
                "- 检查未完成页面的访问状态和采集质量原因",
                "- 核对页面数量上限、发现深度和剩余发现队列",
                "- 需要登录的页面转交授权浏览器会话采集",
                "- 仅在管理员明确授权后调整路径范围或安排续采",
                "- 更新全站采集覆盖率报告并保留失败原因",
            ]),
        })
    return tasks


def persist_auto_engineering_tasks(engine, job, manifest):
    """Persist backend-generated WSI review tasks in MySQL, idempotently."""
    tasks = build_auto_engineering_tasks(job, manifest)
    now = local_now()
    created = 0
    with engine.begin() as conn:
        for task in tasks:
            result = conn.execute(text("""
                INSERT IGNORE INTO zhixu_engineering_task
                    (task_key, title, description, module_id, priority, status,
                     acceptance_criteria, evidence_url, created_by, updated_by,
                     created_at, updated_at)
                VALUES
                    (:task_key, :title, :description, 'website_intelligence',
                     :priority, 'proposed', :acceptance_criteria, :evidence_url,
                     :created_by, :updated_by, :now, :now)
            """), {
                **task,
                "evidence_url": "/admin/website-intelligence/jobs/%s/results" % int(job["id"]),
                "created_by": int(job["created_by_id"]),
                "updated_by": int(job["created_by_id"]),
                "now": now,
            })
            created += max(0, int(result.rowcount or 0))
    return created



def prepare_frontier_continuation(job, checkpoint_payload):
    """Create a clean, bounded checkpoint batch from the remaining authorized frontier."""
    if not isinstance(checkpoint_payload, dict):
        return None
    scope = checkpoint_payload.get("scope")
    queue = checkpoint_payload.get("queue")
    if not isinstance(scope, dict) or not isinstance(queue, list) or not queue:
        return None
    raw_origins = scope.get("allowed_origins")
    raw_prefixes = scope.get("path_prefixes")
    if (
        not isinstance(raw_origins, list) or not raw_origins
        or not isinstance(raw_prefixes, list)
    ):
        return None
    allowed_origins = {str(value) for value in raw_origins if isinstance(value, str)}
    path_prefixes = tuple(str(value) for value in raw_prefixes if isinstance(value, str))
    if not allowed_origins or not path_prefixes:
        return None
    if len(queue) > 100:
        queue = queue[:100]
    safe_queue = []
    seen = set()
    for item in queue:
        if not isinstance(item, (list, tuple)) or len(item) != 3:
            continue
        url, depth, parent = item
        if not isinstance(url, str) or len(url) > 2048:
            continue
        try:
            depth = int(depth)
        except (TypeError, ValueError, OverflowError):
            continue
        if depth < 0 or depth > 5 or url in seen:
            continue
        if not capture.allowed_url(url, allowed_origins, path_prefixes):
            continue
        if parent is not None and (
            not isinstance(parent, str) or len(parent) > 2048
            or (parent and not capture.allowed_url(parent, allowed_origins, path_prefixes))
        ):
            continue
        safe_queue.append([url, depth, parent or ""])
        seen.add(url)
    if not safe_queue:
        return None
    return {
        "schema_version": 1,
        "scope": scope,
        "queue": safe_queue,
        "visited": [],
        "queued": [item[0] for item in safe_queue],
        "records": [],
        "frontier_audit": capture._normalize_frontier_audit(
            checkpoint_payload.get("frontier_audit")
        ),
        "saved_at": datetime.now(timezone.utc).isoformat(),
    }


def schedule_frontier_continuation(engine, job, artifact_root: Path):
    """Queue one idempotent continuation job for the remaining frontier, within the same authorization."""
    source_key = str(job.get("job_key") or "")
    match = re.match(r"^WSI-C-([A-F0-9]{10})-", source_key)
    root_digest = match.group(1) if match else hashlib.sha256(source_key.encode("utf-8")).hexdigest()[:10].upper()
    root = Path(artifact_root).resolve()
    checkpoint_path = (root / source_key / "checkpoint.json").resolve()
    if root not in checkpoint_path.parents or not checkpoint_path.is_file():
        return None
    try:
        if checkpoint_path.stat().st_size > 100 * 1024 * 1024:
            return None
        payload = json.loads(checkpoint_path.read_text(encoding="utf-8"))
    except (OSError, TypeError, ValueError, json.JSONDecodeError):
        LOG.warning("Cannot read continuation checkpoint for %s", source_key)
        return None
    continuation = prepare_frontier_continuation(job, payload)
    if continuation is None:
        return None
    queue_digest = hashlib.sha256(
        json.dumps(continuation["queue"], ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    ).hexdigest()[:8].upper()
    continuation_key = "WSI-C-%s-%08X-%s" % (
        root_digest, int(job["id"]), queue_digest
    )
    now = local_now()
    continuation_dir = (root / continuation_key).resolve()
    if root not in continuation_dir.parents:
        raise ValueError("continuation_artifact_path_outside_root")
    checkpoint_out = continuation_dir / "checkpoint.json"
    with engine.begin() as conn:
        target = conn.execute(text("""
            SELECT id, is_active, authorization_expires_at
              FROM zhixu_website_capture_target
             WHERE id = :target_id
             FOR UPDATE
        """), {"target_id": int(job["target_id"])}).mappings().first()
        if (
            target is None or not target["is_active"]
            or (target["authorization_expires_at"] and target["authorization_expires_at"] < now)
        ):
            return None
        existing = conn.execute(text("""
            SELECT id FROM zhixu_website_capture_job WHERE job_key = :job_key
        """), {"job_key": continuation_key}).first()
        if existing:
            return continuation_key
        chain_count = conn.execute(text("""
            SELECT COUNT(*) FROM zhixu_website_capture_job
             WHERE job_key LIKE :prefix
        """), {"prefix": "WSI-C-%s-%%" % root_digest}).scalar() or 0
        if int(chain_count) >= 20:
            LOG.warning("Continuation cap reached for %s; remaining pages require admin review", root_digest)
            return None
        continuation_dir.mkdir(parents=True, exist_ok=True)
        temporary = checkpoint_out.with_name("checkpoint.json.tmp")
        temporary.write_text(
            json.dumps(continuation, ensure_ascii=False, separators=(",", ":")),
            encoding="utf-8",
        )
        temporary.replace(checkpoint_out)
        conn.execute(text("""
            INSERT INTO zhixu_website_capture_job (
                job_key, target_id, created_by_id, start_url, path_prefixes_json,
                max_pages, max_depth, probe_interactions, screenshots_enabled,
                demo_data_confirmed, capture_modules_json, trigger_type, status,
                progress_total, progress_completed, attempt_count, created_at, updated_at
            ) VALUES (
                :job_key, :target_id, :created_by_id, :start_url, :path_prefixes_json,
                :max_pages, :max_depth, :probe_interactions, :screenshots_enabled,
                :demo_data_confirmed, :capture_modules_json, 'continuation', 'queued',
                :max_pages, 0, 0, :now, :now
            )
        """), {
            "job_key": continuation_key,
            "target_id": int(job["target_id"]),
            "created_by_id": int(job["created_by_id"]),
            "start_url": str(job["start_url"]),
            "path_prefixes_json": json.dumps(
                _json_object(job["job_path_prefixes_json"], "job_path_prefixes")
                if isinstance(job.get("job_path_prefixes_json"), str)
                else job["job_path_prefixes_json"], ensure_ascii=False
            ),
            "max_pages": min(100, max(1, int(job["max_pages"]))),
            "max_depth": min(5, max(0, int(job["max_depth"]))),
            "probe_interactions": bool(job.get("probe_interactions")),
            "screenshots_enabled": bool(job.get("screenshots_enabled")),
            "demo_data_confirmed": bool(job.get("demo_data_confirmed")),
            "capture_modules_json": (
                job.get("capture_modules_json") if isinstance(job.get("capture_modules_json"), str)
                else json.dumps(job.get("capture_modules_json") or ["auto"], ensure_ascii=False)
            ),
            "now": now,
        })
    LOG.info("Queued authorized continuation %s for %s (%s pending URL(s))",
             continuation_key, source_key, len(continuation["queue"]))
    return continuation_key


def persist_capture_artifacts(attempt_dir: Path, job: dict, manifest: dict) -> dict:
    """Write the normalized manifest and report from the exact records ingested into MySQL."""
    for record in manifest.get("records") or []:
        if isinstance(record, dict):
            _normalize_capture_record_status(record)
    manifest["capture_report_file"] = "capture_report.json"
    report = build_capture_report(job, manifest)
    (attempt_dir / "capture_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (attempt_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return report


def run_job(engine, job, worker_id, artifact_root: Path):
    job_key = str(job.get("job_key") or "")
    if not job_key.startswith("WSI-") or not job_key.replace("WSI-", "").isalnum():
        raise ValueError("invalid_job_key")
    if bool(job.get("screenshots_enabled")) and not bool(job.get("demo_data_confirmed")):
        raise ValueError("screenshot_consent_required")

    target_origin = normalize_origin(job["target_origin"])
    target_host = urlsplit(target_origin).hostname
    target_prefixes = normalize_path_prefixes(
        _json_object(job["target_path_prefixes_json"], "target_path_prefixes")
        if isinstance(job["target_path_prefixes_json"], str)
        else job["target_path_prefixes_json"]
    )
    job_prefixes = normalize_path_prefixes(
        _json_object(job["job_path_prefixes_json"], "job_path_prefixes")
        if isinstance(job["job_path_prefixes_json"], str)
        else job["job_path_prefixes_json"]
    )
    prefixes = intersect_path_prefixes(job_prefixes, target_prefixes)
    start_url = normalize_capture_url(job["start_url"], target_origin, prefixes)
    max_pages, max_depth = validate_job_limits(job["max_pages"], job["max_depth"])
    pinned_ip = resolve_public_ipv4(target_host)
    resource_scopes = load_authorized_resource_scopes(engine, target_origin)

    attempt_dir = (artifact_root / job_key / ("attempt-%s" % int(job["attempt_count"]))).resolve()
    if artifact_root.resolve() not in attempt_dir.parents:
        raise ValueError("artifact_path_outside_root")
    attempt_dir.mkdir(parents=True, exist_ok=True)

    cancel_event = threading.Event()
    stop_heartbeat = threading.Event()
    state = {"reason": ""}
    heartbeat = threading.Thread(
        target=heartbeat_loop,
        args=(engine, job, worker_id, stop_heartbeat, cancel_event, state),
        daemon=True,
        name="wsi-heartbeat-" + str(job["id"]),
    )
    heartbeat.start()

    def progress_callback(completed, current_url):
        if not update_progress(engine, job["id"], worker_id, completed, current_url):
            state["reason"] = "lease_lost"
            cancel_event.set()

    def cancel_check():
        if SHUTDOWN_EVENT.is_set() and not cancel_event.is_set():
            state["reason"] = "worker_shutdown"
            cancel_event.set()
        return cancel_event.is_set()

    args = SimpleNamespace(
        start_url=start_url,
        allow_origin=[target_origin],
        path_prefix=list(prefixes),
        resource_scopes=resource_scopes,
        output=str(attempt_dir),
        resume_state_path=str((artifact_root / job_key / "checkpoint.json").resolve()),
        max_pages=max_pages,
        max_depth=max_depth,
        width=1440,
        height=1000,
        timeout_ms=20000,
        settle_ms=1800,
        user_agent="ZhixuWebsiteIntelligence/2.0 (authorized inventory; contact administrator)",
        headed=False,
        wait_for_manual_login=False,
        probe_interactions=bool(job["probe_interactions"]),
        max_interactions=8,
        interaction_settle_ms=250,
        max_scroll_steps=8,
        scroll_step_delay_ms=100,
        demo_data_confirmed=bool(job["screenshots_enabled"]),
        capture_modules=_json_object(job.get("capture_modules_json"), "capture_modules") if isinstance(job.get("capture_modules_json"), str) else (job.get("capture_modules_json") or ["auto"]),
        compare_to=None,
        target_manifest=None,
        mapping_file=None,
        resolved_host_host=target_host,
        resolved_host_ip=pinned_ip,
        progress_callback=progress_callback,
        cancel_check=cancel_check,
    )
    try:
        manifest = asyncio.run(capture.collect(args))
        if cancel_event.is_set():
            reason = state.get("reason") or "cancelled"
            if reason == "worker_shutdown":
                release_job_for_shutdown(engine, job, worker_id)
            elif reason != "lease_lost":
                _finalize(
                    engine, job, worker_id, "cancelled",
                    error_code=reason,
                    error_summary="任务已停止；授权撤销、授权过期或管理员取消。",
                )
            return
        manifest_path = attempt_dir / "manifest.json"
        if not manifest_path.is_file():
            raise RuntimeError("manifest_not_created")
        _attach_previous_version_diff(engine, job, artifact_root, attempt_dir, manifest)
        manifest_key, usable_count, incomplete_count = ingest_manifest(
            engine, job, worker_id, attempt_dir, manifest
        )
        # Ingestion applies the authoritative quality gate and mutates access_status.
        # Persist artifacts only after that normalization so report, manifest and DB agree.
        persist_capture_artifacts(attempt_dir, job, manifest)
        engineering_tasks_created = 0
        if str(job.get("trigger_type") or "") not in ("monitor", "task_verify"):
            engineering_tasks_created = persist_auto_engineering_tasks(engine, job, manifest)
            LOG.info("Created %s backend engineering review task(s) for %s",
                     engineering_tasks_created, job_key)
        processed_count = len(manifest.get("records") or [])
        continuation_key = None
        if usable_count > 0 and str(job.get("trigger_type") or "") not in ("monitor", "task_verify"):
            continuation_key = schedule_frontier_continuation(engine, job, artifact_root)
        job["manifest_key"] = manifest_key
        if str(job.get("trigger_type") or "") == "task_verify":
            persist_task_verification_result(engine, job, artifact_root, manifest)
        if usable_count <= 0:
            failure_summary = summarize_capture_diagnostics(manifest.get("records") or [])
            record_monitor_result(engine, job, error_summary=failure_summary)
            _finalize(
                engine, job, worker_id, "failed",
                manifest_key=manifest_key,
                progress_completed=processed_count,
                error_code=classify_capture_failure(manifest.get("records") or []),
                error_summary=failure_summary,
            )
            return
        partial = incomplete_count > 0
        record_monitor_result(engine, job, manifest)
        _finalize(
            engine, job, worker_id, "succeeded",
            manifest_key=manifest_key,
            progress_completed=processed_count,
            error_code="partial_capture_quality" if partial else None,
            error_summary="；".join(filter(None, [
                (f"有 {incomplete_count} 个页面未达到结构质量标准，其余 {usable_count} 个页面有效。" if partial else ""),
                ("剩余发现队列已自动安排续采任务：" + continuation_key if continuation_key else ""),
            ])),
        )
        LOG.info(
            "Completed %s: %s usable page(s), %s incomplete page(s)",
            job_key, usable_count, incomplete_count,
        )
    except Exception as exc:
        reason = state.get("reason") or ""
        if cancel_event.is_set():
            if reason == "worker_shutdown":
                release_job_for_shutdown(engine, job, worker_id)
            elif reason != "lease_lost":
                _finalize(
                    engine, job, worker_id, "cancelled",
                    error_code=reason or "cancelled",
                    error_summary="任务已停止；授权撤销、授权过期或管理员取消。",
                )
            return
        error_code = type(exc).__name__.lower()[:64]
        LOG.exception("Capture failed for %s (%s)", job_key, error_code)
        _schedule_retry(engine, job, worker_id, error_code)
    finally:
        stop_heartbeat.set()
        heartbeat.join(timeout=3)


def worker_loop(engine, *, poll_seconds=5, once=False, worker_id=None):
    worker_id = worker_id or (os.environ.get("WSI_WORKER_ID") or
                              "wsi-" + uuid.uuid4().hex[:24])
    artifact_root = Path(os.environ.get("WSI_ARTIFACT_DIR", "/data/wsi")).resolve()
    artifact_root.mkdir(parents=True, exist_ok=True)
    LOG.info("Website Intelligence worker started: %s", worker_id)
    while not SHUTDOWN_EVENT.is_set():
        try:
            scheduled = schedule_due_monitor_jobs(engine, limit=2)
            if scheduled:
                LOG.info("Scheduled %s periodic website monitor job(s)", len(scheduled))
        except Exception:
            LOG.exception("Could not schedule due website monitoring jobs")
        job = claim_next_job(engine, worker_id)
        if job is None:
            if once:
                return
            if SHUTDOWN_EVENT.wait(max(1, poll_seconds)):
                return
            continue
        try:
            run_job(engine, job, worker_id, artifact_root)
        except Exception as exc:
            LOG.exception("Could not start capture job %s (%s)", job.get("job_key"), type(exc).__name__)
            _schedule_retry(engine, job, worker_id, type(exc).__name__.lower())
        if once:
            return


def healthcheck():
    engine = create_database_engine()
    try:
        with engine.connect() as conn:
            version = str(conn.execute(text("SELECT VERSION()")).scalar_one())
            if "mariadb" in version.lower() or not version.startswith("8."):
                raise RuntimeError("mysql_8_required")
            conn.execute(text("SELECT id FROM zhixu_website_capture_job LIMIT 0"))
            conn.execute(text("SELECT id FROM zhixu_website_capture_target LIMIT 0"))
            conn.execute(text("SELECT id FROM zhixu_website_capture_page LIMIT 0"))
            conn.execute(text(
                "SELECT monitor_enabled, monitor_interval_hours, monitor_next_at, "
                "monitor_last_at, monitor_last_job_id, monitor_last_change_detected, "
                "monitor_last_change_summary FROM zhixu_website_capture_target LIMIT 0"
            ))
            conn.execute(text("SELECT trigger_type FROM zhixu_website_capture_job LIMIT 0"))
    finally:
        engine.dispose()


def main():
    parser = argparse.ArgumentParser(description="Zhixu AI Website Intelligence MySQL worker")
    parser.add_argument("--once", action="store_true", help="claim at most one job then exit")
    parser.add_argument("--healthcheck", action="store_true", help="verify MySQL 8 and capture schema")
    parser.add_argument(
        "--poll-seconds", type=float,
        default=float(os.environ.get("WSI_WORKER_POLL_SECONDS", "5")),
    )
    args = parser.parse_args()
    logging.basicConfig(
        level=os.environ.get("WSI_LOG_LEVEL", "INFO").upper(),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    if args.healthcheck:
        healthcheck()
        return
    engine = create_database_engine()
    stopping = threading.Event()

    def stop(_signum, _frame):
        stopping.set()
        SHUTDOWN_EVENT.set()

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    if args.once:
        worker_loop(engine, poll_seconds=args.poll_seconds, once=True)
        engine.dispose()
        return
    try:
        max_workers = max(1, min(4, int(os.environ.get("WSI_MAX_CONCURRENT_JOBS", "1"))))
    except (TypeError, ValueError):
        max_workers = 1
    base_worker_id = os.environ.get("WSI_WORKER_ID") or "wsi-" + uuid.uuid4().hex[:16]
    LOG.info("Website Intelligence worker pool starting: concurrency=%s", max_workers)
    try:
        with ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="wsi-worker") as pool:
            futures = [
                pool.submit(
                    worker_loop, engine, poll_seconds=args.poll_seconds, once=False,
                    worker_id=base_worker_id + "-" + str(index + 1),
                )
                for index in range(max_workers)
            ]
            for future in futures:
                future.result()
    finally:
        SHUTDOWN_EVENT.set()
        engine.dispose()


if __name__ == "__main__":
    main()
