-- ReportPulse - Database schema dump (schema only)
-- Generated from the SQLAlchemy models in app/models.py.
-- MySQL 8+ compatible.
--
-- IMPORTANT: This is a SCHEMA-ONLY dump. It contains table definitions,
-- not live records from the hosted PythonAnywhere database.

CREATE DATABASE IF NOT EXISTS report_db
    CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE report_db;

SET FOREIGN_KEY_CHECKS = 0;
DROP TABLE IF EXISTS report_log;
DROP TABLE IF EXISTS report;
DROP TABLE IF EXISTS report_schedule;
DROP TABLE IF EXISTS report_template;
DROP TABLE IF EXISTS dashboard_widget;
DROP TABLE IF EXISTS analytics_data;
DROP TABLE IF EXISTS sales_records;
DROP TABLE IF EXISTS data_source;
DROP TABLE IF EXISTS `user`;
SET FOREIGN_KEY_CHECKS = 1;

CREATE TABLE `user` (
    id INT NOT NULL AUTO_INCREMENT,
    username VARCHAR(80) NOT NULL,
    email VARCHAR(120) NOT NULL,
    password VARCHAR(200) NOT NULL,
    created_at DATETIME NULL,
    PRIMARY KEY (id),
    UNIQUE KEY uq_user_username (username),
    UNIQUE KEY uq_user_email (email)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE data_source (
    id INT NOT NULL AUTO_INCREMENT,
    name VARCHAR(100) NOT NULL,
    table_name VARCHAR(100) NOT NULL,
    fields TEXT NULL,
    created_at DATETIME NULL,
    updated_at DATETIME NULL,
    PRIMARY KEY (id),
    UNIQUE KEY uq_data_source_table_name (table_name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE report_template (
    id INT NOT NULL AUTO_INCREMENT,
    name VARCHAR(100) NOT NULL,
    description TEXT NULL,
    data_source_id INT NULL,
    fields TEXT NULL,
    filters TEXT NULL,
    sort_by VARCHAR(100) NULL,
    sort_order VARCHAR(10) NULL DEFAULT 'asc',
    created_by INT NULL,
    created_at DATETIME NULL,
    updated_at DATETIME NULL,
    PRIMARY KEY (id),
    KEY ix_report_template_data_source_id (data_source_id),
    KEY ix_report_template_created_by (created_by),
    CONSTRAINT fk_report_template_data_source FOREIGN KEY (data_source_id) REFERENCES data_source(id),
    CONSTRAINT fk_report_template_created_by FOREIGN KEY (created_by) REFERENCES `user`(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE report (
    id INT NOT NULL AUTO_INCREMENT,
    name VARCHAR(200) NOT NULL,
    template_id INT NULL,
    `format` VARCHAR(10) NULL DEFAULT 'pdf',
    status VARCHAR(20) NULL DEFAULT 'pending',
    file_path VARCHAR(500) NULL,
    file_size BIGINT NULL DEFAULT 0,
    filters_applied TEXT NULL,
    generated_by INT NULL,
    generated_at DATETIME NULL,
    download_count INT NULL DEFAULT 0,
    created_at DATETIME NULL,
    updated_at DATETIME NULL,
    PRIMARY KEY (id),
    KEY ix_report_template_id (template_id),
    KEY ix_report_generated_by (generated_by),
    CONSTRAINT fk_report_template FOREIGN KEY (template_id) REFERENCES report_template(id),
    CONSTRAINT fk_report_generated_by FOREIGN KEY (generated_by) REFERENCES `user`(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE report_schedule (
    id INT NOT NULL AUTO_INCREMENT,
    name VARCHAR(100) NOT NULL,
    template_id INT NULL,
    `format` VARCHAR(10) NULL DEFAULT 'pdf',
    frequency VARCHAR(20) NULL DEFAULT 'daily',
    `time` VARCHAR(20) NULL DEFAULT '09:00',
    day_of_week INT NULL,
    day_of_month INT NULL,
    recipient_emails TEXT NULL,
    is_active BOOL NULL DEFAULT TRUE,
    last_run DATETIME NULL,
    next_run DATETIME NULL,
    created_by INT NULL,
    created_at DATETIME NULL,
    updated_at DATETIME NULL,
    PRIMARY KEY (id),
    KEY ix_report_schedule_template_id (template_id),
    KEY ix_report_schedule_created_by (created_by),
    CONSTRAINT fk_report_schedule_template FOREIGN KEY (template_id) REFERENCES report_template(id),
    CONSTRAINT fk_report_schedule_created_by FOREIGN KEY (created_by) REFERENCES `user`(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE report_log (
    id INT NOT NULL AUTO_INCREMENT,
    report_id INT NULL,
    status VARCHAR(20) NULL,
    message TEXT NULL,
    created_at DATETIME NULL,
    PRIMARY KEY (id),
    KEY ix_report_log_report_id (report_id),
    CONSTRAINT fk_report_log_report FOREIGN KEY (report_id) REFERENCES report(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE dashboard_widget (
    id INT NOT NULL AUTO_INCREMENT,
    name VARCHAR(100) NOT NULL,
    type VARCHAR(20) NULL DEFAULT 'chart',
    data_source TEXT NULL,
    config TEXT NULL,
    position INT NULL DEFAULT 0,
    is_active BOOL NULL DEFAULT TRUE,
    created_by INT NULL,
    created_at DATETIME NULL,
    updated_at DATETIME NULL,
    PRIMARY KEY (id),
    KEY ix_dashboard_widget_created_by (created_by),
    CONSTRAINT fk_dashboard_widget_created_by FOREIGN KEY (created_by) REFERENCES `user`(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE analytics_data (
    id INT NOT NULL AUTO_INCREMENT,
    metric_name VARCHAR(100) NOT NULL,
    metric_value DOUBLE NULL,
    dimension VARCHAR(100) NULL,
    dimension_value VARCHAR(200) NULL,
    `date` DATE NULL,
    created_at DATETIME NULL,
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE sales_records (
    id INT NOT NULL AUTO_INCREMENT,
    order_date DATE NOT NULL,
    region VARCHAR(80) NOT NULL,
    category VARCHAR(80) NOT NULL,
    product_name VARCHAR(150) NOT NULL,
    sales_rep VARCHAR(100) NOT NULL,
    units_sold INT NOT NULL DEFAULT 1,
    unit_price DOUBLE NOT NULL DEFAULT 0.0,
    revenue DOUBLE NOT NULL DEFAULT 0.0,
    status VARCHAR(30) NOT NULL DEFAULT 'Completed',
    created_at DATETIME NULL,
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- End of ReportPulse schema.
