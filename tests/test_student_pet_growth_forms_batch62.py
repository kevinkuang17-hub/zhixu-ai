import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class StudentPetGrowthFormsBatch62Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sys_source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        cls.archive = (ROOT / "templates" / "student_pet_archive.html").read_text(encoding="utf-8")
        cls.pet_source = (ROOT / "lqpet.py").read_text(encoding="utf-8")

    def test_archive_uses_official_eight_stage_forms_from_pet_engine(self):
        self.assertIn("pet_growth_forms=A.LQP2.forms3d(", self.sys_source)
        self.assertIn("ART_TIER_LEVELS = [1, 3, 6, 9, 13, 18, 23, 28]", self.pet_source)
        self.assertIn("def forms3d(code, evolved=False):", self.pet_source)

    def test_growth_form_cards_show_reached_and_preview_states_without_unlock_mutation(self):
        self.assertIn('id="spa-forms-grid"', self.archive)
        self.assertIn("{% if pet.level >= form.level %}已达到{% else %}成长预览{% endif %}", self.archive)
        self.assertIn("未达到的阶段仅供预览", self.archive)
        self.assertNotIn('name="action" value="unlock_form"', self.archive)

    def test_each_form_is_rendered_from_server_authoritative_pet3d_look(self):
        self.assertIn("data-look='{{ form.look|tojson|forceescape }}'", self.archive)
        self.assertIn("Pet3D.snap(look,220,{zoom:1.08})", self.archive)
        self.assertIn("IntersectionObserver", self.archive)

    def test_growth_form_preview_is_student_scoped_and_read_only(self):
        start = self.sys_source.index("def student_pet_archive():")
        end = self.sys_source.find("\n@app.route", start + 10)
        route = self.sys_source[start:end]
        self.assertIn("_student_pet_context()", route)
        self.assertIn("student_id=student.id, school_id=school.id", route)
        self.assertIn("pet_growth_forms=A.LQP2.forms3d(", route)
        self.assertNotIn("db.session.add(ZhixuStudentPetEvent", route)


if __name__ == "__main__":
    unittest.main()
