"""Real Chromium smoke test for authorized multi-origin reference-site discovery.

The fixture uses loopback-only HTTP servers with synthetic content. It never
contacts production sites and exercises the actual Playwright collector.
"""
import asyncio
import importlib.util
import json
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace

from tools import reference_site_capture as capture


PLAYWRIGHT_AVAILABLE = importlib.util.find_spec("playwright") is not None


class _FixtureHandler(BaseHTTPRequestHandler):
    site_name = "reference"

    def log_message(self, *_args):
        return

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path == "/robots.txt":
            self.send_error(404)
            return
        if path == "/sitemap.xml":
            sitemap_url = "http://127.0.0.1:%s/sitemap-only/" % self.server.server_port
            body = ('<?xml version="1.0"?><urlset><url><loc>%s</loc></url></urlset>' % sitemap_url).encode()
            self._send(200, "application/xml", body)
            return
        if path == "/asset.svg":
            self._send(200, "image/svg+xml", b'<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24"><rect width="24" height="24" fill="blue"/></svg>')
            return
        if path == "/":
            html = """<!doctype html><html><head><title>Reference Home</title>
              <meta name="viewport" content="width=device-width, initial-scale=1">
              <style>body{font-family:Arial} .wide{width:1200px} @media(max-width:600px){.wide{width:100%}}</style>
              <script>
                history.pushState({}, '', '/spa-route/');
                document.addEventListener('DOMContentLoaded', () => {
                  const button=document.querySelector('#details-toggle');
                  button.addEventListener('click', () => {
                    const dialog=document.querySelector('#pet-dialog');
                    dialog.hidden=!dialog.hidden;
                    button.setAttribute('aria-expanded', String(!dialog.hidden));
                  });
                });
              </script></head><body><main><h1>Pet Center</h1>
              <p>Reference landing page with useful visible content.</p>
              <div class="wide">Responsive content region</div>
              <img src="/asset.svg" alt="Pet icon">
              <button id="details-toggle" aria-controls="pet-dialog" aria-haspopup="dialog"
                aria-expanded="false" data-bs-toggle="modal">View details</button>
              <section id="pet-dialog" role="dialog" aria-label="Pet details" hidden>
                <h2>Growth details</h2><p>Observed dialog content.</p></section>
              <a href="/pets/">Pets</a>
              <a href="/sitemap-only/">Sitemap page</a>
              <a href="__SECOND_ORIGIN__/catalog/">Second authorized site</a>
              <a href="http://example.org/not-authorized/">Out of scope</a>
              </main></body></html>"""
            html = html.replace("__SECOND_ORIGIN__", self.second_origin)
            self._send(200, "text/html; charset=utf-8", html.encode())
            return
        if path in ("/pets/", "/sitemap-only/", "/spa-route/"):
            title = {"/pets/": "Pets", "/sitemap-only/": "Sitemap", "/spa-route/": "SPA route"}[path]
            html = f"<!doctype html><html><head><title>{title}</title></head><body><main><h1>{title}</h1><p>Useful page content for capture.</p><a href='/'>Home</a></main></body></html>"
            self._send(200, "text/html; charset=utf-8", html.encode())
            return
        if path == "/catalog/":
            html = b"<!doctype html><html><head><title>Authorized Catalog</title></head><body><main><h1>Authorized Catalog</h1><p>Second authorized origin page.</p></main></body></html>"
            self._send(200, "text/html; charset=utf-8", html)
            return
        self.send_error(404)

    def _send(self, status, content_type, body):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


@unittest.skipUnless(PLAYWRIGHT_AVAILABLE, "Playwright is installed in the browser E2E CI job")
class ReferenceSiteCaptureBrowserE2ETests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.servers = []
        cls.threads = []
        for site_name in ("reference", "second"):
            handler = type(site_name.title() + "Handler", (_FixtureHandler,), {"site_name": site_name})
            server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            cls.servers.append(server)
            cls.threads.append(thread)
        cls.origins = [
            "http://127.0.0.1:%s" % server.server_port
            for server in cls.servers
        ]
        _FixtureHandler.second_origin = cls.origins[1]

    @classmethod
    def tearDownClass(cls):
        for server in cls.servers:
            server.shutdown()
            server.server_close()
        for thread in cls.threads:
            thread.join(timeout=2)

    def test_real_chromium_captures_authorized_site_tree_modal_assets_and_responsive_views(self):
        with tempfile.TemporaryDirectory(prefix="zhixu-wsi-browser-e2e-") as temp_dir:
            args = SimpleNamespace(
                start_url=self.origins[0] + "/",
                allow_origin=self.origins,
                path_prefix=["/"],
                resource_scopes={},
                output=temp_dir,
                max_pages=12,
                max_depth=3,
                width=1440,
                height=1000,
                timeout_ms=12000,
                settle_ms=120,
                user_agent="ZhixuWSI-Synthetic-E2E/1.0",
                headed=False,
                wait_for_manual_login=False,
                probe_interactions=True,
                max_interactions=8,
                interaction_settle_ms=80,
                max_scroll_steps=3,
                scroll_step_delay_ms=50,
                demo_data_confirmed=False,
                compare_to=None,
                target_manifest=None,
                mapping_file=None,
                resume_state_path=None,
                progress_callback=None,
                cancel_check=None,
                resolved_host_host=None,
                resolved_host_ip=None,
            )
            manifest = asyncio.run(capture.collect(args))
            records = manifest["records"]
            urls = {item["source_url"] for item in records}

            self.assertGreaterEqual(manifest["page_count"], 5)
            self.assertIn(self.origins[0] + "/", urls)
            self.assertIn(self.origins[0] + "/pets/", urls)
            self.assertIn(self.origins[0] + "/sitemap-only/", urls)
            self.assertIn(self.origins[0] + "/spa-route/", urls)
            self.assertIn(self.origins[1] + "/catalog/", urls)
            self.assertFalse(any("example.org" in url for url in urls))

            root = next(item for item in records if item["source_url"] == self.origins[0] + "/")
            self.assertEqual("usable", root["quality"]["level"])
            self.assertGreaterEqual(root["responsive_layout"]["summary"]["viewport_count"], 2)
            self.assertTrue(root["responsive_layout"]["summary"]["complete"])
            self.assertGreaterEqual(len(root.get("asset_metadata") or []), 1)
            self.assertTrue(
                any(
                    "Growth details" in " ".join(
                        dialog.get("text_preview", "")
                        for dialog in state.get("dialogs", [])
                    )
                    for state in root.get("captured_states") or []
                ),
                json.dumps({
                    "interaction_inventory": root.get("interaction_inventory"),
                    "captured_states": root.get("captured_states"),
                }, ensure_ascii=False),
            )
            self.assertGreaterEqual(
                manifest["discovery_summary"]["frontier_audit"]["rejected"].get("out_of_scope", 0),
                1,
            )
            persisted = json.loads((Path(temp_dir) / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["page_count"], persisted["page_count"])


if __name__ == "__main__":
    unittest.main()
