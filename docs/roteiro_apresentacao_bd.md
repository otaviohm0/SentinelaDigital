# Roteiro de Apresentação — Avaliação de Banco de Dados (Sentinela Digital)

Este roteiro organiza a demonstração prática dos **8 critérios** exigidos na disciplina de Banco de Dados, começando pelos objetos SQL no **MySQL Workbench** e concluindo com o consumo real desses objetos na **API FastAPI (Python)** sem quebrar o deploy em nuvem (**Vercel + TiDB Cloud Serverless**).

---

## Pré-requisitos antes de iniciar a apresentação

1. **MySQL 8+ local em execução** com o schema base [database.sql](file:///c:/Users/magal/OneDrive/Documentos/SentinelaDigital/database.sql) já criado (`SentinelaDigital`).
2. **MySQL Workbench** aberto e conectado ao servidor local (`root` para criar views, procedures, functions, triggers e usuário `sentinela_app`).
3. **Dependências Python instaladas** (`fastapi`, `uvicorn`, `sqlalchemy`, `asyncmy`, `pydantic`, `python-dotenv`, `google-genai`).

---

## Parte 1 — Banco de Dados no MySQL Workbench (Critérios 1 a 7)

Abra o arquivo [database/avaliacao_bd.sql](file:///c:/Users/magal/OneDrive/Documentos/SentinelaDigital/database/avaliacao_bd.sql) no MySQL Workbench e execute seção por seção (ou o script completo), destacando os resultados abaixo:

### 1. Querys (DQL Avançado)
- Execute as **3 consultas** da Seção 1:
  1. Ranking de categorias em `scam_reports` nos últimos 90 dias (`GROUP BY`, `COUNT`, `SUM`, `HAVING`).
  2. Atividade por usuário com `users LEFT JOIN analyses` (`COUNT`, `MAX`, `HAVING`, cálculo de golpes).
  3. Análises de risco `critico`/`alto` nos últimos 7 dias com `analyses INNER JOIN users`.

### 2. Views (`CREATE OR REPLACE VIEW`)
- Mostre a criação e o `SELECT` de teste das duas views da Seção 2:
  - `vw_alertas_publicos`: exibe apenas denúncias aprovadas (`status = 'approved'`) prontas para o painel público.
  - `vw_resumo_usuarios`: consolida métricas de análises, golpes detectados e denúncias relacionadas por usuário.

### 3. Stored Procedure (`sp_moderar_denuncia`)
- Mostre na Seção 3:
  - Validação do ID e dos status aceitos (`'pending'`, `'approved'`, `'rejected'`).
  - Uso de `START TRANSACTION`, `SELECT ... FOR UPDATE`, `UPDATE`, `COMMIT` e `DECLARE EXIT HANDLER FOR SQLEXCEPTION` com `ROLLBACK` + `RESIGNAL`.
  - Chame `CALL sp_moderar_denuncia(<id>, 'approved');` e também mostre o bloqueio controlado ao passar status inválido.

### 4. Functions (`fn_total_analises_usuario` e `fn_nivel_risco_usuario`)
- Execute a Seção 4 e aponte o `SELECT` real sobre `users` retornando `total_analises` e `perfil_exposicao` (`sem_historico`, `exposicao_baixa`, `exposicao_moderada`, `exposicao_alta`, `exposicao_critica`).

### 5. Triggers e Auditoria Automática (`audit_logs`)
- Execute a Seção 5:
  - Criação da tabela `audit_logs`.
  - Trigger `trg_after_insert_scam_report` (`AFTER INSERT ON scam_reports`).
  - Trigger `trg_after_update_scam_report` (`AFTER UPDATE ON scam_reports`, auditando `OLD.status` -> `NEW.status`).
  - Mostre o teste automático inserindo uma denúncia e moderando via `CALL sp_moderar_denuncia(...)`, seguido de `SELECT * FROM audit_logs ORDER BY id DESC;`.

### 6. Controle Transacional (DTL — `COMMIT` e `ROLLBACK`)
- Execute a Seção 6:
  - Cenário 6.1 (`START TRANSACTION` -> dois `INSERT` -> `COMMIT`): confirme que os registros persistem.
  - Cenário 6.2 (`START TRANSACTION` -> dois `INSERT` -> `ROLLBACK`): confirme que os `SELECT` finais retornam **0 linhas** (inclusive desfazendo o registro da trigger).

### 7. Controle de Acesso (DCL — Menor Privilégio)
- Execute a Seção 7:
  - Criação de `'sentinela_app'@'localhost'` com `GRANT SELECT, INSERT, UPDATE, EXECUTE ON SentinelaDigital.*`.
  - Mostre a saída de `SHOW GRANTS FOR 'sentinela_app'@'localhost';`, destacando que o usuário da aplicação **não possui** `DROP`, `ALTER` ou `GRANT OPTION`.

---

## Parte 2 — Uso das Operações do BD na Linguagem Python / FastAPI (Critério 8)

### Passo 1: Configurar o `.env` local
No arquivo `.env` na raiz do projeto (baseado em [.env.example](file:///c:/Users/magal/OneDrive/Documentos/SentinelaDigital/.env.example)), configure a conexão usando o usuário de menor privilégio e ative as operações avançadas:

```env
DB_HOST=localhost
DB_PORT=3306
DB_USER=sentinela_app
DB_PASSWORD=SentinelaApp#2026!
DB_NAME=SentinelaDigital
USE_ADVANCED_DB=true
```

### Passo 2: Subir o backend conectado como `sentinela_app`
No terminal, na raiz do projeto:

```powershell
uvicorn app.main:app --reload
```

### Passo 3: Demonstrar no Swagger (`/docs`) e/ou Navegador
Acesse `http://127.0.0.1:8000/docs` e execute nesta ordem:

1. **`GET /health`**
   - Mostra `"status": "online"` e `"bd_avancado_ativo": true`.
2. **`POST /denunciar`**
   - Envia uma nova denúncia (persistida com `try / await db.commit() / except / await db.rollback()` em [app/main.py](file:///c:/Users/magal/OneDrive/Documentos/SentinelaDigital/app/main.py)).
   - Anote o `id` retornado — ele disparou automaticamente `trg_after_insert_scam_report`.
3. **`PATCH /denuncias/{report_id}/moderar`**
   - Primeiro envie `{"status": "invalido"}` -> retorna **HTTP 400** (validação da Stored Procedure + `ROLLBACK`).
   - Em seguida envie `{"status": "approved"}` -> executa `CALL sp_moderar_denuncia(:report_id, :novo_status)` em [app/db_operations.py](file:///c:/Users/magal/OneDrive/Documentos/SentinelaDigital/app/db_operations.py), retornando `"metodo_bd": "procedure:sp_moderar_denuncia"` e disparando `trg_after_update_scam_report`.
4. **`GET /alertas/publicos` e `GET /alertas/dados`**
   - `GET /alertas/publicos` exibe `"origem_consulta": "view:vw_alertas_publicos"` com a denúncia recém-aprovada.
   - Abra também `http://127.0.0.1:8000/alertas.html` no navegador para mostrar o feed carregado a partir da mesma view.
5. **`GET /usuarios/{user_id}/estatisticas`**
   - Executa `SELECT fn_total_analises_usuario(:user_id), fn_nivel_risco_usuario(:user_id)` e retorna `"origem_consulta": "function:fn_total_analises_usuario+fn_nivel_risco_usuario"`.
   - Abra também `http://127.0.0.1:8000/conta.html` com o usuário logado para mostrar o painel **Estatísticas da conta** exibindo os dados reais e `Consulta: function:fn_total_analises_usuario+fn_nivel_risco_usuario` diretamente na interface.
6. **`GET /usuarios/resumo`**
   - Consome `vw_resumo_usuarios` e retorna `"origem_consulta": "view:vw_resumo_usuarios"`.
7. **`GET /auditoria/logs`**
   - Mostra os eventos `INSERT` e `UPDATE_STATUS` gravados automaticamente pelas triggers na tabela `audit_logs`.

### Passo 4 (Opcional): Rodar o script automatizado de comprovação
Com o servidor `uvicorn` ativo em outro terminal, execute:

```powershell
python scripts/testar_avaliacao_bd.py
```

O script [scripts/testar_avaliacao_bd.py](file:///c:/Users/magal/OneDrive/Documentos/SentinelaDigital/scripts/testar_avaliacao_bd.py) executa todo o roteiro acima em segundos e valida todas as respostas e origens (`view:`, `procedure:`, `function:` e `audit_logs`).

---

## Parte 3 — Compatibilidade com Vercel e TiDB Cloud Serverless

- Na Vercel, a variável `USE_ADVANCED_DB` não precisa ser ativada (o padrão em código é `false`).
- Quando `USE_ADVANCED_DB=false` — ou caso alguma view, procedure, function ou tabela auxiliar não exista no banco — [app/db_operations.py](file:///c:/Users/magal/OneDrive/Documentos/SentinelaDigital/app/db_operations.py) executa o fallback transparente via **SQLAlchemy ORM**, mantendo o deploy em produção 100% funcional sobre o schema base [database.sql](file:///c:/Users/magal/OneDrive/Documentos/SentinelaDigital/database.sql).
