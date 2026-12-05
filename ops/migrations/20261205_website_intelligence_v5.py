"""Idempotent MySQL 8 migration for scheduled Website Intelligence monitoring."""
from __future__ import annotations

import os

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import URL


TARGET_COLUMNS = {
    "is_deleted": "BOOLEAN NOT NULL DEFAULT FALSE",
    "monitor_enabled": "BOOLEAN NOT NULL DEFAULT FALSE",
    "monitor_interval_hours": "SMALLINT NOT NULL DEFAULT 24",
    "monitor_next_at": "DATETIME(6) NULL",
    "monitor_last_at": "DATETIME(6) NULL",
    "monitor_last_job_id": "BIGINT NULL",
    "monitor_last_change_detected": "BOOLEAN NOT NULL DEFAULT FALSE",
    "monitor_last_change_summary": "VARCHAR(500) NOT NULL DEFAULT ''",
}

JOB_COLUMNS = {
    "capture_modules_json": "TEXT NULL",
    "trigger_type": "VARCHAR(20) NOT NULL DEFAULT 'manual'",
}


def upgrade(engine):
    if engine.dialect.name != "mysql":
        raise RuntimeError("Website Intelligence monitoring migration requires MySQL 8")
    with engine.begin() as connection:
        version = str(connection.execute(text("SELECT VERSION()")).scalar_one())
        if "mariadb" in version.lower() or not version.startswith("8."):
            raise RuntimeError("MySQL 8 required, got: " + version)
        tables = set(inspect(connection).get_table_names())
        required_tables = {"zhixu_website_capture_target", "zhixu_website_capture_job"}
        if not required_tables <= tables:
            raise RuntimeError(
                "Run Website Intelligence v4 migration first; missing: "
                + ", ".join(sorted(required_tables - tables))
            )
        for table, additions in (
            ("zhixu_website_capture_target", TARGET_COLUMNS),
            ("zhixu_website_capture_job", JOB_COLUMNS),
        ):
            actual = {column["name"] for column in inspect(connection).get_columns(table)}
            for column_name, column_sql in additions.items():
                if column_name not in actual:
                    connection.exec_driver_sql(
                        "ALTER TABLE " + table + " ADD COLUMN " + column_name + " " + column_sql
                    )
        connection.exec_driver_sql(
            "UPDATE zhixu_website_capture_job "
            "SET capture_modules_json = '[\"auto\"]' "
            "WHERE capture_modules_json IS NULL OR capture_modules_json = ''"
        )
        connection.exec_driver_sql(
            "ALTER TABLE zhixu_website_capture_job "
            "MODIFY COLUMN capture_modules_json TEXT NOT NULL"
        )
        indexes = {
            item["name"] for item in inspect(connection).get_indexes("zhixu_website_capture_target")
        }
        if "ix_zhixu_wsi_target_monitor_due" not in indexes:
            connection.exec_driver_sql(
                "ALTER TABLE zhixu_website_capture_target "
                "ADD INDEX ix_zhixu_wsi_target_monitor_due "
                "(monitor_enabled, is_active, monitor_next_at)"
            )
        job_indexes = {
            item["name"] for item in inspect(connection).get_indexes("zhixu_website_capture_job")
        }
        if "ix_zhixu_wsi_job_trigger" not in job_indexes:
            connection.exec_driver_sql(
                "ALTER TABLE zhixu_website_capture_job "
                "ADD INDEX ix_zhixu_wsi_job_trigger (target_id, trigger_type, created_at)"
            )
        target_actual = {
            column["name"] for column in inspect(connection).get_columns("zhixu_website_capture_target")
        }
        job_actual = {
            column["name"] for column in inspect(connection).get_columns("zhixu_website_capture_job")
        }
        if not set(TARGET_COLUMNS) <= target_actual or not set(JOB_COLUMNS) <= job_actual:
            raise RuntimeError("Website Intelligence monitoring schema validation failed")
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
        print("Website Intelligence monitoring migration: MySQL", upgrade(engine))
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
