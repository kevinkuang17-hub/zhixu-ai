import ast
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class ReservedPortalApiContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        cls.tree = ast.parse(cls.source)
        cls.functions = {
            node.name: node for node in ast.walk(cls.tree)
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        }

    def test_reserved_routes_are_registered_with_expected_permissions(self):
        expected = {
            "school_api_overview": ("school.manage", "school_management"),
            "school_api_create_class": ("school.manage", "school_management"),
            "student_api_me": ("student.portal", "student_portal"),
            "student_api_assignments": ("student.portal", "student_portal"),
            "student_api_submit": ("student.portal", "student_portal"),
        }
        for name, (permission, capability) in expected.items():
            with self.subTest(route=name):
                node = self.functions[name]
                calls = [
                    n for n in ast.walk(node)
                    if isinstance(n, ast.Call)
                    and isinstance(n.func, ast.Name)
                    and n.func.id == "_reserved_portal_api"
                ]
                self.assertEqual(len(calls), 1)
                values = [ast.literal_eval(arg) for arg in calls[0].args]
                self.assertEqual(values, [permission, capability])

    def test_reserved_api_helper_fails_closed(self):
        node = self.functions["_reserved_portal_api"]
        rendered = ast.get_source_segment(self.source, node)
        self.assertIn("is_authenticated", rendered)
        self.assertIn("has_perm(permission)", rendered)
        self.assertIn("capability_not_enabled", rendered)
        self.assertIn("501", rendered)

    def test_bearer_csrf_exception_is_limited_to_grading_token_endpoints(self):
        node = self.functions["_zhixu_csrf_guard"]
        rendered = ast.get_source_segment(self.source, node)
        self.assertIn("{'grading_score', 'grading_scores_upload'}", rendered)
        self.assertIn("request.endpoint in bearer_endpoints", rendered)
        self.assertNotIn("if (request.headers.get('Authorization') or '').lower().startswith('bearer '):", rendered)


if __name__ == "__main__":
    unittest.main()
