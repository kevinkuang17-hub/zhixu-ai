import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class ProductVersionTests(unittest.TestCase):
    def test_product_version_is_semver(self):
        version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
        self.assertRegex(version, r"^\d+\.\d+\.\d+$")

    def test_compose_web_and_worker_tags_use_same_version_variable(self):
        compose = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
        self.assertIn("image: zhixu-ai:${ZHIXU_VERSION:-0.9.1}", compose)
        self.assertIn("image: zhixu-ai-wsi-worker:${ZHIXU_VERSION:-0.9.1}", compose)
        self.assertNotRegex(compose, r"image:\s+zhixu-ai(?:-wsi-worker)?:0\.9\.0")

    def test_version_api_reads_application_version(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        self.assertIn("@app.route('/api/version', methods=['GET'])", source)
        self.assertIn("str(getattr(A, 'VERSION', 'dev'))", source)

    def test_version_and_health_endpoints_disable_caching(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        version_start = source.index("def zhixu_version_api():")
        version_end = source.index("@app.route(", version_start)
        version_block = source[version_start:version_end]
        self.assertIn("Cache-Control", version_block)
        self.assertIn("no-store, max-age=0", version_block)
        health_start = source.index("def healthz():")
        health_end = source.index("@app.route(", health_start)
        health_block = source[health_start:health_end]
        self.assertIn("Cache-Control", health_block)
        self.assertIn("no-store, max-age=0", health_block)



if __name__ == "__main__":
    unittest.main()
