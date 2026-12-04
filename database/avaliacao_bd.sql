-- ============================================================================
-- Sentinela Digital — Script SQL Avançado (MySQL 8+)
-- Arquivo: database/avaliacao_bd.sql
--
-- Objetivo:
--   Demonstrar recursos avançados de Banco de Dados aplicados ao domínio real
--   do Sentinela Digital (tabelas: users, analyses e scam_reports), sem
--   alterar o arquivo database.sql original compatível com o TiDB Cloud.
--
-- Pré-requisito:
--   O schema SentinelaDigital e as tabelas base de database.sql devem existir.
-- ============================================================================

USE SentinelaDigital;


-- ============================================================================
-- 1. QUERYS (DQL AVANÇADO)
-- ============================================================================

-- 1.1 Ranking de categorias de golpe denunciadas nos últimos 90 dias
-- Mapeia scam_type conforme CATEGORIAS_DENUNCIA de app/main.py, totaliza
-- denúncias aprovadas/pendentes e filtra categorias com pelo menos 1 registro.
SELECT
    sr.scam_type AS codigo_tipo,
    CASE sr.scam_type
        WHEN 'phishing' THEN 'Phishing'
        WHEN 'sms' THEN 'SMS'
        WHEN 'whatsapp' THEN 'WhatsApp'
        WHEN 'telefone' THEN 'Ligação telefônica'
        WHEN 'falso_boleto' THEN 'Falso boleto'
        WHEN 'golpe_pix' THEN 'Golpes de PIX'
        WHEN 'falso_emprego' THEN 'Falso emprego'
        WHEN 'falso_premio' THEN 'Falso prêmio'
        ELSE 'Outros'
    END AS categoria_legivel,
    COUNT(*) AS total_denuncias,
    SUM(CASE WHEN sr.status = 'approved' THEN 1 ELSE 0 END) AS total_aprovadas,
    SUM(CASE WHEN sr.status = 'pending' THEN 1 ELSE 0 END) AS total_pendentes,
    MAX(sr.created_at) AS ultima_denuncia_em
FROM scam_reports AS sr
WHERE sr.created_at >= NOW() - INTERVAL 90 DAY
GROUP BY
    sr.scam_type,
    categoria_legivel
HAVING COUNT(*) >= 1
ORDER BY
    total_denuncias DESC,
    ultima_denuncia_em DESC;

-- 1.2 Atividade e exposição de usuários cadastrados (LEFT JOIN)
-- Lista usuários que possuem ao menos 1 análise vinculada, exibindo quantidade
-- total, quantas foram classificadas como golpe (label = 'golpe') e maior score.
SELECT
    u.id AS user_id,
    u.nome,
    u.email,
    COUNT(a.id) AS total_analises,
    SUM(CASE WHEN a.label = 'golpe' THEN 1 ELSE 0 END) AS total_golpes,
    COALESCE(MAX(a.score), 0) AS maior_score,
    MAX(a.created_at) AS ultima_analise_em
FROM users AS u
LEFT JOIN analyses AS a
    ON a.user_id = u.id
GROUP BY
    u.id,
    u.nome,
    u.email
HAVING COUNT(a.id) >= 1
ORDER BY
    total_golpes DESC,
    maior_score DESC;

-- 1.3 Usuários com análises de risco alto ou crítico nos últimos 7 dias (INNER JOIN)
-- Considera apenas registros vinculados a um usuário dentro da janela ativa de 7 dias.
SELECT
    u.id AS user_id,
    u.nome,
    u.email,
    COUNT(a.id) AS qtd_alertas_criticos_altos,
    MAX(a.score) AS pico_score,
    MAX(a.created_at) AS ultima_ocorrencia_em
FROM analyses AS a
INNER JOIN users AS u
    ON u.id = a.user_id
WHERE a.risk_level IN ('critico', 'alto')
  AND a.created_at >= NOW() - INTERVAL 7 DAY
