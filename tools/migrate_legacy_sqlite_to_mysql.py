#!/usr/bin/env python3
"""One-time importer for an existing legacy SQLite file into an empty MySQL database.

The running Zhixu AI application does not use SQLite. This tool exists only to
preserve records created by pre-MySQL installations during the one-time cutover.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import sys
from pathlib import Path
from urllib.parse import quote

from sqlalchemy import MetaData, create_engine, inspect, select, func
from sqlalchemy.engine import URL

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from lq_models import db, ZhixuSchemaMigration


def resolve_source_path(requested_path: str) -> str:
    """Accept only the explicitly supplied non-empty Zhixu database file."""
    path = Path(requested_path).resolve()
    if not path.is_file() or path.stat().st_size == 0:
        raise SystemExit("Explicit Zhixu legacy database source is missing or empty")
    return str(path)


def sqlite_readonly_url(path: str) -> str:
    """Use SQLite URI mode=ro so the migration source cannot be modified."""
    encoded = quote(str(Path(path).resolve()), safe="/:")
    return "sqlite+pysqlite:///file:" + encoded + "?mode=ro&uri=true"


def mysql_url():
    return URL.create(
        "mysql+pymysql",
        username=os.environ["MYSQL_USER"],
        password=os.environ["MYSQL_PASSWORD"],
        host=os.environ.get("MYSQL_HOST", "zhixu-mysql"),
        port=int(os.environ.get("MYSQL_PORT", "3306")),
        database=os.environ["MYSQL_DATABASE"],
        query={"charset": "utf8mb4"},
    )


def main():
    parser = argparse.ArgumentParser(description="Import a pre-MySQL Zhixu database once.")
    parser.add_argument("--source", required=True, help="Path to the legacy database file.")
    args = parser.parse_args()
    source_path = resolve_source_path(args.source)

    digest = hashlib.sha256()
    with open(source_path, "rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(block)
    source_hash = digest.hexdigest()
    revision = "legacy-sqlite-import-v1"

    target_engine = create_engine(mysql_url(), pool_pre_ping=True, pool_recycle=1800)
    source_engine = create_engine(
        sqlite_readonly_url(source_path),
        connect_args={"timeout": 30},
    )
    try:
        with target_engine.connect() as conn:
            existing = conn.execute(
                select(ZhixuSchemaMigration.revision).where(
                    ZhixuSchemaMigration.revision == revision
                )
            ).scalar_one_or_none() if inspect(target_engine).has_table("zhixu_schema_migration") else None
            if existing:
                print("Legacy data import already recorded; no changes made.")
                return 0

        # Build target schema before copying rows. Existing target data is never overwritten.
        db.metadata.create_all(target_engine)
        source_meta = MetaData()
        source_meta.reflect(bind=source_engine)
        target_tables = {t.name: t for t in db.metadata.sorted_tables}
        source_tables = {t.name: t for t in source_meta.sorted_tables}

        ignored = {"sqlite_sequence", "sqlite_stat1", "sqlite_stat4"}
        unknown_nonempty = []
        for name, table in source_tables.items():
            if name in ignored or name in target_tables:
                continue
            with source_engine.connect() as source_conn:
                count = source_conn.execute(select(func.count()).select_from(table)).scalar_one()
            if count:
                unknown_nonempty.append((name, count))
        if unknown_nonempty:
            details = ", ".join(f"{name}={count}" for name, count in unknown_nonempty[:20])
            raise RuntimeError("Legacy database contains non-empty tables absent from current models: " + details)

        with target_engine.connect() as conn:
            for table in target_tables.values():
                if inspect(target_engine).has_table(table.name):
                    count = conn.execute(select(func.count()).select_from(table)).scalar_one()
                    if count:
                        raise RuntimeError(
                            f"Target MySQL table {table.name} already contains {count} rows; "
                            "refusing to merge or overwrite existing data."
                        )

        row_counts = {}
        with target_engine.begin() as target:
            for target_table in db.metadata.sorted_tables:
                source_table = source_tables.get(target_table.name)
                if source_table is None:
                    continue
                common = [c.name for c in target_table.columns if c.name in source_table.c]
                with source_engine.connect() as count_conn:
                    source_count = count_conn.execute(
                        select(func.count()).select_from(source_table)
                    ).scalar_one()
                if source_count and not common:
                    raise RuntimeError(f"Source table {target_table.name} has rows but no matching columns.")
                copied = 0
                if common:
                    src_conn = source_engine.connect()
                    try:
                        result = src_conn.execution_options(stream_results=True).execute(
                            select(*(source_table.c[name] for name in common))
                        )
                        while True:
                            batch = result.fetchmany(500)
                            if not batch:
                                break
                            payload = [dict(row._mapping) for row in batch]
                            target.execute(target_table.insert(), payload)
                            copied += len(payload)
                    finally:
                        src_conn.close()
                row_counts[target_table.name] = copied
            target.execute(
                ZhixuSchemaMigration.__table__.insert().values(
                    revision=revision,
                    description="One-time import from legacy SQLite into MySQL",
                    source_sha256=source_hash,
                )
            )

        total = sum(row_counts.values())
        print(f"Imported {total} rows across {len(row_counts)} tables.")
        for name, count in sorted(row_counts.items()):
            if count:
                print(f"  {name}: {count}")
        print(f"Legacy source SHA256: {source_hash}")
        print("The source file was not modified or deleted.")
        return 0
    finally:
        source_engine.dispose()
        target_engine.dispose()


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"Migration failed safely: {exc}", file=sys.stderr)
        raise SystemExit(2)
