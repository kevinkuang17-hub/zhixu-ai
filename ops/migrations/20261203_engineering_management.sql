-- Batch 49 engineering task/risk register schema.
-- MySQL 8 only. Run after a verified backup and against the intended database.
-- CREATE TABLE IF NOT EXISTS makes a complete successful run repeatable.
-- This migration is not executed automatically by application requests or CI.

CREATE TABLE IF NOT EXISTS zhixu_engineering_task (
    id BIGINT NOT NULL AUTO_INCREMENT,
    task_key VARCHAR(40) NOT NULL,
    title VARCHAR(180) NOT NULL,
    description LONGTEXT NOT NULL,
    module_id VARCHAR(64) NOT NULL,
    priority VARCHAR(8) NOT NULL,
    status VARCHAR(24) NOT NULL,
    owner_user_id INT NULL,
    due_at DATETIME(6) NULL,
    acceptance_criteria LONGTEXT NOT NULL,
    evidence_url VARCHAR(512) NULL,
    created_by INT NOT NULL,
    updated_by INT NOT NULL,
    created_at DATETIME(6) NOT NULL,
    updated_at DATETIME(6) NOT NULL,
    PRIMARY KEY (id),
    UNIQUE KEY uq_zhixu_engineering_task_key (task_key),
    KEY ix_zhixu_eng_task_status_priority (status, priority),
    KEY ix_zhixu_eng_task_module_status (module_id, status),
    KEY ix_zhixu_eng_task_owner_status (owner_user_id, status),
    KEY ix_zhixu_eng_task_due_at (due_at),
    CONSTRAINT fk_zhixu_eng_task_owner FOREIGN KEY (owner_user_id)
        REFERENCES user (id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS zhixu_engineering_risk (
    id BIGINT NOT NULL AUTO_INCREMENT,
    risk_key VARCHAR(40) NOT NULL,
    title VARCHAR(180) NOT NULL,
    description LONGTEXT NOT NULL,
    probability SMALLINT NOT NULL,
    impact SMALLINT NOT NULL,
    mitigation LONGTEXT NOT NULL,
    trigger_condition LONGTEXT NOT NULL,
    owner_user_id INT NULL,
    status VARCHAR(24) NOT NULL,
    linked_task_key VARCHAR(40) NULL,
    created_by INT NOT NULL,
    updated_by INT NOT NULL,
    created_at DATETIME(6) NOT NULL,
    updated_at DATETIME(6) NOT NULL,
    PRIMARY KEY (id),
    UNIQUE KEY uq_zhixu_engineering_risk_key (risk_key),
    KEY ix_zhixu_eng_risk_status_score (status, probability, impact),
    KEY ix_zhixu_eng_risk_owner (owner_user_id),
    CONSTRAINT ck_zhixu_eng_risk_probability CHECK (probability >= 1 AND probability <= 5),
    CONSTRAINT ck_zhixu_eng_risk_impact CHECK (impact >= 1 AND impact <= 5),
    CONSTRAINT fk_zhixu_eng_risk_owner FOREIGN KEY (owner_user_id)
        REFERENCES user (id) ON DELETE SET NULL,
    CONSTRAINT fk_zhixu_eng_risk_task FOREIGN KEY (linked_task_key)
        REFERENCES zhixu_engineering_task (task_key) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
