import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class ReservedPortalApiCompatibilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        cls.tree = ast.parse(source)
        cls.functions = {n.name: n for n in ast.walk(cls.tree) if isinstance(n, ast.FunctionDef)}

    def test_legacy_json_endpoints_remain_closed_for_external_api_compatibility(self):
        for name in ("school_api_overview", "school_api_create_class", "student_api_me",
                     "student_api_assignments", "student_api_submit"):
            node = self.functions[name]
            calls = [n for n in ast.walk(node) if isinstance(n, ast.Call)
                     and isinstance(n.func, ast.Name) and n.func.id == "_reserved_portal_api"]
            self.assertEqual(len(calls), 1, name)

    def test_legacy_boundary_still_authenticates_and_fails_closed(self):
        node = self.functions["_reserved_portal_api"]
        rendered = ast.get_source_segment((ROOT / "lq_sys.py").read_text(encoding="utf-8"), node)
        self.assertIn("is_authenticated", rendered)
        self.assertIn("has_perm(permission)", rendered)
        self.assertIn("capability_not_enabled", rendered)
        self.assertIn("501", rendered)

    def test_live_web_workflows_are_registered_in_school_portal_module(self):
        source = (ROOT / "school_portal.py").read_text(encoding="utf-8")
        for route in ("/school/manage", "/student/login", "/student",
                      "/student/assignment/<int:publication_id>", "/teacher/school-delivery"):
            self.assertIn(route, source)


if __name__ == "__main__":
    unittest.main()
