-- MySQL Database Setup Script for ReportPulse Analytics & Reporting Platform
-- Run as MySQL root/admin: mysql -u root -p < database/init_mysql.sql

CREATE DATABASE IF NOT EXISTS report_db
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

CREATE USER IF NOT EXISTS 'report_user'@'localhost' IDENTIFIED BY 'your_password';
GRANT ALL PRIVILEGES ON report_db.* TO 'report_user'@'localhost';
FLUSH PRIVILEGES;

USE report_db;
