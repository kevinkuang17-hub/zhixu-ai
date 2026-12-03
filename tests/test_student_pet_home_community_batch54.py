import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def function_source(source, name):
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name:
            return ast.get_source_segment(source, node)
    raise AssertionError("missing function: " + name)


class StudentPetHomeCommunityBatch54Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sys_source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        cls.home = (ROOT / "templates" / "student_pet_home.html").read_text(encoding="utf-8")
        cls.community = (ROOT / "templates" / "student_pet_community_archive.html").read_text(encoding="utf-8")
        cls.portal = (ROOT / "templates" / "student_portal.html").read_text(encoding="utf-8")
        cls.gallery = (ROOT / "templates" / "student_pet.html").read_text(encoding="utf-8")
        cls.archive = (ROOT / "templates" / "student_pet_archive.html").read_text(encoding="utf-8")

    def test_home_route_uses_authenticated_student_context_and_server_pet_data(self):
        source = function_source(self.sys_source, "student_pet_home")
        self.assertIn("_student_pet_context()", source)
        self.assertIn("_student_pet_ensure_profile(student)", source)
        self.assertIn("student_id=student.id, school_id=school.id", source)
        self.assertIn("student_pet_home.html", source)
        self.assertNotIn("request.args.get('student_id')", source)

    def test_home_action_posts_to_existing_idempotent_care_route(self):
        self.assertIn('name="action" value="care"', self.home)
        self.assertIn('name="return_to" value="home"', self.home)
        self.assertIn("url_for('student_pet')", self.home)
        self.assertIn("url_for('student_pet_home' if return_to == 'home' else 'student_pet')", self.sys_source)

    def test_community_archive_is_student_scoped_and_catalogue_is_explicit(self):
        source = function_source(self.sys_source, "student_pet_community_archive")
        self.assertIn("_student_pet_context()", source)
        self.assertIn("STUDENT_PET_COMMUNITY_BUILDINGS", source)
        self.assertIn("student_pet_community_archive.html", source)
        self.assertIn("社区成长档案", self.community)
        self.assertIn("icons3d/", self.community)
        self.assertIn("data-search", self.community)
        self.assertIn("pca-search", self.community)

    def test_community_catalogue_has_reference_screenshot_locations(self):
        for name in ("超市", "图书馆", "汉堡店", "甜品店", "花店", "邮局", "学校", "火车站"):
            self.assertIn(name, self.sys_source)
        self.assertIn("不代表已经解锁", self.community)

    def test_student_navigation_and_role_gate_include_all_pet_center_pages(self):
        for endpoint in ("student_pet_home", "student_pet", "student_pet_archive", "student_pet_community_archive"):
            self.assertIn(endpoint, self.sys_source)
        self.assertIn("url_for('student_pet_home')", self.portal)
        self.assertIn("url_for('student_pet_community_archive')", self.gallery)
        self.assertIn("url_for('student_pet_community_archive')", self.archive)

    def test_templates_keep_responsive_and_accessible_controls(self):
        self.assertIn('aria-label="宠物中心导航"', self.home)
        self.assertIn('aria-label="社区成长档案场景列表"', self.community)
        self.assertIn("@media(max-width:700px)", self.home)
        self.assertIn("@media(max-width:720px)", self.community)


if __name__ == "__main__":
    unittest.main()