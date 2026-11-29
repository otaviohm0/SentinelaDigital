-- Sentinela Digital - schema base (MySQL 8+)
-- Grafia única do banco: SentinelaDigital (igual ao DB_NAME usado pela API).
CREATE DATABASE IF NOT EXISTS SentinelaDigital
    DEFAULT CHARACTER SET utf8mb4
    DEFAULT COLLATE utf8mb4_unicode_ci;

USE SentinelaDigital;

-- Tabela: users
-- Cadastro de usuários para consultar suas últimas análises.
CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    nome VARCHAR(100) NOT NULL,
    email VARCHAR(150) NOT NULL UNIQUE,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Tabela: analyses
-- Armazena o resultado das análises feitas pela API.
-- O índice do id é criado pela PRIMARY KEY (não repetir com INDEX (id)).
CREATE TABLE IF NOT EXISTS analyses (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NULL,
    input_type VARCHAR(30) NOT NULL,
    content TEXT NOT NULL,
    score TINYINT UNSIGNED NOT NULL,
    risk_level VARCHAR(20) NOT NULL,
    label VARCHAR(30) NOT NULL,
    flags_json JSON NOT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX ix_analyses_created_at (created_at),
    INDEX ix_analyses_user_id (user_id),
    INDEX ix_analyses_label_created_at (label, created_at),
    CONSTRAINT fk_analyses_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Tabela: scam_reports
-- Denúncias enviadas pela comunidade.
CREATE TABLE IF NOT EXISTS scam_reports (
    id INT AUTO_INCREMENT PRIMARY KEY,
    scam_type VARCHAR(40) NOT NULL,
    target_value VARCHAR(500) NOT NULL,
    category VARCHAR(120),
    description TEXT NOT NULL,
    state VARCHAR(80),
    anonymous TINYINT(1) NOT NULL DEFAULT 1,
    evidence_name VARCHAR(255),
    status VARCHAR(30) NOT NULL DEFAULT 'pending',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX ix_scam_reports_created_at (created_at),
    INDEX ix_scam_reports_tipo_alvo (scam_type, target_value(100)),
    INDEX ix_scam_reports_status_created_at (status, created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

