import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class SchoolPetClassGrowthOverviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = (ROOT / 'lq_sys.py').read_text(encoding='utf-8')
        cls.template = (ROOT / 'templates' / 'school_pets.html').read_text(encoding='utf-8')
        tree = ast.parse(cls.source)
        functions = {node.name: node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)}
        cls.route = ast.get_source_segment(cls.source, functions['school_pets'])

    def test_overview_uses_only_the_authorized_visible_roster(self):
        self.assertIn('_school_access(school_id, roles=(\'teacher\', \'school_admin\'))', self.route)
        self.assertIn('_school_pet_visible_classes(school, membership)', self.route)
        self.assertIn('student_ids = [row.id for row in students]', self.route)
        self.assertIn('ZhixuStudentPetEvent.student_id.in_(student_ids or [-1])', self.route)
        self.assertIn('ZhixuStudentPetEvent.school_id == school.id', self.route)
        self.assertIn('ZhixuStudentPetEvent.class_id == classroom.id', self.route)

    def test_weekly_aggregates_are_bounded_to_current_week(self):
        self.assertIn('week_start_dt', self.route)
        self.assertIn('week_end_dt', self.route)
        self.assertIn('ZhixuStudentPetEvent.created_at >= week_start_dt', self.route)
        self.assertIn('ZhixuStudentPetEvent.created_at < week_end_dt', self.route)
        self.assertIn('func.sum(ZhixuStudentPetEvent.experience_delta)', self.route)

    def test_dashboard_shows_class_totals_without_student_ranking(self):
        for token in ('本班宠物成长概况', 'pet_profile_count', 'pet_experience_total', 'pet_average_level', 'week_event_count', 'week_experience_total', '不展示个人排名'):
            self.assertIn(token, self.template)
        self.assertNotIn('排行榜', self.template)

    def test_route_passes_all_aggregate_values_to_template(self):
        for token in ('pet_profile_count=pet_profile_count', 'pet_experience_total=pet_experience_total', 'pet_average_level=pet_average_level', 'week_event_count=week_event_count', 'week_experience_total=week_experience_total'):
            self.assertIn(token, self.route)

if __name__ == '__main__':
    unittest.main()
