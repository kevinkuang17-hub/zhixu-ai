-- Batch 49 v2: additive lifecycle and GitHub traceability columns.
-- MySQL 8. This script is safe to rerun; each column is checked in INFORMATION_SCHEMA.
DELIMITER //
CREATE PROCEDURE zhixu_b49_add_column_if_missing(
    IN p_table VARCHAR(64), IN p_column VARCHAR(64), IN p_definition TEXT
)
BEGIN
    IF EXISTS (SELECT 1 FROM INFORMATION_SCHEMA.TABLES
               WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = p_table)
       AND NOT EXISTS (SELECT 1 FROM INFORMATION_SCHEMA.COLUMNS
                       WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = p_table
                         AND COLUMN_NAME = p_column) THEN
        SET @zhixu_b49_ddl = CONCAT('ALTER TABLE `', REPLACE(p_table, '`', '``'),
                                    '` ADD COLUMN `', REPLACE(p_column, '`', '``'),
                                    '` ', p_definition);
        PREPARE zhixu_b49_stmt FROM @zhixu_b49_ddl;
        EXECUTE zhixu_b49_stmt;
        DEALLOCATE PREPARE zhixu_b49_stmt;
    END IF;
END//
DELIMITER ;

CALL zhixu_b49_add_column_if_missing('zhixu_engineering_task','blocked_reason',
    "VARCHAR(1000) NOT NULL DEFAULT ''");
CALL zhixu_b49_add_column_if_missing('zhixu_engineering_task','github_repo','VARCHAR(120) NULL');
CALL zhixu_b49_add_column_if_missing('zhixu_engineering_task','github_pr_number','INT NULL');
CALL zhixu_b49_add_column_if_missing('zhixu_engineering_task','github_ci_url','VARCHAR(512) NULL');
CALL zhixu_b49_add_column_if_missing('zhixu_engineering_task','github_ci_status',
    "VARCHAR(24) NOT NULL DEFAULT 'unknown'");
CALL zhixu_b49_add_column_if_missing('zhixu_engineering_risk','resolution',
    "TEXT NOT NULL");
CALL zhixu_b49_add_column_if_missing('zhixu_engineering_risk','resolved_at','DATETIME(6) NULL');
CALL zhixu_b49_add_column_if_missing('zhixu_engineering_risk','resolved_by','INT NULL');

DELIMITER //
CREATE PROCEDURE zhixu_b49_add_fk_if_missing(
    IN p_table VARCHAR(64), IN p_constraint VARCHAR(64), IN p_definition TEXT
)
BEGIN
    IF EXISTS (SELECT 1 FROM INFORMATION_SCHEMA.TABLES
               WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = p_table)
       AND NOT EXISTS (SELECT 1 FROM INFORMATION_SCHEMA.TABLE_CONSTRAINTS
                       WHERE CONSTRAINT_SCHEMA = DATABASE() AND TABLE_NAME = p_table
                         AND CONSTRAINT_NAME = p_constraint) THEN
        SET @zhixu_b49_fk = CONCAT('ALTER TABLE `', REPLACE(p_table, '`', '``'),
                                   '` ADD CONSTRAINT `', REPLACE(p_constraint, '`', '``'),
                                   '` ', p_definition);
        PREPARE zhixu_b49_fk_stmt FROM @zhixu_b49_fk;
        EXECUTE zhixu_b49_fk_stmt;
        DEALLOCATE PREPARE zhixu_b49_fk_stmt;
    END IF;
END//
DELIMITER ;
CALL zhixu_b49_add_fk_if_missing('zhixu_engineering_risk','fk_zhixu_eng_risk_resolved_by',
    'FOREIGN KEY (resolved_by) REFERENCES user(id) ON DELETE SET NULL');
DROP PROCEDURE zhixu_b49_add_fk_if_missing;
DROP PROCEDURE zhixu_b49_add_column_if_missing;
