-- Run with an administrative MySQL account. Replace the example password locally.
CREATE DATABASE IF NOT EXISTS smart_contract_review CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER IF NOT EXISTS 'scr'@'localhost' IDENTIFIED BY 'CHANGE_ME_STRONG_PASSWORD';
GRANT ALL PRIVILEGES ON smart_contract_review.* TO 'scr'@'localhost';
-- The application uses its own account; it does not require MySQL root.
