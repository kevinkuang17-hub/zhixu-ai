"""Validation helpers for the administrator-only Website Intelligence Center."""
from __future__ import annotations

import ipaddress
import re
from urllib.parse import parse_qsl, urlencode, unquote, urlsplit, urlunsplit


SENSITIVE_QUERY_KEY = re.compile(
    r"(password|passwd|token|secret|authorization|cookie|session|email|phone|user|uid|child|"
    r"student|parent|teacher|guardian|csrf|credential|account|user_id|(?:^id$|_id$))",
    re.I,
)
MAX_URL_LENGTH = 2048
PATH_RECORD_ID = re.compile(r"/(?:\d{3,}|[0-9a-f]{8}-[0-9a-f-]{27,})(?=/|$)", re.I)


def _public_host(host: str) -> bool:
    host = (host or "").strip().lower().rstrip(".")
    if not host or host in {"localhost", "localhost.localdomain"}:
        return False
    if host.endswith((".localhost", ".local", ".internal", ".test", ".invalid", ".example")):
        return False
    try:
        ipaddress.ip_address(host)
        return False
    except ValueError:
        labels = host.split(".")
        if len(labels) < 2 or len(host) > 253:
            return False
        return all(
            1 <= len(label) <= 63
            and re.fullmatch(r"[a-z0-9](?:[a-z0-9-]*[a-z0-9])?", label)
            for label in labels
        )


def normalize_origin(value: str) -> str:
    """Accept only an HTTPS origin on the public Internet, never an arbitrary URL."""
    if not isinstance(value, str) or not value.strip() or len(value) > 512:
        raise ValueError("invalid_origin")
    parsed = urlsplit(value.strip())
    try:
        port = parsed.port
    except ValueError as exc:
        raise ValueError("invalid_origin_port") from exc
    if (
        parsed.scheme.lower() != "https"
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.path not in ("", "/")
        or parsed.query
        or parsed.fragment
        or port not in (None, 443)
        or not _public_host(parsed.hostname)
    ):
        raise ValueError("origin_must_be_public_https_origin")
    return "https://" + parsed.hostname.lower().rstrip(".")


def normalize_path_prefixes(values) -> tuple[str, ...]:
    if not isinstance(values, (list, tuple)) or not 1 <= len(values) <= 20:
        raise ValueError("invalid_path_prefixes")
    result = []
    for raw in values:
        if not isinstance(raw, str):
            raise ValueError("invalid_path_prefix")
        value = raw.strip()
        if (
            not value
            or len(value) > 255
            or not value.startswith("/")
            or "?" in value
            or "#" in value
            or "\\" in value
        ):
            raise ValueError("invalid_path_prefix")
        decoded = unquote(value)
        if any(part in (".", "..") for part in decoded.split("/")):
            raise ValueError("path_traversal_not_allowed")
        if PATH_RECORD_ID.search(decoded):
            raise ValueError("record_id_path_not_allowed")
        normalized = value.rstrip("/") or "/"
        if normalized not in result:
            result.append(normalized)
    return tuple(result)


def path_is_allowed(path: str, prefixes) -> bool:
    path = path or "/"
    for prefix in prefixes:
        if prefix == "/" or path == prefix or path.startswith(prefix.rstrip("/") + "/"):
            return True
    return False


def normalize_capture_url(value: str, allowed_origin: str, prefixes) -> str:
    """Normalize an in-scope URL and strip fragments and sensitive query parameters."""
    if not isinstance(value, str) or not value.strip() or len(value) > MAX_URL_LENGTH:
        raise ValueError("invalid_start_url")
    parsed = urlsplit(value.strip())
    try:
        port = parsed.port
    except ValueError as exc:
        raise ValueError("invalid_start_url_port") from exc
    if (
        parsed.scheme.lower() != "https"
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or port not in (None, 443)
    ):
        raise ValueError("start_url_must_be_https")
    candidate_origin = normalize_origin("https://" + parsed.hostname)
    if candidate_origin != normalize_origin(allowed_origin):
        raise ValueError("start_url_origin_not_allowlisted")
    decoded = unquote(parsed.path or "/")
    if "\\" in decoded or any(part in (".", "..") for part in decoded.split("/")):
        raise ValueError("unsafe_start_url_path")
    if PATH_RECORD_ID.search(decoded):
        raise ValueError("record_id_path_not_allowed")
    if not path_is_allowed(parsed.path or "/", prefixes):
        raise ValueError("start_url_path_not_allowlisted")
    safe_query = [
        (key, item) for key, item in parse_qsl(parsed.query, keep_blank_values=True)
        if not SENSITIVE_QUERY_KEY.search(key)
    ]
    return urlunsplit((
        "https", parsed.hostname.lower(), parsed.path or "/",
        urlencode(safe_query, doseq=True), ""
    ))


def validate_job_limits(max_pages, max_depth) -> tuple[int, int]:
    try:
        pages, depth = int(max_pages), int(max_depth)
    except (TypeError, ValueError) as exc:
        raise ValueError("invalid_job_limits") from exc
    if not 1 <= pages <= 100 or not 0 <= depth <= 5:
        raise ValueError("job_limits_out_of_range")
    return pages, depth
