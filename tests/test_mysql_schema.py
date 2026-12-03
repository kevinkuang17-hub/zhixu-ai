import os
import unittest

from sqlalchemy import create_engine, inspect, text


class MySQLSchemaSmokeTests(unittest.TestCase):
    @unittest.skipUnless(
        os.environ.get("LQ_DB_URI", "").startswith(("mysql+pymysql://", "mysql://")),
        "MySQL integration database is not configured",
    )
    def test_models_create_expected_mysql_schema(self):
        from lq_models import db

        engine = create_engine(os.environ["LQ_DB_URI"], pool_pre_ping=True)
        try:
            with engine.connect() as conn:
                version = conn.execute(text("SELECT VERSION()")).scalar_one()
                self.assertTrue(str(version))
            db.metadata.create_all(engine)
            inspector = inspect(engine)
            names = set(inspector.get_table_names())
            user_columns = {column['name'] for column in inspector.get_columns('user')}
            device_columns = {column['name'] for column in inspector.get_columns('lq_device')}
            task_columns = {column['name'] for column in inspector.get_columns('zhixu_engineering_task')}
            self.assertIn('github_sync_failures', task_columns)
            self.assertIn('github_sync_next_retry_at', task_columns)
            self.assertIn('sync_revision', user_columns)
            self.assertIn('security_revision', user_columns)
            self.assertIn('owner_security_revision', device_columns)
            for required in (
                "user", "setting", "audit_log", "user_consent",
                "zhixu_class", "zhixu_student", "zhixu_point_ledger",
                "zhixu_evaluation", "zhixu_shop_item", "zhixu_shop_order",
                "zhixu_school", "zhixu_school_membership", "zhixu_school_class",
                "zhixu_school_student", "zhixu_school_assignment", "zhixu_school_submission",
                "zhixu_school_term", "zhixu_school_subject",
                "zhixu_school_course", "zhixu_school_timetable_slot",
                "zhixu_school_exam", "zhixu_school_exam_subject",
                "zhixu_school_exam_room", "zhixu_school_exam_candidate",
                "zhixu_school_exam_grade", "zhixu_school_exam_grade_audit", "zhixu_student_mistake", "zhixu_student_learning_plan_item", "zhixu_engineering_task", "zhixu_engineering_risk", "zhixu_job_lease",
                "zhixu_website_capture_target", "zhixu_website_capture_job", "zhixu_website_capture_page",
            ):
                self.assertIn(required, names)
        finally:
            engine.dispose()


if __name__ == "__main__":
    unittest.main()
