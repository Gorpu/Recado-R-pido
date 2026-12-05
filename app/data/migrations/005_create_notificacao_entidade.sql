CREATE TABLE IF NOT EXISTS notificacao_entidade (
    id_fornecedor BIGINT NOT NULL PRIMARY KEY,
    nome VARCHAR(255) NOT NULL,
    mensagem_id BIGINT NULL,
    enviar_mensagem TINYINT(1) NOT NULL DEFAULT 0,
    status VARCHAR(32) NOT NULL DEFAULT '',
    falhou TINYINT(1) NOT NULL DEFAULT 0
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
