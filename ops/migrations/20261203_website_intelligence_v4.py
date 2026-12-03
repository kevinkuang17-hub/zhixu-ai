"""Idempotent MySQL 8 migration for the Website Intelligence Center queue."""
from sqlalchemy import inspect, text


TABLES = {
    "zhixu_website_capture_target": """
        CREATE TABLE IF NOT EXISTS zhixu_website_capture_target (
            id BIGINT NOT NULL AUTO_INCREMENT,
            origin VARCHAR(255) NOT NULL,
            path_prefixes_json TEXT NOT NULL,
            authorization_note VARCHAR(500) NOT NULL,
            authorization_expires_at DATETIME(6) NULL,
            is_active BOOLEAN NOT NULL DEFAULT TRUE,
            created_by_id INT NOT NULL,
            created_at DATETIME(6) NOT NULL,
            updated_at DATETIME(6) NOT NULL,
            PRIMARY KEY (id),
            UNIQUE KEY uq_zhixu_wsi_target_origin (origin),
            KEY ix_zhixu_website_capture_target_is_active (is_active),
            CONSTRAINT fk_zhixu_wsi_target_creator FOREIGN KEY (created_by_id)
                REFERENCES user (id) ON DELETE RESTRICT
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """,
    "zhixu_website_capture_job": """
        CREATE TABLE IF NOT EXISTS zhixu_website_capture_job (
            id BIGINT NOT NULL AUTO_INCREMENT,
            job_key VARCHAR(40) NOT NULL,
            target_id BIGINT NOT NULL,
            created_by_id INT NOT NULL,
            start_url TEXT NOT NULL,
            path_prefixes_json TEXT NOT NULL,
            max_pages SMALLINT NOT NULL DEFAULT 30,
            max_depth SMALLINT NOT NULL DEFAULT 2,
            probe_interactions BOOLEAN NOT NULL DEFAULT FALSE,
            screenshots_enabled BOOLEAN NOT NULL DEFAULT FALSE,
            demo_data_confirmed BOOLEAN NOT NULL DEFAULT FALSE,
            status VARCHAR(24) NOT NULL DEFAULT 'queued',
            progress_total SMALLINT NOT NULL DEFAULT 0,
            progress_completed SMALLINT NOT NULL DEFAULT 0,
            current_url TEXT NULL,
            attempt_count SMALLINT NOT NULL DEFAULT 0,
            worker_id VARCHAR(80) NULL,
            lease_expires_at DATETIME(6) NULL,
            next_attempt_at DATETIME(6) NULL,
            manifest_key VARCHAR(512) NULL,
            error_code VARCHAR(64) NULL,
            error_summary VARCHAR(1000) NOT NULL DEFAULT '',
            cancel_requested_at DATETIME(6) NULL,
            started_at DATETIME(6) NULL,
            finished_at DATETIME(6) NULL,
            created_at DATETIME(6) NOT NULL,
            updated_at DATETIME(6) NOT NULL,
            PRIMARY KEY (id),
            UNIQUE KEY uq_zhixu_wsi_job_key (job_key),
            KEY ix_zhixu_website_capture_job_target_id (target_id),
            KEY ix_zhixu_website_capture_job_status (status),
            KEY ix_zhixu_website_capture_job_created_at (created_at),
            KEY ix_zhixu_wsi_job_queue_ready (status, next_attempt_at, created_at),
            KEY ix_zhixu_wsi_job_status_created (status, created_at),
            KEY ix_zhixu_wsi_job_target_created (target_id, created_at),
            CONSTRAINT ck_zhixu_wsi_job_pages CHECK (max_pages >= 1 AND max_pages <= 100),
            CONSTRAINT ck_zhixu_wsi_job_depth CHECK (max_depth >= 0 AND max_depth <= 5),
            CONSTRAINT ck_zhixu_wsi_job_status CHECK (status IN ('queued','running','succeeded','failed','cancelled')),
            CONSTRAINT fk_zhixu_wsi_job_target FOREIGN KEY (target_id)
                REFERENCES zhixu_website_capture_target (id) ON DELETE RESTRICT,
            CONSTRAINT fk_zhixu_wsi_job_creator FOREIGN KEY (created_by_id)
                REFERENCES user (id) ON DELETE RESTRICT
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """,
    "zhixu_website_capture_page": """
        CREATE TABLE IF NOT EXISTS zhixu_website_capture_page (
            id BIGINT NOT NULL AUTO_INCREMENT,
            job_id BIGINT NOT NULL,
            source_url TEXT NOT NULL,
            source_url_hash VARCHAR(64) NOT NULL,
            page_title VARCHAR(255) NOT NULL DEFAULT '',
            access_status VARCHAR(32) NOT NULL DEFAULT 'pending',
            fingerprint VARCHAR(64) NULL,
            metadata_json TEXT NOT NULL,
            screenshot_key VARCHAR(512) NULL,
            captured_at DATETIME(6) NULL,
            created_at DATETIME(6) NOT NULL,
            PRIMARY KEY (id),
            UNIQUE KEY uq_zhixu_wsi_page_url (job_id, source_url_hash),
            KEY ix_zhixu_website_capture_page_job_id (job_id),
            KEY ix_zhixu_wsi_page_job_status (job_id, access_status),
            CONSTRAINT fk_zhixu_wsi_page_job FOREIGN KEY (job_id)
                REFERENCES zhixu_website_capture_job (id) ON DELETE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """,
}


