import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from validate_governance import validate


class GlobalGovernanceTests(unittest.TestCase):
    def test_global_governance_baseline_is_complete(self):
        self.assertEqual(validate(), [])

    def test_governance_config_is_machine_readable(self):
        import json
        data = json.loads((ROOT / "governance" / "zhixu-engineering-standard.json").read_text(encoding="utf-8"))
        self.assertEqual(len(data["six_dimensions"]), 6)
        self.assertEqual([x["level"] for x in data["maturity_levels"]], list(range(1, 8)))

    def test_pull_request_template_requires_six_dimensions_and_evidence(self):
        template = (ROOT / ".github" / "pull_request_template.md").read_text(encoding="utf-8")
        for item in ("标准化", "规范化", "精细化", "信息化", "可视化", "智能化", "验证证据"):
            self.assertIn(item, template)


if __name__ == "__main__":
    unittest.main()
