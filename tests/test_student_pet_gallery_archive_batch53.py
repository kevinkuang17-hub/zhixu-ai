import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def module_assignment(tree, name):
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == name:
                    return node.value
    raise AssertionError("missing module assignment: " + name)


class StudentPetGalleryArchiveBatch53Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sys_source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        cls.sys_tree = ast.parse(cls.sys_source)
        cls.functions = {
            node.name: node for node in ast.walk(cls.sys_tree)
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        }
        cls.choices = ast.literal_eval(module_assignment(cls.sys_tree, "STUDENT_PET_CHOICES"))
        cls.categories = ast.literal_eval(module_assignment(cls.sys_tree, "STUDENT_PET_CATEGORIES"))
        cls.gallery = (ROOT / "templates" / "student_pet.html").read_text(encoding="utf-8")
        cls.archive = (ROOT / "templates" / "student_pet_archive.html").read_text(encoding="utf-8")
        cls.school = (ROOT / "templates" / "school_pets.html").read_text(encoding="utf-8")

    def source(self, name):
        return ast.get_source_segment(self.sys_source, self.functions[name])

    def test_catalog_keeps_legacy_codes_and_adds_original_species(self):
        for code in ("cat", "fox", "panda", "rabbit", "unicorn", "whale", "dragon", "deer"):
            self.assertIn(code, self.choices)
        self.assertGreaterEqual(len(self.choices), 50)
        for code in ("husky", "corgi", "bichon", "border_collie", "golden",
                     "ragdoll", "tabby", "axolotl", "succulent", "suanni"):
            self.assertIn(code, self.choices)

    def test_every_category_references_valid_catalogue_entries(self):
        self.assertEqual(8, len(self.categories))
        category_codes = set()
        for category in self.categories:
            self.assertTrue(category["codes"])
            self.assertIn("name", category)
            self.assertIn("icon", category)
            self.assertEqual(len(category["codes"]), len(set(category["codes"])))
            for code in category["codes"]:
                self.assertIn(code, self.choices)
                category_codes.add(code)
        self.assertGreaterEqual(len(category_codes), 50)
        self.assertLessEqual(set(self.choices), category_codes)

    def test_legacy_species_codes_keep_render_mapping(self):
        self.assertIn("'cat': 'ragdoll'", self.sys_source)
        self.assertIn("'rabbit': 'bunny'", self.sys_source)
        self.assertIn("'whale': 'dolphin'", self.sys_source)
        self.assertIn("'dragon': 'azure'", self.sys_source)
        self.assertIn("'deer': 'fawn'", self.sys_source)
        self.assertIn("STUDENT_PET_IMAGE_CODES", self.sys_source)

    def test_student_gallery_uses_category_tabs_real_pet_forms_and_archive_link(self):
        for token in ("data-pet-tab", "data-pet-panel", "data-pet-code",
                      "sp-selected-code", "sp-selected-image",
                      "url_for('student_pet_archive')", "name=\"_csrf_token\"",
                      "name=\"action\" value=\"customize\"",
                      "name=\"action\" value=\"care\""):
            self.assertIn(token, self.gallery)
        self.assertIn("pets/' ~ image_code ~ '/lv1.webp", self.gallery)
        self.assertIn("开始喂养", self.gallery)
        self.assertIn("宠物成长档案", self.gallery)

    def test_archive_is_student_scoped_read_only_and_paginated(self):
        source = self.source("student_pet_archive")
        self.assertIn("_student_pet_context()", source)
        self.assertIn("student_id=student.id, school_id=school.id", source)
        self.assertIn("order_by(", source)
        self.assertIn(".offset((page - 1) * 20).limit(20)", source)
        self.assertIn("record_count=record_count", source)
        self.assertIn("student_pet_archive", self.sys_source)
        for token in ("成长历程", "record_count", "events", "total_pages",
                      "上一页", "下一页", "student_pet"):
            self.assertIn(token, self.archive)

    def test_archive_route_is_in_student_role_gate_and_navigation(self):
        gate = self.source("_student_role_gate")
        nav = self.source("_nav")
        self.assertIn("'student_pet_archive'", gate)
        self.assertIn("it('student_pet_archive', '宠物成长档案'", nav)

    def test_teacher_roster_uses_the_same_original_pet_artwork(self):
        self.assertIn("pet_image_codes.get(pet.pet_code)", self.school)
        self.assertIn("pets/' ~ pet_image_codes.get(pet.pet_code) ~ '/lv1.webp", self.school)

    def test_no_new_pet_schema_or_migration_is_introduced_in_this_batch(self):
        self.assertNotIn("ALTER TABLE zhixu_student_pet_profile", self.sys_source)
        self.assertNotIn("CREATE TABLE zhixu_student_pet_profile", self.sys_source)


if __name__ == "__main__":
    unittest.main()
