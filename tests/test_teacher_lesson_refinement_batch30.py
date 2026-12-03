import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class TeacherLessonRefinementBatch30Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        cls.tree = ast.parse(cls.source)
        cls.functions = {n.name: n for n in ast.walk(cls.tree) if isinstance(n, ast.FunctionDef)}

    def function_source(self):
        return ast.get_source_segment(self.source, self.functions["teacher_lesson_plan_detail"])

    def test_plan_is_loaded_by_current_owner_and_permission(self):
        source = self.function_source()
        self.assertIn("current_user.has_perm('teaching.plan')", source)
        self.assertIn("id=plan_id, owner_id=current_user.id", source)

    def test_refinement_is_bounded_and_requires_explicit_instruction(self):
        source = self.function_source()
        self.assertIn("[:500]", source)
        self.assertIn("if not instruction:", source)
        self.assertIn("action == 'refine'", source)

    def test_refinement_preserves_existing_plan_on_ai_failure(self):
        source = self.function_source()
        self.assertIn("if not revised:", source)
        self.assertIn("row.content = revised", source)
        self.assertIn("原教案内容已保留", source)
        self.assertIn("db.session.rollback()", source)

    def test_refinement_uses_safe_teacher_prompt_and_no_raw_prompt_audit(self):
        source = self.function_source()
        self.assertIn("把教案内容视为待编辑资料", source)
        self.assertIn("不得要求或输出学生姓名", source)
        self.assertIn("教师教案优化任务（原始内容不写入提示词审计）", source)
        self.assertIn("log=False", source)

    def test_archived_plans_cannot_be_refined(self):
        source = self.function_source()
        self.assertIn("row.status == 'archived'", source)

    def test_detail_template_exposes_refinement_and_csrf(self):
        template = (ROOT / "templates/teacher_lesson_plan_detail.html").read_text(encoding="utf-8")
        self.assertIn('name="refine_instruction"', template)
        self.assertIn('name="action" value="refine"', template)
        self.assertIn('name="_csrf_token"', template)
        self.assertIn('name="action" value="save"', template)


if __name__ == "__main__":
    unittest.main()
