"""Idempotent MySQL 8 migration for administrator-confirmed WSI page mappings."""
from __future__ import annotations

import os

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import URL


TABLE_SQL = """
CREATE TABLE IF NOT EXISTS zhixu_website_capture_mapping (
    id BIGINT NOT NULL AUTO_INCREMENT,
    source_job_id BIGINT NOT NULL,
    target_job_id BIGINT NOT NULL,
    source_page_id BIGINT NOT NULL,
    target_page_id BIGINT NOT NULL,
    note VARCHAR(500) NOT NULL DEFAULT '',
    created_by_id INT NOT NULL,
    updated_by_id INT NOT NULL,
    created_at DATETIME(6) NOT NULL,
    updated_at DATETIME(6) NOT NULL,
    PRIMARY KEY (id),
    UNIQUE KEY uq_zhixu_wsi_mapping_source_page
        (source_job_id, target_job_id, source_page_id),
    UNIQUE KEY uq_zhixu_wsi_mapping_target_page
        (source_job_id, target_job_id, target_page_id),
    KEY ix_zhixu_wsi_mapping_jobs (source_job_id, target_job_id),
    CONSTRAINT ck_zhixu_wsi_mapping_distinct_jobs CHECK (source_job_id <> target_job_id),
    CONSTRAINT fk_zhixu_wsi_mapping_source_job
        FOREIGN KEY (source_job_id) REFERENCES zhixu_website_capture_job (id) ON DELETE CASCADE,
    CONSTRAINT fk_zhixu_wsi_mapping_target_job
        FOREIGN KEY (target_job_id) REFERENCES zhixu_website_capture_job (id) ON DELETE CASCADE,
    CONSTRAINT fk_zhixu_wsi_mapping_source_page
        FOREIGN KEY (source_page_id) REFERENCES zhixu_website_capture_page (id) ON DELETE CASCADE,
    CONSTRAINT fk_zhixu_wsi_mapping_target_page
        FOREIGN KEY (target_page_id) REFERENCES zhixu_website_capture_page (id) ON DELETE CASCADE,
    CONSTRAINT fk_zhixu_wsi_mapping_creator
        FOREIGN KEY (created_by_id) REFERENCES user (id) ON DELETE RESTRICT,
    CONSTRAINT fk_zhixu_wsi_mapping_updater
        FOREIGN KEY (updated_by_id) REFERENCES user (id) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
"""

REQUIRED_COLUMNS = {
    "id", "source_job_id", "target_job_id", "source_page_id", "target_page_id",
    "note", "created_by_id", "updated_by_id", "created_at", "updated_at",
}


def upgrade(engine):
    if engine.dialect.name != "mysql":
        raise RuntimeError("Website Intelligence page mapping migration requires MySQL 8")
    with engine.begin() as connection:
        version = str(connection.execute(text("SELECT VERSION()")).scalar_one())
        if "mariadb" in version.lower() or not version.startswith("8."):
            raise RuntimeError("MySQL 8 required, got: " + version)
        tables = set(inspect(connection).get_table_names())
        required = {
            "user", "zhixu_website_capture_job", "zhixu_website_capture_page",
        }
        if not required <= tables:
            raise RuntimeError(
                "Run Website Intelligence v4 migration first; missing: "
                + ", ".join(sorted(required - tables))
            )
        connection.exec_driver_sql(TABLE_SQL)
        actual = {column["name"] for column in inspect(connection).get_columns(
            "zhixu_website_capture_mapping"
        )}
        if not REQUIRED_COLUMNS <= actual:
            raise RuntimeError("Website Intelligence page mapping schema validation failed")
        indexes = {
            item["name"] for item in inspect(connection).get_indexes(
                "zhixu_website_capture_mapping"
            )
        }
        required_indexes = {
            "uq_zhixu_wsi_mapping_source_page",
            "uq_zhixu_wsi_mapping_target_page",
            "ix_zhixu_wsi_mapping_jobs",
        }
        if not required_indexes <= indexes:
            raise RuntimeError("Website Intelligence page mapping indexes are incomplete")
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
        print("Website Intelligence page mapping migration: MySQL", upgrade(engine))
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
