"""Idempotent MySQL 8 migration for Website Intelligence recapture lineage."""
from __future__ import annotations

import os

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import URL


JOB_COLUMNS = {
    "parent_job_id": "BIGINT NULL",
}


def upgrade(engine):
    if engine.dialect.name != "mysql":
        raise RuntimeError("Website Intelligence recapture lineage migration requires MySQL 8")
    with engine.begin() as connection:
        version = str(connection.execute(text("SELECT VERSION()")).scalar_one())
        if "mariadb" in version.lower() or not version.startswith("8."):
            raise RuntimeError("MySQL 8 required, got: " + version)
        tables = set(inspect(connection).get_table_names())
        if "zhixu_website_capture_job" not in tables:
            raise RuntimeError("Run Website Intelligence v4 migration first")
        actual = {column["name"] for column in inspect(connection).get_columns("zhixu_website_capture_job")}
        for column_name, column_sql in JOB_COLUMNS.items():
            if column_name not in actual:
                connection.exec_driver_sql(
                    "ALTER TABLE zhixu_website_capture_job ADD COLUMN "
                    + column_name + " " + column_sql
                )
        indexes = {item["name"] for item in inspect(connection).get_indexes("zhixu_website_capture_job")}
        if "ix_zhixu_wsi_job_parent" not in indexes:
            connection.exec_driver_sql(
                "ALTER TABLE zhixu_website_capture_job "
                "ADD INDEX ix_zhixu_wsi_job_parent (parent_job_id, created_at)"
            )
        foreign_keys = {
            item.get("name") for item in inspect(connection).get_foreign_keys("zhixu_website_capture_job")
        }
        if "fk_zhixu_wsi_job_parent" not in foreign_keys:
            connection.exec_driver_sql(
                "ALTER TABLE zhixu_website_capture_job "
                "ADD CONSTRAINT fk_zhixu_wsi_job_parent "
                "FOREIGN KEY (parent_job_id) REFERENCES zhixu_website_capture_job (id) "
                "ON DELETE SET NULL"
            )
        actual = {column["name"] for column in inspect(connection).get_columns("zhixu_website_capture_job")}
        if not set(JOB_COLUMNS) <= actual:
            raise RuntimeError("Website Intelligence recapture lineage schema validation failed")
    return version


def main():
    required = ("MYSQL_USER", "MYSQL_PASSWORD", "MYSQL_DATABASE")
    missing = [name for name in required if not os.environ.get(name)]
    if missing:
        raise RuntimeError("missing_mysql_environment:" + ",".join(missing))
    url = URL.create(
        "mysql+pymysql",
        username=os.environ["MYSQL_USER"],
        password=os.environ["MYSQL_PASSWORD"],
        host=os.environ.get("MYSQL_HOST", "zhixu-mysql"),
        port=int(os.environ.get("MYSQL_PORT", "3306")),
        database=os.environ["MYSQL_DATABASE"],
        query={"charset": "utf8mb4"},
    )
    engine = create_engine(url, pool_pre_ping=True, pool_recycle=1800)
    try:
        print("Website Intelligence recapture lineage migration: MySQL", upgrade(engine))
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
