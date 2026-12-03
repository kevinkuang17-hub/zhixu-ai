"""Authorized, read-only reference-site structure and visual inventory collector.

This tool does not bypass authentication, CAPTCHAs, robots directives, paywalls,
or access controls. It captures only pages on explicitly allow-listed origins.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlparse, urldefrag
from urllib.robotparser import RobotFileParser

MAX_URL_LENGTH = 2048
SENSITIVE_KEY = re.compile(r"(password|passwd|token|secret|authorization|cookie|session|email|phone|student|parent|teacher)", re.I)


def normalize_url(url: str) -> str:
    if not isinstance(url, str) or len(url) > MAX_URL_LENGTH:
        raise ValueError("URL is empty or too long")
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError("Only absolute HTTP(S) URLs are permitted")
    if parsed.username or parsed.password:
        raise ValueError("Credentials in URLs are not permitted")
    return urldefrag(url)[0]


def origin(url: str) -> str:
    p = urlparse(url)
    return f"{p.scheme}://{p.netloc}".lower()


def allowed_url(url: str, allowed_origins: set[str], path_prefixes: tuple[str, ...]) -> bool:
    try:
        clean = normalize_url(url)
    except ValueError:
        return False
    if origin(clean) not in allowed_origins:
        return False
    path = urlparse(clean).path or "/"
    return not path_prefixes or any(path == prefix or path.startswith(prefix.rstrip("/") + "/") for prefix in path_prefixes)


def safe_filename(url: str) -> str:
    parsed = urlparse(url)
    raw = (parsed.path.strip("/").replace("/", "__") or "index")
    raw = re.sub(r"[^a-zA-Z0-9_.-]+", "_", raw)[:90]
    suffix = str(abs(hash(url)) % 0xFFFFFFFF)
    return f"{raw}-{suffix}"


def redact_metadata(value):
    """Drop likely personal/sensitive fields from extracted metadata."""
    if isinstance(value, dict):
        return {k: redact_metadata(v) for k, v in value.items()
                if not SENSITIVE_KEY.search(str(k))}
    if isinstance(value, list):
        return [redact_metadata(v) for v in value]
    if isinstance(value, str):
        return value[:500]
    return value


async def collect(args):
    try:
        from playwright.async_api import async_playwright
    except ImportError as exc:
        raise RuntimeError("Install optional dependencies: pip install -r requirements-reference-capture.txt") from exc

    start = normalize_url(args.start_url)
    allow = {origin(normalize_url(u)) for u in args.allow_origin}
    allow.add(origin(start))
    if origin(start) not in allow:
        raise ValueError("Start URL origin is not allow-listed")
    out = Path(args.output).resolve()
    out.mkdir(parents=True, exist_ok=True)
    robots_cache = {}

    async def robots_permits(url):
        base = origin(url)
        if base not in robots_cache:
            parser = RobotFileParser()
            parser.set_url(base + "/robots.txt")
            try:
                parser.read()
                robots_cache[base] = parser
            except Exception:
                # Fail closed when robots policy cannot be read.
                robots_cache[base] = None
        parser = robots_cache[base]
        return bool(parser and parser.can_fetch(args.user_agent, url))

    queue = [(start, 0)]
    visited = set()
    records = []
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            viewport={"width": args.width, "height": args.height},
            user_agent=args.user_agent,
            accept_downloads=False,
        )
        page = await context.new_page()
        # Do not load third-party origins. This is a read-only inventory, not an asset mirror.
        async def route_guard(route):
            request_url = route.request.url
            if request_url.startswith(("data:", "blob:")):
                await route.continue_()
                return
            if not allowed_url(request_url, allow, tuple(args.path_prefix)):
                await route.abort()
                return
            await route.continue_()
        await page.route("**/*", route_guard)

        while queue and len(visited) < args.max_pages:
            url, depth = queue.pop(0)
            if url in visited or not allowed_url(url, allow, tuple(args.path_prefix)):
                continue
            visited.add(url)
            if not await robots_permits(url):
                records.append({"source_url": url, "access_status": "robots_disallowed"})
                continue
            try:
                response = await page.goto(url, wait_until="domcontentloaded", timeout=args.timeout_ms)
                if response is None or response.status >= 400:
                    records.append({"source_url": url, "access_status": "http_error",
                                    "http_status": response.status if response else None})
                    continue
                await page.wait_for_timeout(min(args.settle_ms, 3000))
                # Visible structure only; avoid reading input values or page storage.
                observed = await page.evaluate("""() => {
                  const visible = el => !!(el.getClientRects().length && getComputedStyle(el).visibility !== 'hidden');
                  const text = el => (el.innerText || '').trim().slice(0, 300);
                  const sections = [...document.querySelectorAll('header,nav,main,aside,footer,section,article,[role=dialog]')]
                    .filter(visible).slice(0, 100).map(el => ({
                      tag: el.tagName.toLowerCase(), role: el.getAttribute('role'),
                      heading: text(el.querySelector('h1,h2,h3,[role=heading]')),
                      text: text(el), class_hint: String(el.className || '').slice(0,120)
                    }));
                  const links = [...document.querySelectorAll('a[href]')].filter(visible).map(a => ({
                    href: a.href, label: text(a).slice(0,120)
                  })).slice(0, 300);
                  const controls = [...document.querySelectorAll('button,[role=button],input,select,textarea,[role=tab]')]
                    .filter(visible).slice(0, 200).map(el => ({
                      tag: el.tagName.toLowerCase(), role: el.getAttribute('role'),
                      label: (el.getAttribute('aria-label') || el.innerText || el.getAttribute('placeholder') || '').trim().slice(0,100),
                      type: el.getAttribute('type')
                    }));
                  const root = document.documentElement;
                  const style = getComputedStyle(document.body);
                  const tokens = {
                    body_font: style.fontFamily, body_size: style.fontSize,
                    body_color: style.color, body_background: style.backgroundColor,
                    root_background: getComputedStyle(root).backgroundColor
                  };
                  const assets = performance.getEntriesByType('resource').filter(x => /\\.(png|jpe?g|webp|gif|svg|mp4|webm)(\\?|$)/i.test(x.name))
                    .slice(0,500).map(x => ({url:x.name, kind:x.initiatorType, duration_ms:Math.round(x.duration)}));
                  return {title:document.title, sections, links, controls, design_tokens:tokens, asset_metadata:assets,
                    viewport:{width:innerWidth,height:innerHeight}, document_height:root.scrollHeight};
                }""")
                observed["links"] = [x for x in observed["links"]
                                     if allowed_url(x["href"], allow, tuple(args.path_prefix))]
                observed["asset_metadata"] = [
                    x for x in observed["asset_metadata"]
                    if allowed_url(x["url"], allow, tuple(args.path_prefix))
                ]
                observed = redact_metadata(observed)
                observed.update({
                    "source_url": url,
                    "captured_at": datetime.now(timezone.utc).isoformat(),
                    "access_status": "captured",
                    "capture_scope": "visible_dom_and_resource_metadata_only",
                })
                name = safe_filename(url)
                await page.screenshot(path=str(out / f"{name}.png"), full_page=True,
                                      animations="disabled", timeout=args.timeout_ms)
                observed["screenshot_reference"] = f"{name}.png"
                (out / f"{name}.json").write_text(
                    json.dumps(observed, ensure_ascii=False, indent=2), encoding="utf-8"
                )
                records.append(observed)
                if depth < args.max_depth:
                    for link in observed["links"]:
                        target = normalize_url(link["href"])
                        if target not in visited:
                            queue.append((target, depth + 1))
            except Exception as exc:  # keep the inventory moving; record failure without secrets
                records.append({"source_url": url, "access_status": "capture_failed",
                                "failure_type": type(exc).__name__})
        await context.close()
        await browser.close()

    manifest = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "start_url": start,
        "allowed_origins": sorted(allow),
        "page_count": len(records),
        "records": records,
        "notes": [
            "This inventory is not a source-code or asset download.",
            "Only visible page structure and allow-listed resource metadata were recorded.",
            "Inaccessible, robots-disallowed, and unvisited pages are not represented as captured.",
            "Review rights and permissions before using any third-party visual assets.",
        ],
    }
    (out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest


def main():
    parser = argparse.ArgumentParser(description="Capture authorized reference-site page inventory")
    parser.add_argument("--start-url", required=True)
    parser.add_argument("--allow-origin", action="append", default=[],
                        help="Allowed origin, e.g. https://example.com (repeatable)")
    parser.add_argument("--path-prefix", action="append", default=[],
                        help="Optional allowed URL path prefix (repeatable)")
    parser.add_argument("--output", default="reference-capture")
    parser.add_argument("--max-pages", type=int, default=30)
    parser.add_argument("--max-depth", type=int, default=2)
    parser.add_argument("--width", type=int, default=1440)
    parser.add_argument("--height", type=int, default=1000)
    parser.add_argument("--timeout-ms", type=int, default=20000)
    parser.add_argument("--settle-ms", type=int, default=700)
    parser.add_argument("--user-agent", default="ZhixuReferenceInventory/1.0 (authorized visual inventory)")
    args = parser.parse_args()
    if not 1 <= args.max_pages <= 100 or not 0 <= args.max_depth <= 5:
        parser.error("--max-pages must be 1..100 and --max-depth must be 0..5")
    if not 640 <= args.width <= 2560 or not 480 <= args.height <= 1800:
        parser.error("viewport is outside safe bounds")
    result = asyncio.run(collect(args))
    print(json.dumps({"page_count": result["page_count"], "output": str(Path(args.output).resolve())}))


if __name__ == "__main__":
    main()
