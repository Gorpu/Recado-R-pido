CREATE TABLE IF NOT EXISTS envios_whatsapp (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    envio_id CHAR(32) NOT NULL,
    data_envio DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    id_entidade BIGINT NULL,
    contato VARCHAR(255) NOT NULL DEFAULT '',
    telefone VARCHAR(32) NOT NULL DEFAULT '',
    tipo ENUM('MENSAGEM', 'ARQUIVO') NOT NULL,
    mensagem TEXT NOT NULL,
    status ENUM('FILA', 'ENVIANDO', 'AGUARDANDO_LOGIN', 'ENVIADO', 'FALHOU') NOT NULL DEFAULT 'FILA',
    enviado ENUM('S', 'N') NOT NULL DEFAULT 'N',
    erro TEXT NULL,
    atualizado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    finalizado_em DATETIME NULL,
    PRIMARY KEY (id),
    UNIQUE KEY uq_envios_whatsapp_envio_id (envio_id),
    KEY idx_envios_whatsapp_status_data (status, data_envio),
    KEY idx_envios_whatsapp_entidade_data (id_entidade, data_envio)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
