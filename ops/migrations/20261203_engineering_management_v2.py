"""Idempotent additive migration for Batch 49 engineering workflows (MySQL 8 only)."""
import os
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import URL


COLUMNS = {
    "zhixu_engineering_task": {
        "blocked_reason": "VARCHAR(1000) NOT NULL DEFAULT ''",
        "github_repo": "VARCHAR(120) NULL",
        "github_pr_number": "INT NULL",
        "github_ci_url": "VARCHAR(512) NULL",
        "github_ci_status": "VARCHAR(24) NOT NULL DEFAULT 'unknown'",
        "github_pr_state": "VARCHAR(24) NOT NULL DEFAULT 'unknown'",
        "github_head_sha": "VARCHAR(64) NULL",
        "github_pr_updated_at": "DATETIME(6) NULL",
        "github_synced_at": "DATETIME(6) NULL",
    },
    "zhixu_engineering_risk": {
        "resolution": "TEXT NULL",
        "resolved_at": "DATETIME(6) NULL",
        "resolved_by": "INT NULL",
    },
}


def upgrade(engine):
    if engine.dialect.name != "mysql":
        raise RuntimeError("Batch 49 migration requires MySQL 8; SQLite is not supported")
    with engine.begin() as connection:
        version = connection.execute(text("SELECT VERSION()")).scalar_one()
        if "mariadb" in version.lower() or not version.startswith("8."):
            raise RuntimeError("MySQL 8 required, got: " + version)
        inspector = inspect(connection)
        tables = set(inspector.get_table_names())
        missing_tables = sorted(set(COLUMNS) - tables)
        if missing_tables:
            raise RuntimeError("Run the base engineering migration first; missing: " + ", ".join(missing_tables))
        for table, columns in COLUMNS.items():
            present = {column["name"] for column in inspect(connection).get_columns(table)}
            for name, definition in columns.items():
                if name not in present:
                    connection.exec_driver_sql(
                        "ALTER TABLE `{0}` ADD COLUMN `{1}` {2}".format(table, name, definition)
                    )
                    present.add(name)
        foreign_keys = inspect(connection).get_foreign_keys("zhixu_engineering_risk")
        if not any(item.get("name") == "fk_zhixu_eng_risk_resolved_by" for item in foreign_keys):
            connection.exec_driver_sql(
                "ALTER TABLE `zhixu_engineering_risk` "
                "ADD CONSTRAINT `fk_zhixu_eng_risk_resolved_by` "
                "FOREIGN KEY (`resolved_by`) REFERENCES `user` (`id`) ON DELETE SET NULL"
            )
    return version


def main():
    url = URL.create(
        "mysql+pymysql",
        username=os.environ["MYSQL_USER"],
        password=os.environ["MYSQL_PASSWORD"],
        host=os.environ.get("MYSQL_HOST", "127.0.0.1"),
        port=int(os.environ.get("MYSQL_PORT", "3306")),
        database=os.environ["MYSQL_DATABASE"],
        query={"charset": "utf8mb4"},
    )
    engine = create_engine(url, pool_pre_ping=True)
    try:
        print("Engineering migration pass 1:", upgrade(engine))
        print("Engineering migration pass 2:", upgrade(engine))
        print("Batch 49 additive migration is idempotent.")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