GROUP BY
    u.id,
    u.nome,
    u.email
HAVING MAX(a.score) >= 50
ORDER BY
    pico_score DESC,
    ultima_ocorrencia_em DESC;


-- ============================================================================
-- 2. VIEWS
-- ============================================================================

-- 2.1 View: vw_alertas_publicos
-- Reúne apenas denúncias aprovadas (status = 'approved'), prontas para exibição
-- no painel público, incluindo o rótulo legível da categoria e flag de 7 dias.
CREATE OR REPLACE VIEW vw_alertas_publicos AS
SELECT
    sr.id,
    sr.scam_type,
    CASE sr.scam_type
        WHEN 'phishing' THEN 'Phishing'
        WHEN 'sms' THEN 'SMS'
        WHEN 'whatsapp' THEN 'WhatsApp'
        WHEN 'telefone' THEN 'Ligação telefônica'
        WHEN 'falso_boleto' THEN 'Falso boleto'
        WHEN 'golpe_pix' THEN 'Golpes de PIX'
        WHEN 'falso_emprego' THEN 'Falso emprego'
        WHEN 'falso_premio' THEN 'Falso prêmio'
        ELSE 'Outros'
    END AS categoria,
    sr.target_value,
    sr.category AS empresa_imitada,
    sr.state AS uf,
    sr.description,
    sr.anonymous,
    sr.created_at,
    (sr.created_at >= NOW() - INTERVAL 7 DAY) AS ativo_7_dias
FROM scam_reports AS sr
WHERE sr.status = 'approved';

-- 2.2 View: vw_resumo_usuarios
-- Mostra cada usuário com total de análises feitas, golpes detectados, maior
-- score e denúncias comunitárias relacionadas ao mesmo link analisado.
-- Nota: scam_reports não possui coluna user_id no schema para preservar o anonimato;
-- por isso a correlação ocorre entre scam_reports.target_value e flags_json.link_original.
CREATE OR REPLACE VIEW vw_resumo_usuarios AS
SELECT
    u.id AS user_id,
    u.nome,
    u.email,
    u.created_at AS cadastrado_em,
    COUNT(DISTINCT a.id) AS total_analises,
    COUNT(DISTINCT CASE WHEN a.label = 'golpe' THEN a.id END) AS total_golpes_detectados,
    COALESCE(MAX(a.score), 0) AS maior_score,
    MAX(a.created_at) AS ultima_analise_em,
    COUNT(DISTINCT sr.id) AS total_denuncias_relacionadas
FROM users AS u
LEFT JOIN analyses AS a
    ON a.user_id = u.id
LEFT JOIN scam_reports AS sr
    ON JSON_TYPE(JSON_EXTRACT(a.flags_json, '$.link_original')) = 'STRING'
   AND sr.target_value = CAST(
       JSON_UNQUOTE(JSON_EXTRACT(a.flags_json, '$.link_original'))
       AS CHAR(500) CHARACTER SET utf8mb4
   ) COLLATE utf8mb4_unicode_ci
GROUP BY
    u.id,
    u.nome,
    u.email,
    u.created_at;

-- Consultas de teste das views
SELECT * FROM vw_alertas_publicos ORDER BY created_at DESC LIMIT 20;
SELECT * FROM vw_resumo_usuarios ORDER BY total_analises DESC, user_id ASC;


-- ============================================================================
-- 3. STORED PROCEDURE
-- ============================================================================

DELIMITER //

DROP PROCEDURE IF EXISTS sp_moderar_denuncia //