REQUIRED_COLUMNS = {
    "zhixu_website_capture_target": {
        "id", "origin", "path_prefixes_json", "authorization_note",
        "authorization_expires_at", "is_active", "created_by_id", "created_at", "updated_at",
    },
    "zhixu_website_capture_job": {
        "id", "job_key", "target_id", "created_by_id", "start_url",
        "path_prefixes_json", "max_pages", "max_depth", "probe_interactions",
        "screenshots_enabled", "demo_data_confirmed", "status", "progress_total", "progress_completed",
        "current_url", "attempt_count", "worker_id", "lease_expires_at", "next_attempt_at",
        "manifest_key", "error_code", "error_summary", "cancel_requested_at",
        "started_at", "finished_at", "created_at", "updated_at",
    },
    "zhixu_website_capture_page": {
        "id", "job_id", "source_url", "source_url_hash", "page_title",
        "access_status", "fingerprint", "metadata_json", "screenshot_key",
        "captured_at", "created_at",
    },
}


def upgrade(engine):
    if engine.dialect.name != "mysql":
        raise RuntimeError("Website Intelligence migration requires MySQL 8; SQLite is not supported")
    with engine.begin() as connection:
        version = str(connection.execute(text("SELECT VERSION()")).scalar_one())
        if "mariadb" in version.lower() or not version.startswith("8."):
            raise RuntimeError("MySQL 8 required, got: " + version)
        tables = set(inspect(connection).get_table_names())
        if "user" not in tables:
            raise RuntimeError("Create the base user table before Website Intelligence migration")
        for table, statement in TABLES.items():
            connection.exec_driver_sql(statement)
        # Additive compatibility for an earlier v4 rollout: CREATE TABLE IF NOT EXISTS
        # alone cannot add columns to a table that already exists.
        additive_columns = {
            "zhixu_website_capture_job": {
                "demo_data_confirmed": "BOOLEAN NOT NULL DEFAULT FALSE",
                "next_attempt_at": "DATETIME(6) NULL",
            },
        }
        inspector = inspect(connection)
        for table, additions in additive_columns.items():
            actual = {column["name"] for column in inspector.get_columns(table)}
            for column_name, column_sql in additions.items():
                if column_name not in actual:
                    connection.exec_driver_sql(
                        "ALTER TABLE " + table + " ADD COLUMN " + column_name + " " + column_sql
                    )
        inspector = inspect(connection)
        indexes = {
            item["name"] for item in inspector.get_indexes("zhixu_website_capture_job")
        }
        if "ix_zhixu_wsi_job_queue_ready" not in indexes:
            connection.exec_driver_sql(
                "ALTER TABLE zhixu_website_capture_job "
                "ADD INDEX ix_zhixu_wsi_job_queue_ready (status, next_attempt_at, created_at)"
            )
        for table, required in REQUIRED_COLUMNS.items():
            actual = {column["name"] for column in inspect(connection).get_columns(table)}
            if not required <= actual:
                raise RuntimeError(
                    "Incomplete " + table + " columns: " + ", ".join(sorted(required - actual))
                )
    return version
