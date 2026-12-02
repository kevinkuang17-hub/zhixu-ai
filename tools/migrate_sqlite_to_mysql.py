#!/usr/bin/env python3
"""One-time import of a legacy SQLite database into MySQL.

The application runtime is MySQL-only. This utility is solely for a controlled
one-time transition; it never configures SQLite as an application database.
"""
import argparse
import os
import sqlite3
import sys
from pathlib import Path

from sqlalchemy import create_engine, MetaData, select, func, insert, text
from lq_models import db  # imports the complete SQLAlchemy model metadata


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

    target = create_engine(target_uri, pool_pre_ping=True, pool_recycle=1800)
    source_path = Path(args.source)
    if not source_path.is_file():
        candidates = [Path("/data/instance/lockquiz.db"), Path("/data/instance/zhixu-ai.db")]
        source_path = next((p for p in candidates if p.is_file() and p.stat().st_size), source_path)
    source = None
    if source_path.is_file() and source_path.stat().st_size:
        source = create_engine("sqlite:///" + str(source_path.resolve()))

    try:
        # Build the complete current schema before importing historical rows.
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
        if source is not None:
            source_meta = MetaData()
            source_meta.reflect(bind=source)
            try:
                with target.connect() as conn:
                    conn.exec_driver_sql("SET FOREIGN_KEY_CHECKS=0")
                    conn.commit()
                    with conn.begin():
                        for target_table in db.metadata.sorted_tables:
                            source_table = source_meta.tables.get(target_table.name)
                            if source_table is None:
                                continue
                            target_cols = {col.name for col in target_table.columns}
                            common = [col.name for col in source_table.columns if col.name in target_cols]
                            if not common:
                                continue
                            batch = []
                            count = 0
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
                        conn.exec_driver_sql("SET FOREIGN_KEY_CHECKS=1")
                    conn.commit()
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.write_text("mysql-only\n", encoding="utf-8")
        print("MySQL schema ready. Imported rows: " + repr(imported))
        print("SQLite source was not modified. Keep it offline until restore checks pass.")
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