-- Modera o status de uma denúncia em scam_reports ('pending', 'approved' ou 'rejected')
-- utilizando transação explícita, validação de entrada e rollback automático em erro.
CREATE PROCEDURE sp_moderar_denuncia(
    IN p_report_id INT,
    IN p_novo_status VARCHAR(20)
)
BEGIN
    DECLARE v_existe INT DEFAULT 0;
    DECLARE v_status_norm VARCHAR(20);

    -- Em qualquer erro SQL (incluindo SIGNAL), desfaz a transação e propaga a exceção.
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        RESIGNAL;
    END;

    SET v_status_norm = LOWER(TRIM(COALESCE(p_novo_status, '')));

    IF p_report_id IS NULL OR p_report_id <= 0 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'ID da denúncia inválido: informe um inteiro positivo.';
    END IF;

    IF v_status_norm NOT IN ('pending', 'approved', 'rejected') THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Status inválido: utilize pending, approved ou rejected.';
    END IF;

    START TRANSACTION;

    -- Bloqueia a linha durante a moderação para evitar alterações concorrentes.
    SELECT COUNT(*)
      INTO v_existe
      FROM scam_reports
     WHERE id = p_report_id
     FOR UPDATE;

    IF v_existe = 0 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Denúncia não encontrada na tabela scam_reports.';
    END IF;

    UPDATE scam_reports
       SET status = v_status_norm
     WHERE id = p_report_id;

    COMMIT;

    -- Retorna o registro atualizado ao chamador.
    SELECT
        id,
        scam_type,
        target_value,
        category,
        state,
        status,
        created_at
    FROM scam_reports
    WHERE id = p_report_id;
END //

DELIMITER ;

-- Exemplos de chamadas (descomente com um ID existente ou veja o teste na Seção 5):
-- CALL sp_moderar_denuncia(1, 'approved');
-- CALL sp_moderar_denuncia(1, 'rejected');
-- Teste de validação (gera erro controlado e ROLLBACK):
-- CALL sp_moderar_denuncia(1, 'status_invalido');


-- ============================================================================
-- 4. FUNCTIONS
-- ============================================================================

DELIMITER //

DROP FUNCTION IF EXISTS fn_total_analises_usuario //

-- Retorna a quantidade total de análises registradas para o usuário informado.
CREATE FUNCTION fn_total_analises_usuario(p_user_id INT)
RETURNS INT
DETERMINISTIC
READS SQL DATA
BEGIN
    DECLARE v_total INT DEFAULT 0;

    IF p_user_id IS NULL OR p_user_id <= 0 THEN
        RETURN 0;
    END IF;

    SELECT COUNT(*)
      INTO v_total
      FROM analyses
     WHERE user_id = p_user_id;

    RETURN COALESCE(v_total, 0);
END //

DROP FUNCTION IF EXISTS fn_nivel_risco_usuario //

-- Classifica o perfil de exposição de um usuário com base em seu histórico em analyses.
CREATE FUNCTION fn_nivel_risco_usuario(p_user_id INT)
RETURNS VARCHAR(30)
DETERMINISTIC
READS SQL DATA
BEGIN
    DECLARE v_total INT DEFAULT 0;
    DECLARE v_golpes INT DEFAULT 0;
    DECLARE v_max_score INT DEFAULT 0;

    IF p_user_id IS NULL OR p_user_id <= 0 THEN
        RETURN 'sem_historico';
    END IF;

    SELECT
        COUNT(*),
        COALESCE(SUM(CASE WHEN label = 'golpe' THEN 1 ELSE 0 END), 0),
        COALESCE(MAX(score), 0)
      INTO
        v_total,
        v_golpes,
        v_max_score
      FROM analyses
     WHERE user_id = p_user_id;

    IF v_total = 0 THEN
        RETURN 'sem_historico';
    ELSEIF v_max_score >= 80 OR v_golpes >= 3 THEN
        RETURN 'exposicao_critica';
    ELSEIF v_max_score >= 50 OR v_golpes >= 1 THEN
        RETURN 'exposicao_alta';
    ELSEIF v_max_score >= 25 THEN
        RETURN 'exposicao_moderada';
    END IF;

    RETURN 'exposicao_baixa';
END //

DELIMITER ;

