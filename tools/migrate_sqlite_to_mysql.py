#!/usr/bin/env python3
"""One-time import of a legacy Zhixu AI database into MySQL.

The application runtime is MySQL-only. SQLite is accepted only as an explicitly
selected, read-only migration source. The importer never auto-discovers unrelated
LockQuiz databases.
"""
import argparse
import os
import sys
from pathlib import Path
from urllib.parse import quote

from sqlalchemy import MetaData, create_engine, func, insert, select
from lq_models import db


def resolve_source_path(requested_path):
    """Return the explicitly requested non-empty source, without fallback discovery."""
    path = Path(requested_path)
    return path if path.is_file() and path.stat().st_size else None


def sqlite_readonly_url(path):
    """Build a SQLAlchemy SQLite URI that enforces mode=ro at the SQLite driver."""
    encoded_path = quote(str(Path(path).resolve()), safe="/:")
    return "sqlite+pysqlite:///file:" + encoded_path + "?mode=ro&uri=true"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", default="/data/instance/zhixu-ai.db")
    parser.add_argument("--marker", default="/data/instance/.mysql-migration-complete")
    args = parser.parse_args()

    target_uri = os.environ.get("LQ_DB_URI", "")
    if not target_uri.startswith(("mysql+pymysql://", "mysql://")):
        raise SystemExit("LQ_DB_URI must point to MySQL; refusing migration.")

    marker = Path(args.marker)
    if marker.exists():
        print("MySQL migration marker exists; nothing to do.")
        return 0

    source_path = resolve_source_path(args.source)
    target = create_engine(target_uri, pool_pre_ping=True, pool_recycle=1800)
    source = None
    try:
        db.metadata.create_all(target)
        with target.connect() as conn:
            nonempty = []
            for table in db.metadata.sorted_tables:
                count = conn.execute(select(func.count()).select_from(table)).scalar_one()
                if count:
                    nonempty.append(table.name)
            if nonempty:
                raise RuntimeError(
                    "Target MySQL is not empty; refusing automatic import. "
                    "Existing tables with rows: " + ", ".join(nonempty[:20])
                )

        imported = {}
        if source_path is not None:
            source = create_engine(sqlite_readonly_url(source_path))
            source_meta = MetaData()
            source_meta.reflect(bind=source)
            with target.connect() as conn:
                conn.exec_driver_sql("SET FOREIGN_KEY_CHECKS=0")
                conn.commit()
                try:
                    with conn.begin():
                        for target_table in db.metadata.sorted_tables:
                            source_table = source_meta.tables.get(target_table.name)
                            if source_table is None:
                                continue
                            target_cols = {col.name for col in target_table.columns}
                            common = [col.name for col in source_table.columns if col.name in target_cols]
                            if not common:
                                continue
                            count = 0
                            batch = []
                            with source.connect() as source_conn:
                                rows = source_conn.execute(
                                    select(*(source_table.c[name] for name in common))
                                )
                                for row in rows:
                                    batch.append({name: row._mapping[name] for name in common})
                                    if len(batch) >= 500:
                                        conn.execute(insert(target_table), batch)
                                        count += len(batch)
                                        batch.clear()
                                if batch:
                                    conn.execute(insert(target_table), batch)
                                    count += len(batch)
                            imported[target_table.name] = count
                finally:
                    conn.exec_driver_sql("SET FOREIGN_KEY_CHECKS=1")
                    conn.commit()

        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.write_text("mysql-only\n", encoding="utf-8")
        print("MySQL schema ready. Imported rows: " + repr(imported))
        if source_path is None:
            print("No explicitly selected legacy Zhixu AI database found; no SQLite source was opened.")
        else:
            print("Legacy source was opened read-only and was not modified.")
        return 0
    finally:
        if source is not None:
            source.dispose()
        target.dispose()


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print("MySQL migration failed: " + str(exc), file=sys.stderr)
        raise
