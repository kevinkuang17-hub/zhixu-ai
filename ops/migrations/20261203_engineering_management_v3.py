"""Idempotent MySQL 8 migration for distributed job leases and GitHub retry metadata."""
from sqlalchemy import inspect, text


def upgrade(engine):
    if engine.dialect.name != "mysql":
        raise RuntimeError("Batch 50 migration requires MySQL 8; SQLite is not supported")
    with engine.begin() as connection:
        version = connection.execute(text("SELECT VERSION()")).scalar_one()
        if "mariadb" in version.lower() or not str(version).startswith("8."):
            raise RuntimeError("MySQL 8 required, got: " + str(version))
        tables = set(inspect(connection).get_table_names())
        if "zhixu_engineering_task" not in tables:
            raise RuntimeError("Run Batch 49 base migration first")
        columns = {item["name"] for item in inspect(connection).get_columns("zhixu_engineering_task")}
        additions = {
            "github_sync_failures": "INT NOT NULL DEFAULT 0",
            "github_sync_next_retry_at": "DATETIME(6) NULL",
        }
        for name, definition in additions.items():
            if name not in columns:
                connection.exec_driver_sql(
                    "ALTER TABLE zhixu_engineering_task ADD COLUMN " + name + " " + definition
                )
        connection.exec_driver_sql("""
            CREATE TABLE IF NOT EXISTS zhixu_job_lease (
                lease_key VARCHAR(100) NOT NULL,
                owner_token VARCHAR(64) NOT NULL,
                expires_at DATETIME(6) NOT NULL,
                updated_at DATETIME(6) NOT NULL,
                PRIMARY KEY (lease_key),
                KEY ix_zhixu_job_lease_expires_at (expires_at)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """)
        required = {"lease_key", "owner_token", "expires_at", "updated_at"}
        actual = {item["name"] for item in inspect(connection).get_columns("zhixu_job_lease")}
        if not required <= actual:
            raise RuntimeError("Incomplete zhixu_job_lease table")
    return str(version)
