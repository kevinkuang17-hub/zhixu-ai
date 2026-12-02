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
            names = set(inspect(engine).get_table_names())
            for required in (
                "user", "setting", "audit_log", "user_consent",
                "zhixu_class", "zhixu_student", "zhixu_point_ledger",
                "zhixu_evaluation", "zhixu_shop_item", "zhixu_shop_order",
                "zhixu_school", "zhixu_school_membership", "zhixu_school_class",
                "zhixu_student_account", "zhixu_school_publication", "zhixu_student_submission",
            ):
                self.assertIn(required, names)
        finally:
            engine.dispose()


if __name__ == "__main__":
    unittest.main()
