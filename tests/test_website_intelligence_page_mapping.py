import ast
import unittest
from pathlib import Path

from tools.reference_site_capture import compare_site_features, generate_feature_gap_tasks, _feature_match_score


ROOT = Path(__file__).resolve().parents[1]


class WebsiteIntelligencePageMappingTests(unittest.TestCase):
    def test_admin_confirmed_mapping_overrides_ambiguous_title_and_path_match(self):
        source = {"records": [{
            "source_url": "https://reference.example/pet",
            "title": "Pet center",
            "headings": [{"text": "Student pet"}],
        }]}
        target = {"records": [
            {
                "source_url": "https://zhixu.example/parent/pets",
                "title": "Pet center",
                "headings": [{"text": "Parent pet summary"}],
            },
            {
                "source_url": "https://zhixu.example/student/pet",
                "title": "Student pet",
                "access_status": "captured",
                "headings": [{"text": "Student pet"}],
            },
        ]}
        report = compare_site_features(source, target, manual_mappings=[{
            "source_url": "https://reference.example/pet",
            "target_url": "https://zhixu.example/student/pet",
        }])
        page = report["pages"][0]
        self.assertEqual(page["target_url"], "https://zhixu.example/student/pet")
        self.assertEqual(page["match_reason"], "admin_confirmed_mapping")
        self.assertTrue(page["mapping_confirmed"])
        self.assertEqual(page["status"], "matched")

    def test_confirmed_mapping_reserves_target_but_does_not_hide_incomplete_capture(self):
        source = {"records": [{
            "source_url": "https://reference.example/pet",
            "title": "Pet",
        }]}
        target = {"records": [{
            "source_url": "https://zhixu.example/student/pet",
            "title": "Pet",
            "access_status": "capture_incomplete",
            "quality": {"level": "incomplete"},
        }]}
        report = compare_site_features(source, target, manual_mappings=[{
            "source_url": "https://reference.example/pet",
            "target_url": "https://zhixu.example/student/pet",
        }])
        page = report["pages"][0]
        self.assertTrue(page["mapping_confirmed"])
        self.assertEqual(page["status"], "needs_review")
        self.assertTrue(page["target_capture_incomplete"])
        self.assertEqual(report["summary"]["unmatched_target_pages"], 0)

    def test_confirmed_mapping_does_not_create_an_unnecessary_mapping_confirmation_gate(self):
        report = {
            "pages": [{
                "source_url": "https://reference.example/pet",
                "source_title": "Pet",
                "target_url": "https://zhixu.example/student/pet",
                "target_title": "Pet",
                "match_confidence": 1.0,
                "match_reason": "admin_confirmed_mapping",
                "mapping_confirmed": True,
                "status": "matched",
                "feature_gaps": {"controls": {"missing": ["Open archive"]}},
            }]
        }
        result = generate_feature_gap_tasks(report, "WSI-SOURCE-01", "WSI-TARGET-01")
        task = result["tasks"][0]
        self.assertEqual(task["gap_field"], "controls")
        self.assertFalse(task["requires_mapping_confirmation"])
        self.assertTrue(task["evidence"]["mapping_confirmed"])

    def test_incomplete_page_with_confirmed_mapping_creates_quality_review_not_mapping_review(self):
        report = {
            "pages": [{
                "source_url": "https://reference.example/pet",
                "source_title": "Pet",
                "target_url": "https://zhixu.example/student/pet",
                "target_title": "Pet",
                "match_confidence": 1.0,
                "match_reason": "admin_confirmed_mapping",
                "mapping_confirmed": True,
                "status": "needs_review",
                "target_capture_incomplete": True,
                "feature_gaps": {},
            }]
        }
        result = generate_feature_gap_tasks(report, "WSI-SOURCE-01", "WSI-TARGET-01")
        task = result["tasks"][0]
        self.assertEqual(task["task_type"], "page_quality_review")
        self.assertFalse(task["requires_mapping_confirmation"])
        self.assertIn("采集质量", task["title"])

    def test_spa_hash_routes_are_distinct_mapping_identities(self):
        same_route = _feature_match_score(
            {"source_url": "https://reference.example/app#/student/pet", "title": "Pet"},
            {"source_url": "https://zhixu.example/app#!/student/pet", "title": "Different"},
        )
        different_route = _feature_match_score(
            {"source_url": "https://reference.example/app#/student/pet", "title": "Pet"},
            {"source_url": "https://zhixu.example/app#/parent/pets", "title": "Different"},
        )
        self.assertEqual((0.96, "same_path"), same_route)
        self.assertEqual((0.0, "unmatched"), different_route)

    def test_mapping_candidates_reuse_comparison_scoring_without_auto_confirming(self):
        same_path = _feature_match_score(
            {"source_url": "https://reference.example/student/pet", "title": "Pet home"},
            {"source_url": "https://zhixu.example/student/pet", "title": "Different title"},
        )
        same_title = _feature_match_score(
            {"source_url": "https://reference.example/pet", "title": "Student Pet Center"},
            {"source_url": "https://zhixu.example/pets", "title": "Student Pet Center"},
        )
        self.assertEqual((0.96, "same_path"), same_path)
        self.assertEqual((0.92, "same_title"), same_title)

        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        template = (ROOT / "templates" / "zhixu" / "website_intelligence_page_mapping.html").read_text(encoding="utf-8")
        start = source.index("def website_intelligence_page_mapping_page(")
        end = source.index("\n\n@app.route('/admin/website-intelligence/jobs/", start)
        route = source[start:end]
        self.assertIn("from tools.reference_site_capture import _feature_match_score", route)
        self.assertIn("mapping_suggestions.append", route)
        self.assertIn("occupied_target_ids", route)
        self.assertIn("mapping_suggestions=mapping_suggestions", route)
        self.assertIn("自动匹配候选（仅建议，不会自动确认）", template)
        self.assertIn("管理员确认自动匹配候选", template)
        self.assertIn("确认此映射", template)

    def test_mapping_model_route_template_and_migration_are_admin_scoped_and_mysql_only(self):
        models = (ROOT / "lq_models.py").read_text(encoding="utf-8")
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        template = (ROOT / "templates" / "zhixu" / "website_intelligence_page_mapping.html").read_text(encoding="utf-8")
        migration = (ROOT / "ops" / "migrations" / "20261206_website_intelligence_v6.py").read_text(encoding="utf-8")
        workflow = (ROOT / ".github" / "workflows" / "ci-cd.yml").read_text(encoding="utf-8")
        deploy = (ROOT / "ops" / "zhixu-deploy-root.sh").read_text(encoding="utf-8")
        manage = (ROOT / "manage.sh").read_text(encoding="utf-8")
        results = (ROOT / "templates" / "zhixu" / "website_intelligence_results.html").read_text(encoding="utf-8")
        self.assertIn("class ZhixuWebsiteCaptureMapping(db.Model):", models)
        self.assertIn("uq_zhixu_wsi_mapping_source_page", models)
        self.assertIn("uq_zhixu_wsi_mapping_target_page", models)
        tree = ast.parse(source)
        route = next(
            node for node in tree.body
            if isinstance(node, ast.FunctionDef)
            and node.name == "website_intelligence_page_mapping_page"
        )
        block = ast.get_source_segment(source, route)
        for token in (
            "current_user.role != 'admin'",
            "source_page.job_id != source_job.id",
            "target_page.job_id != target_job.id",
            "ZhixuWebsiteCaptureMapping",
            "IntegrityError",
            "A.audit",
        ):
            self.assertIn(token, block)
        self.assertIn('name="_csrf_token" value="{{ csrf_token_value }}"', template)
        self.assertIn('engine.dialect.name != "mysql"', migration)
        self.assertIn('not version.startswith("8.")', migration)
        self.assertIn("migration_v6_module.upgrade(engine)", workflow)
        self.assertIn("ZhixuWebsiteCaptureMapping", source.split("from lq_models import (", 1)[1].split(")", 1)[0])
        self.assertIn("website_intelligence_page_mapping_page", results)
        self.assertIn("ops/migrations/20261206_website_intelligence_v6.py", deploy)
        self.assertIn("ops/migrations/20261206_website_intelligence_v6.py", manage)


if __name__ == "__main__":
    unittest.main()
