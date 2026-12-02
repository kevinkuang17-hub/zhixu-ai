import sqlite3
import tempfile
import unittest
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError

from tools.migrate_sqlite_to_mysql import resolve_source_path, sqlite_readonly_url


class MigrationSourceSafetyTests(unittest.TestCase):
    def test_only_explicit_nonempty_source_is_selected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            unrelated = root / "lockquiz.db"
            sqlite3.connect(unrelated).close()

            # An unrelated legacy database must never be auto-selected.
            self.assertIsNone(resolve_source_path(root / "zhixu-ai.db"))

            selected = root / "zhixu-ai.db"
            selected.write_bytes(b"sqlite-fixture")
            self.assertEqual(resolve_source_path(selected), selected)

    def test_sqlite_source_is_read_only(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "legacy database.db"
            with sqlite3.connect(source) as conn:
                conn.execute("CREATE TABLE sample (value TEXT NOT NULL)")
                conn.execute("INSERT INTO sample(value) VALUES ('preserve-me')")

            engine = create_engine(sqlite_readonly_url(source))
            try:
                with engine.connect() as conn:
                    self.assertEqual(
                        conn.execute(text("SELECT value FROM sample")).scalar_one(),
                        "preserve-me",
                    )
                    with self.assertRaises(OperationalError):
                        conn.execute(text("INSERT INTO sample(value) VALUES ('must-not-write')"))
            finally:
                engine.dispose()

            # Verify that the attempted write did not alter the source database.
            with sqlite3.connect(source) as conn:
                values = conn.execute("SELECT value FROM sample").fetchall()
            self.assertEqual(values, [("preserve-me",)])


if __name__ == "__main__":
    unittest.main()
