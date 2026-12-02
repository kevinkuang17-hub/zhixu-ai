import sqlite3
import tempfile
import unittest
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError

from tools.migrate_legacy_sqlite_to_mysql import resolve_source_path, sqlite_readonly_url


class LegacyMigrationSafetyTests(unittest.TestCase):
    def test_only_explicit_existing_source_is_accepted(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            unrelated = root / "lockquiz.db"
            sqlite3.connect(unrelated).close()
            with self.assertRaises(SystemExit):
                resolve_source_path(root / "zhixu-ai.db")

            selected = root / "zhixu-ai.db"
            with sqlite3.connect(selected) as conn:
                conn.execute("CREATE TABLE sample (value TEXT)")
                conn.execute("INSERT INTO sample VALUES ('keep')")
            self.assertEqual(resolve_source_path(selected), str(selected.resolve()))

    def test_migration_source_is_read_only(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "legacy database.db"
            with sqlite3.connect(source) as conn:
                conn.execute("CREATE TABLE sample (value TEXT NOT NULL)")
                conn.execute("INSERT INTO sample VALUES ('preserve-me')")

            engine = create_engine(sqlite_readonly_url(str(source)))
            try:
                with engine.connect() as conn:
                    self.assertEqual(conn.execute(text("SELECT value FROM sample")).scalar_one(), "preserve-me")
                    with self.assertRaises(OperationalError):
                        conn.execute(text("INSERT INTO sample VALUES ('must-not-write')"))
            finally:
                engine.dispose()

            with sqlite3.connect(source) as conn:
                self.assertEqual(conn.execute("SELECT value FROM sample").fetchall(), [("preserve-me",)])


if __name__ == "__main__":
    unittest.main()