-- Consulta real sobre users utilizando as duas functions
SELECT
    u.id,
    u.nome,
    u.email,
    fn_total_analises_usuario(u.id) AS total_analises,
    fn_nivel_risco_usuario(u.id) AS perfil_exposicao
FROM users AS u
ORDER BY total_analises DESC, u.id ASC;


-- ============================================================================
-- 5. TRIGGERS E AUDITORIA AUTOMÁTICA
-- ============================================================================

-- Tabela auxiliar de auditoria para registrar criações e moderações de denúncias.
CREATE TABLE IF NOT EXISTS audit_logs (
    id INT AUTO_INCREMENT PRIMARY KEY,
    tabela_afetada VARCHAR(64) NOT NULL,
    registro_id INT NOT NULL,
    acao VARCHAR(30) NOT NULL,
    detalhe VARCHAR(500) NOT NULL,
    criado_em DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX ix_audit_logs_tabela_registro (tabela_afetada, registro_id),
    INDEX ix_audit_logs_criado_em (criado_em)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

DELIMITER //

DROP TRIGGER IF EXISTS trg_after_insert_scam_report //

-- Dispara após inserção em scam_reports e registra a criação da denúncia.
CREATE TRIGGER trg_after_insert_scam_report
AFTER INSERT ON scam_reports
FOR EACH ROW
BEGIN
    INSERT INTO audit_logs (tabela_afetada, registro_id, acao, detalhe)
    VALUES (
        'scam_reports',
        NEW.id,
        'INSERT',
        LEFT(
            CONCAT(
                'Nova denúncia registrada | tipo=', NEW.scam_type,
                ' | status=', NEW.status,
                ' | alvo=', NEW.target_value
            ),
            500
        )
    );
END //

DROP TRIGGER IF EXISTS trg_after_update_scam_report //

-- Dispara após atualização em scam_reports e audita mudanças de status (OLD -> NEW).
CREATE TRIGGER trg_after_update_scam_report
AFTER UPDATE ON scam_reports
FOR EACH ROW
BEGIN
    IF NOT (OLD.status <=> NEW.status) THEN
        INSERT INTO audit_logs (tabela_afetada, registro_id, acao, detalhe)
        VALUES (
            'scam_reports',
            NEW.id,
            'UPDATE_STATUS',
            LEFT(
                CONCAT(
                    'Status alterado de ', COALESCE(OLD.status, 'NULL'),
                    ' para ', COALESCE(NEW.status, 'NULL'),
                    ' | alvo=', NEW.target_value
                ),
                500
            )
        );
    END IF;
END //

DELIMITER ;

-- Teste automático dos triggers (INSERT + moderação via procedure -> UPDATE)
INSERT INTO scam_reports (
    scam_type,
    target_value,
    category,
    description,
    state,
    anonymous,
    evidence_name,
    status
)
VALUES (
    'golpe_pix',
    'https://pix-validacao-teste.example/pagar',
    'Banco Exemplo',
    'Registro de validação das triggers de auditoria no MySQL 8+.',
    'SP',
    1,
    'evidencia-auditoria.png',
    'pending'
);

SET @denuncia_teste_id = LAST_INSERT_ID();

-- A procedure altera o status para 'approved' e dispara trg_after_update_scam_report.
CALL sp_moderar_denuncia(@denuncia_teste_id, 'approved');

-- Comprova que INSERT e UPDATE_STATUS foram gravados automaticamente em audit_logs.
SELECT
    id,
    tabela_afetada,
    registro_id,
    acao,
    detalhe,
    criado_em
FROM audit_logs
WHERE tabela_afetada = 'scam_reports'
  AND registro_id = @denuncia_teste_id
ORDER BY id ASC;


-- ============================================================================
-- 6. COMMIT / TRANSAÇÕES (DTL)
-- ============================================================================

-- 6.1 Cenário com COMMIT: persistência atômica de análise + denúncia relacionada
START TRANSACTION;

INSERT INTO analyses (
    user_id,
    input_type,
    content,
    score,
    risk_level,
    label,
    flags_json
)
VALUES (
    NULL,
    'text_url',
    'Mensagem suspeita de taxa de entrega https://entrega-taxa-teste.example/pix',
    91,
    'critico',
    'golpe',
    JSON_OBJECT(
        'link_original', 'https://entrega-taxa-teste.example/pix',
        'indice_risco', 91,
        'limiar_golpe', 50,
        'modelo_usado', 'gemini/gemini-2.5-flash-lite',
        'tipo_golpe_detectado', 'phishing',
        'justificativa', 'Simulação de cobrança urgente com domínio não oficial.',
        'recomendacao', 'Não clique no link nem informe dados de pagamento.'
    )
);

SET @tx_analise_id = LAST_INSERT_ID();

INSERT INTO scam_reports (
    scam_type,
    target_value,
    category,
    description,
    state,
    anonymous,
    status
)
VALUES (
    'phishing',
    'https://entrega-taxa-teste.example/pix',
    'Transportadora',
    'Link malicioso persistido na mesma transação atômica da análise.',
    'RJ',
    1,
    'pending'
);

SET @tx_denuncia_id = LAST_INSERT_ID();

COMMIT;

-- Confirma que ambos os registros foram persistidos após o COMMIT.
SELECT id, input_type, score, risk_level, label, created_at
FROM analyses
WHERE id = @tx_analise_id;

SELECT id, scam_type, target_value, status, created_at
FROM scam_reports
WHERE id = @tx_denuncia_id;

-- 6.2 Cenário com ROLLBACK: desfaz inserções quando ocorre erro/desistência
START TRANSACTION;

INSERT INTO analyses (
    user_id,
    input_type,
    content,
    score,
    risk_level,
    label,
    flags_json
)
VALUES (
    NULL,
    'text',
    'Registro temporário que será revertido via ROLLBACK.',
    75,
    'alto',
    'golpe',
    JSON_OBJECT('indice_risco', 75, 'tipo_golpe_detectado', 'teste_rollback')
);

SET @rb_analise_id = LAST_INSERT_ID();

INSERT INTO scam_reports (
    scam_type,
    target_value,
    description,
    anonymous,
    status
)
VALUES (
    'sms',
    '+55 11 90000-0000',
    'Denúncia temporária dentro de transação que sofrerá ROLLBACK.',
    1,
    'pending'
);

SET @rb_denuncia_id = LAST_INSERT_ID();

-- Dentro da transação aberta os registros são visíveis apenas na sessão atual:
SELECT @rb_analise_id AS analise_em_transacao, @rb_denuncia_id AS denuncia_em_transacao;

-- Desfaz todas as alterações realizadas após o START TRANSACTION (incluindo o disparo do trigger).
ROLLBACK;

-- Confirma que nenhum dos dois registros permaneceu gravado após o ROLLBACK (0 linhas).
SELECT id, content FROM analyses WHERE id = @rb_analise_id;
SELECT id, target_value FROM scam_reports WHERE id = @rb_denuncia_id;


-- ============================================================================
-- 7. USUÁRIO DE BANCO DE DADOS (DCL)
-- ============================================================================

-- Cria usuário dedicado de menor privilégio para a aplicação (sem DROP/ALTER/GRANT).
CREATE USER IF NOT EXISTS 'sentinela_app'@'localhost'
    IDENTIFIED BY 'SentinelaApp#2026!';

-- Concede apenas os privilégios operacionais necessários no schema SentinelaDigital.
GRANT SELECT, INSERT, UPDATE, EXECUTE
   ON SentinelaDigital.*
   TO 'sentinela_app'@'localhost';

FLUSH PRIVILEGES;

-- Verifica os privilégios concedidos ao usuário.
SHOW GRANTS FOR 'sentinela_app'@'localhost';
