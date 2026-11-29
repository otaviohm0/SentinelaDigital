# Documentação Técnica — Sentinela Digital

Documentação técnica de ponta a ponta do projeto **Sentinela Digital**, baseada exclusivamente no código-fonte atual do repositório (`app/`, `static/`, `database.sql` e `requirements.txt`).

---

## 1. Visão Geral e Arquitetura Full-Stack

O **Sentinela Digital** é uma aplicação web para verificação de mensagens e links suspeitos de golpe digital no contexto brasileiro, registro comunitário de denúncias e acompanhamento de alertas recentes.

A aplicação funciona em arquitetura monolítica integrada:
- O **backend FastAPI** ([app/main.py](app/main.py)) expõe os endpoints REST em JSON e também serve os arquivos estáticos do **frontend** ([static/](static/)) na mesma origem (`/`).
- O **frontend** em HTML, CSS e JavaScript vanilla ([static/script.js](static/script.js)) consome a API via `fetch()` e renderiza os resultados no DOM.
- A **inteligência artificial** ([app/gemini.py](app/gemini.py)) integra-se à API do **Google Gemini** (`google-genai`) para classificar mensagens/links, calcular índice de risco, gerar justificativa, recomendação e indicadores.
- A **persistência** é feita em **MySQL** de forma assíncrona via **SQLAlchemy** (`asyncmy`).

### 1.1 Árvore de Arquivos do Projeto

```text
SentinelaDigital - Testes/
├── app/
│   ├── __init__.py                         # Define o pacote Python da aplicação
│   ├── main.py                             # Aplicação FastAPI, conexão MySQL, ORM, Pydantic, rotas e StaticFiles
│   └── gemini.py                           # Cliente Gemini, prompt anti-injection, parsing JSON e normalização de risco
├── static/
│   ├── index.html                          # Página inicial, inspetor interativo de exemplos e catálogo de golpes comuns
│   ├── analisar.html                       # Formulário de análise de mensagem/link via IA e exibição do diagnóstico
│   ├── alertas.html                        # Painel de alertas ativos (7 dias), por categoria e histórico com filtros
│   ├── denunciar.html                      # Formulário de registro de denúncia de golpe com detecção de duplicidade
│   ├── educativo.html                      # Guias de prevenção filtráveis por canal e busca textual no cliente
│   ├── conta.html                          # Cadastro de perfil sem senha e histórico de análises do usuário
│   ├── script.js                           # Lógica de interface, integração fetch() com a API e manipulação segura do DOM
│   └── style.css                           # Design system ("Obsidiana & Lima"), tokens :root, componentes e responsividade
├── .vscode/
│   └── settings.json                       # Configuração do interpretador Python (.venv) no VS Code
├── .env                                    # Variáveis de ambiente locais (não versionado; listado no .gitignore)
├── .env.example                            # Modelo de variáveis de ambiente com valores fictícios de exemplo
├── .gitignore                              # Regras de exclusão (.venv, __pycache__, *.pyc, *.log, .aider*, .env, .env.*)
├── CONVENTIONS.md                          # Regras internas de stack, preservação, banco e postura do projeto
├── database.sql                            # Script DDL base para criação do banco SentinelaDigital e tabelas
├── README.md                               # Resumo introdutório e instruções gerais do repositório
└── requirements.txt                        # Dependências Python do projeto (UTF-8 sem BOM)
```

### 1.2 Como o Frontend é Servido e se Comunica com o Backend

- **Mesma origem (padrão):** no final de [app/main.py](app/main.py#L585-L587), após o registro de todas as rotas da API, o FastAPI monta `static/` na raiz via `app.mount("/", StaticFiles(directory=str(STATIC_DIR), html=True), name="static")`. Assim, `GET /` entrega `static/index.html` e cada página HTML, CSS e JS é servida diretamente pelo Uvicorn na mesma origem da API (`http://127.0.0.1:8000`).
- **Comunicação no JavaScript:** em [static/script.js](static/script.js#L2), `API_BASE` é `""` (caminhos relativos na mesma origem como `/analisar`, `/alertas/dados`, `/denunciar`, `/usuarios`) quando servido via HTTP/HTTPS, com fallback automático para `"http://127.0.0.1:8000"` apenas quando `window.location.protocol === "file:"`.
- **Origem separada (CORS):** o middleware `CORSMiddleware` em [app/main.py](app/main.py#L283-L292) lê `APP_ALLOWED_ORIGINS` (padrão `"*"`), liberando métodos `GET` e `POST`, cabeçalho `Content-Type` e `allow_credentials=False`.

### 1.3 Diagrama de Fluxo de Ponta a Ponta

```mermaid
sequenceDiagram
    actor U as Usuário (Navegador)
    participant FE as Frontend (static/script.js)
    participant API as FastAPI (app/main.py)
    participant IA as Motor IA (app/gemini.py)
    participant GM as Google Gemini API
    participant DB as MySQL (SentinelaDigital)

    U->>FE: Preenche mensagem/link em analisar.html e envia
    FE->>API: POST /analisar (JSON: mensagem, link, user_id)
    opt user_id informado
        API->>DB: SELECT users.id WHERE id = user_id
        DB-->>API: Encontrado ou NULL (404 se inexistente)
    end
    API->>IA: run_in_threadpool(analisar_texto, texto)
    IA->>GM: client.models.generate_content(model, prompt, JSON)
    GM-->>IA: Resposta JSON (ou erro -> GeminiIndisponivel -> HTTP 503)
    IA-->>API: Dicionário normalizado (indice_risco, nivel_risco, label, indicadores)
    API->>DB: INSERT INTO analyses (...) + COMMIT + REFRESH
    DB-->>API: Registro salvo com id e created_at
    API-->>FE: HTTP 201 ResponseAnalise (JSON)
    FE->>U: Renderiza badge, medidor, justificativa, sinais e recomendação
```

---

## 2. Tecnologias, Requisitos e Guia de Execução Local

### 2.1 Stack Tecnológica

| Camada | Tecnologia | Uso no projeto |
|---|---|---|
| Linguagem Backend | Python 3.12+ (ambiente configurado para 3.13) | Lógica da API e integração com IA |
| Framework Web / ASGI | FastAPI + Uvicorn | Endpoints REST, validação Pydantic e entrega de arquivos estáticos |
| ORM / Driver Assíncrono | SQLAlchemy (`asyncio`) + `asyncmy` | Mapeamento ORM (`Analysis`, `ScamReport`, `User`) e pool assíncrono no MySQL |
| Validação de Dados | Pydantic v2 (`BaseModel`, `HttpUrl`, `Field`) | Contratos de entrada/saída e serialização `from_attributes` |
| Inteligência Artificial | Google Gemini via `google-genai` | Análise de texto/link e extração estruturada em JSON |
| Configuração | `python-dotenv` | Carregamento de variáveis do arquivo `.env` na raiz |
| Banco de Dados | MySQL 8+ (charset `utf8mb4`, collation `utf8mb4_unicode_ci`) | Armazenamento relacional de usuários, análises e denúncias |
| Frontend | HTML5, CSS3, JavaScript (ES6+ vanilla) | Interface multipágina sem bundler ou framework externo |

### 2.2 Dependências (`requirements.txt`)

```text
fastapi>=0.110,<0.120
uvicorn[standard]>=0.22,<0.40
sqlalchemy[asyncio]>=2.0.36,<3
asyncmy>=0.2.11,<0.3
pydantic>=2.10,<3
python-dotenv>=1.0.1,<2
google-genai>=1.0,<4
```

> **Observação:** o arquivo `requirements.txt` deve permanecer salvo em **UTF-8 sem BOM** para evitar erro de parsing no `pip`.

### 2.3 Variáveis de Ambiente Lidas no Código

A tabela abaixo lista **exclusivamente** as variáveis lidas via `os.getenv(...)` em [app/main.py](app/main.py) e [app/gemini.py](app/gemini.py) após `load_dotenv(Path(__file__).resolve().parent.parent / ".env", override=False)`:

| Variável | Arquivo | Obrigatória | Valor padrão no código | Finalidade |
|---|---|---|---|---|
| `APP_NAME` | `app/main.py` | Não | `"Sentinela Digital"` | Título da API FastAPI e campo `api` no `/health` |
| `APP_ALLOWED_ORIGINS` | `app/main.py` | Não | `"*"` | Lista de origens CORS separadas por vírgula |
| `DB_HOST` | `app/main.py` | Sim (em produção/rede) | `"localhost"` | Host do servidor MySQL |
| `DB_PORT` | `app/main.py` | Não | `"3306"` | Porta TCP do MySQL (convertida com `int(...)`) |
| `DB_USER` | `app/main.py` | Sim | `"root"` | Usuário de conexão ao MySQL |
| `DB_PASSWORD` | `app/main.py` | Depende do MySQL | `""` (convertido para `None` se vazio) | Senha do usuário MySQL |
| `DB_NAME` | `app/main.py` | Sim | `"SentinelaDigital"` | Nome do schema/banco no MySQL |
| `DB_CHARSET` | `app/main.py` | Não | `"utf8mb4"` | Charset passado na query da URL `mysql+asyncmy` |
| `GEMINI_API_KEY` | `app/main.py`, `app/gemini.py` | **Sim** (para `/analisar`) | `None` (vazio) | Chave de autenticação da API Google Gemini; sem ela `/analisar` retorna `503` e `/health` indica `ia_configurada: false` |
| `GEMINI_MODEL` | `app/main.py`, `app/gemini.py` | Não | `"gemini-2.5-flash-lite"` | Identificador do modelo Gemini chamado em `generate_content` |
| `GEMINI_TIMEOUT` | `app/gemini.py` | Não | `"30"` (mínimo `5` s) | Timeout em segundos (convertido para milissegundos em `HttpOptions`) |

### 2.4 Passo a Passo para Execução Local do Zero

1. **Criar e ativar o ambiente virtual Python (PowerShell):**
   ```powershell
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   ```
2. **Instalar as dependências:**
   ```powershell
   pip install -r requirements.txt
   ```
3. **Criar o banco e as tabelas no MySQL 8+:**
   - Execute o conteúdo de [database.sql](database.sql) no MySQL (via MySQL Workbench ou CLI). A API **não** executa `Base.metadata.create_all` na inicialização.
4. **Configurar o arquivo `.env` na raiz do projeto (ou copiar de [.env.example](.env.example), sem valores reais):**
   ```env
   APP_NAME=Sentinela Digital
   APP_ALLOWED_ORIGINS=*

   DB_HOST=localhost
   DB_PORT=3306
   DB_USER=seu_usuario_mysql
   DB_PASSWORD=sua_senha_mysql
   DB_NAME=SentinelaDigital
   DB_CHARSET=utf8mb4

   GEMINI_API_KEY=sua_chave_gemini_aqui
   GEMINI_MODEL=gemini-2.5-flash-lite
   GEMINI_TIMEOUT=30
   ```
5. **Subir o servidor FastAPI com Uvicorn:**
   ```powershell
   .venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
   ```
6. **Acessar no navegador:**
   - Frontend principal: `http://127.0.0.1:8000/`
   - Documentação Swagger da API: `http://127.0.0.1:8000/docs`
   - Health check: `http://127.0.0.1:8000/health`

---

## 3. Banco de Dados (`database.sql` + SQLAlchemy)

O banco `SentinelaDigital` utiliza engine **InnoDB**, charset `utf8mb4` e collation `utf8mb4_unicode_ci`.

### 3.1 Tabela `users`

Armazena os usuários cadastrados para vincular análises e consultar histórico.

- **DDL (`database.sql`) e ORM (`User` em `app/main.py`):**

| Coluna | Tipo SQL | Tipo SQLAlchemy | Nulável | Default / Restrição | Finalidade |
|---|---|---|---|---|---|
| `id` | `INT` | `Integer` | Não | `PRIMARY KEY AUTO_INCREMENT` | Identificador único do usuário |
| `nome` | `VARCHAR(100)` | `String(100)` | Não | — | Nome do usuário |
| `email` | `VARCHAR(150)` | `String(150)` | Não | `UNIQUE` | E-mail normalizado em minúsculas no `POST /usuarios` |
| `created_at` | `DATETIME` | `DateTime` | Sim | `CURRENT_TIMESTAMP` (`func.now()`) | Data/hora de cadastro |

> **Nota de schema observada no ambiente local:** no banco MySQL local inspecionado existem colunas adicionais na tabela `users` (`telefone`, `estado`, `cidade`, `tipos_alerta`, `frequencia`) que não fazem parte do `database.sql` nem do modelo `User` atual em `app/main.py` (todas opcionais/não utilizadas pela API).

### 3.2 Tabela `analyses`

Armazena o resultado das mensagens e links analisados pela IA.

| Coluna | Tipo SQL | Tipo SQLAlchemy | Nulável | Default / Restrição | Finalidade |
|---|---|---|---|---|---|
| `id` | `INT` | `Integer` | Não | `PRIMARY KEY AUTO_INCREMENT` | Identificador único da análise |
| `user_id` | `INT` | `Integer` | Sim | `FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL`, índice `ix_analyses_user_id` | Vínculo opcional ao usuário autor da análise |
| `input_type` | `VARCHAR(30)` | `String(30)` | Não | — | `"text"` (somente mensagem) ou `"text_url"` (mensagem + link) |
| `content` | `TEXT` | `Text` | Não | — | Texto enviado (concatenado com o link quando informado) |
| `score` | `TINYINT UNSIGNED` | `TINYINT(unsigned=True)` | Não | — | Índice de risco inteiro de `0` a `100` |
| `risk_level` | `VARCHAR(20)` | `String(20)` | Não | — | `"critico"`, `"alto"`, `"medio"` ou `"baixo"` |
| `label` | `VARCHAR(30)` | `String(30)` | Não | — | `"golpe"`, `"suspeito"` ou `"seguro"` |
| `flags_json` | `JSON` | `JSON` | Não | — | Metadados completos da análise (ver estrutura abaixo) |
| `created_at` | `DATETIME` | `DateTime` | Sim | `CURRENT_TIMESTAMP` (`func.now()`), índice `ix_analyses_created_at` e índice composto `ix_analyses_label_created_at (label, created_at)` | Data/hora de criação |

#### Estrutura do campo `flags_json` gravado por `POST /analisar`

```json
{
  "link_original": "https://correios-reentrega.top/rastreio",
  "indice_risco": 95,
  "limiar_golpe": 50,
  "modelo_usado": "gemini/gemini-2.5-flash-lite",
  "tipo_golpe_detectado": "phishing",
  "justificativa": "Explicação objetiva gerada pela IA...",
  "recomendacao": "Orientação prática ao usuário...",
  "indicadores": [
    {
      "tipo": "dominio_suspeito",
      "descricao": "Domínio não oficial imitando os Correios.",
      "peso": 0
    }
  ],
  "duracao_ms": 842
}
```

### 3.3 Tabela `scam_reports`

Armazena as denúncias enviadas pela comunidade.

| Coluna | Tipo SQL | Tipo SQLAlchemy | Nulável | Default / Restrição | Finalidade |
|---|---|---|---|---|---|
| `id` | `INT` | `Integer` | Não | `PRIMARY KEY AUTO_INCREMENT` | Identificador único da denúncia |
| `scam_type` | `VARCHAR(40)` | `String(40)` | Não | Índice composto `ix_scam_reports_tipo_alvo (scam_type, target_value(100))` | Categoria normalizada em minúsculas (ex.: `phishing`, `golpe_pix`) |
| `target_value` | `VARCHAR(500)` | `String(500)` | Não | — | Link, telefone ou chave Pix denunciada |
| `category` | `VARCHAR(120)` | `String(120)` | Sim | `NULL` | Empresa imitada ou subcategoria opcional |
| `description` | `TEXT` | `Text` | Não | — | Relato do ocorrido |
| `state` | `VARCHAR(80)` | `String(80)` | Sim | `NULL` | UF opcional (ex.: `"SP"`) |
| `anonymous` | `TINYINT(1)` | `TINYINT(1)` | Não | `1` | `1` para denúncia anônima, `0` para identificada |
| `evidence_name` | `VARCHAR(255)` | `String(255)` | Sim | `NULL` | Nome textual do arquivo de evidência (não há upload binário) |
| `status` | `VARCHAR(30)` | `String(30)` | Não | `"pending"`, índice composto `ix_scam_reports_status_created_at (status, created_at)` | Status da moderação (`pending` na criação; `approved` para entrar no feed) |
| `created_at` | `DATETIME` | `DateTime` | Sim | `CURRENT_TIMESTAMP` (`func.now()`), índice `ix_scam_reports_created_at` | Data/hora de registro |

### 3.4 Regras de Negócio no Banco

1. **Deduplicação de denúncias (`POST /denunciar`):** antes de inserir um novo registro em `scam_reports`, a API executa `SELECT id, created_at FROM scam_reports WHERE scam_type = :tipo AND target_value = :alvo AND description = :descricao LIMIT 1`. Como a tabela usa `COLLATE utf8mb4_unicode_ci`, a comparação de strings é **case-insensitive** e **accent-insensitive** por padrão no MySQL. Se houver correspondência, nenhum novo registro é inserido e a API retorna o `id` existente com `duplicada: true`.
2. **Ciclo de `status` em `scam_reports`:** toda denúncia criada pela API entra com `status = "pending"`. No `GET /alertas/dados`, **somente** denúncias com `status == "approved"` aparecem como itens do feed (`ativos`, `historico` e `por_categoria`), enquanto `total_denuncias` contabiliza todas as linhas da tabela (`SELECT COUNT(*) FROM scam_reports`).
3. **Filtro do feed para análises (`GET /alertas/dados`):** apenas registros de `analyses` com `label == "golpe"` (isto é, `indice_risco >= 50`, níveis `critico` ou `alto`) entram no feed de alertas. Já `total_analises` contabiliza todas as linhas da tabela `analyses`.

---

## 4. Referência Completa da API (`app/main.py`)

### 4.1 Infraestrutura da Aplicação

- **`lifespan(app)`:** gerenciador assíncrono que executa `await engine.dispose()` no encerramento da aplicação para liberar o pool de conexões do MySQL.
- **Engine e Pool (`create_async_engine`):** utiliza `URL.create(drivername="mysql+asyncmy", ...)` com `pool_pre_ping=True` e `pool_recycle=3600` (1 hora).
- **Sessão (`get_db`):** cria `AsyncSession` com `expire_on_commit=False`; em caso de exceção realiza `await session.rollback()`, propaga o erro e fecha a sessão no `finally`.
- **CORS (`CORSMiddleware`):** `allow_origins` configurável por `APP_ALLOWED_ORIGINS` (padrão `["*"]`), `allow_methods=["GET", "POST"]`, `allow_headers=["Content-Type"]`, `allow_credentials=False`.

---

### 4.2 `POST /analisar`

Analisa o texto da mensagem (e link opcional) via Google Gemini e grava o resultado na tabela `analyses`.

- **Status de sucesso:** `201 Created`
- **Body (`RequestAnalise`):**

| Campo | Tipo | Obrigatório | Validação Pydantic |
|---|---|---|---|
| `mensagem` | `str` | Sim | `min_length=1`, `max_length=1000` |
| `link` | `Optional[HttpUrl]` | Não | `None` ou URL válida com esquema (`http://` ou `https://`) |
| `user_id` | `Optional[int]` | Não | `None` ou inteiro de usuário existente em `users.id` |

- **Resposta (`ResponseAnalise`):**

| Campo | Tipo | Descrição |
|---|---|---|
| `id` | `int` | ID gravado em `analyses` |
| `user_id` | `Optional[int]` | ID do usuário vinculado ou `null` |
| `mensagem` | `str` | Texto original enviado no campo `mensagem` |
| `link` | `Optional[str]` | URL convertida para string ou `null` |
| `indice_risco` | `int` | Pontuação normalizada de `0` a `100` |
| `is_golpe` | `bool` | `true` quando `risk_level` for `"critico"` ou `"alto"` (`indice_risco >= 50`) |
| `risk_level` | `str` | `"critico"`, `"alto"`, `"medio"` ou `"baixo"` |
| `label` | `str` | `"golpe"`, `"suspeito"` ou `"seguro"` |
| `metodo` | `str` | `"gemini/<modelo>"` |
| `tipo_golpe` | `str` | Categoria detectada pela IA (fallback `"nao_identificado"`) |
| `justificativa` | `str` | Explicação em português do Brasil |
| `recomendacao` | `str` | Orientação prática de segurança |
| `indicadores` | `list[Indicador]` | Lista de objetos `{ "tipo": str, "descricao": str, "peso": int }` |
| `criado_em` | `datetime` | Timestamp de criação |

- **Erros possíveis:**
  - `404 Not Found`: `{ "detail": "Usuário não encontrado." }` (quando `user_id` é informado e não existe na tabela `users`).
  - `422 Unprocessable Entity`: erro padrão do FastAPI/Pydantic para payload inválido (ex.: `mensagem` vazia, `> 1000` caracteres, `link` sem esquema HTTP/HTTPS).
  - `503 Service Unavailable`: `{ "detail": "Não foi possível analisar a mensagem agora. Tente novamente em instantes." }` (quando `analisar_texto` levanta `GeminiIndisponivel`).

- **Exemplo (`curl`) e resposta:**

```bash
curl -X POST http://127.0.0.1:8000/analisar \
  -H "Content-Type: application/json" \
  -d '{
    "mensagem": "Correios: seu pacote foi barrado. Pague a taxa de R$ 7,43 ainda hoje.",
    "link": "https://correios-reentrega.top/rastreio",
    "user_id": null
  }'
```

```json
{
  "id": 18,
  "user_id": null,
  "mensagem": "Correios: seu pacote foi barrado. Pague a taxa de R$ 7,43 ainda hoje.",
  "link": "https://correios-reentrega.top/rastreio",
  "indice_risco": 95,
  "is_golpe": true,
  "risk_level": "critico",
  "label": "golpe",
  "metodo": "gemini/gemini-2.5-flash-lite",
  "tipo_golpe": "falsa_taxa_encomenda",
  "justificativa": "A mensagem simula cobrança de taxa dos Correios com senso de urgência e link fora do domínio oficial.",
  "recomendacao": "Não clique no link nem informe dados de cartão. Consulte o rastreio diretamente em correios.com.br.",
  "indicadores": [
    { "tipo": "dominio_falso", "descricao": "URL com domínio .top imitando os Correios.", "peso": 0 }
  ],
  "criado_em": "2026-11-29T00:10:00"
}
```

---

### 4.3 `POST /denunciar`

Registra uma denúncia em `scam_reports` com `status="pending"` ou retorna o registro existente caso já exista denúncia idêntica.

- **Status de sucesso:** `201 Created` (tanto para registro novo quanto para duplicado)
- **Body (`RequestDenuncia`):**

| Campo | Tipo | Obrigatório | Validação Pydantic |
|---|---|---|---|
| `scam_type` | `str` | Sim | `min_length=1`, `max_length=40` (normalizado com `.strip().lower()`) |
| `target_value` | `str` | Sim | `min_length=3`, `max_length=500` (normalizado com `.strip()`) |
| `category` | `Optional[str]` | Não | `max_length=120` |
| `description` | `str` | Sim | `min_length=10`, `max_length=2000` (normalizado com `.strip()`) |
| `state` | `Optional[str]` | Não | `max_length=80` |
| `anonymous` | `bool` | Não | Default `true` (gravado como `1` ou `0`) |
| `evidence_name` | `Optional[str]` | Não | `max_length=255` |

- **Resposta (`ResponseDenuncia`):**

| Campo | Tipo | Descrição |
|---|---|---|
| `id` | `int` | ID da denúncia (nova ou já existente) |
| `message` | `str` | Mensagem de confirmação ou aviso de registro prévio |
| `criado_em` | `Optional[str]` | Timestamp convertido via `str(created_at)` ou `null` |
| `duplicada` | `bool` | `false` quando inserida agora; `true` quando já existia no banco |

- **Erros possíveis:**
  - `422 Unprocessable Entity`: erro de validação Pydantic (ex.: `target_value < 3` chars ou `description < 10` chars).

- **Exemplo (`curl`) e resposta:**

```bash
curl -X POST http://127.0.0.1:8000/denunciar \
  -H "Content-Type: application/json" \
  -d '{
    "scam_type": "phishing",
    "target_value": "https://correios-reentrega.top/rastreio",
    "category": "Correios",
    "description": "Recebi SMS pedindo taxa de R$ 7,43 para liberar encomenda.",
    "state": "SP",
    "anonymous": true,
    "evidence_name": "print-sms.png"
  }'
```

```json
{
  "id": 2,
  "message": "Denúncia registrada com sucesso. Obrigado por contribuir!",
  "criado_em": "2026-11-29 00:12:00",
  "duplicada": false
}
```

---

### 4.4 `GET /alertas/dados`

Monta o feed público de alertas combinando as 200 análises mais recentes com `label == "golpe"` e as 200 denúncias mais recentes com `status == "approved"`, além dos totais gerais das tabelas `analyses` e `scam_reports`.

- **Status de sucesso:** `200 OK`
- **Parâmetros:** nenhum.
- **Regras de montagem do feed:**
  - `ativo` é `true` quando `created_at >= agora - 7 dias`.
  - Todos os itens são ordenados por `criado_em` decrescente.
  - `ativos` contém no máximo `20` itens ativos; `historico` contém no máximo `20` itens com mais de 7 dias.
  - Denúncias recebem `nivel_risco = "nao_avaliado"` e mapeamento de `scam_type` via `CATEGORIAS_DENUNCIA` (`phishing` → `"Phishing"`, `sms` → `"SMS"`, `whatsapp` → `"WhatsApp"`, `telefone` → `"Ligação telefônica"`, `falso_boleto` → `"Falso boleto"`, `golpe_pix` → `"Golpes de PIX"`, `falso_emprego` → `"Falso emprego"`, `falso_premio` → `"Falso prêmio"`, `outro`/outros → `"Outros"`).
  - Análises recebem `categoria = "Análise de mensagens"`.
  - `por_categoria` agrupa todos os itens (até `10` itens por grupo) e ordena por gravidade (`ORDEM_RISCO = ["critico", "alto", "medio", "baixo", "nao_avaliado"]`) e, em empate, por maior `total`.
- **Resposta (`AlertasFeed`):**

```json
{
  "ativos": [
    {
      "id": 18,
      "origem": "analise",
      "categoria": "Análise de mensagens",
      "nivel_risco": "critico",
      "titulo": "Padrão de golpe detectado (risco critico)",
      "descricao": "Uma mensagem analisada foi classificada como golpe com índice de risco 95/100.",
      "ativo": true,
      "criado_em": "2026-11-29T00:10:00"
    }
  ],
  "historico": [],
  "por_categoria": [
    {
      "categoria": "Análise de mensagens",
      "total": 1,
      "maior_risco": "critico",
      "itens": [ ... ]
    }
  ],
  "total_analises": 17,
  "total_denuncias": 1,
  "gerado_em": "2026-11-29T00:12:30.123456"
}
```

- **Exemplo (`curl`):**
```bash
curl http://127.0.0.1:8000/alertas/dados
```

---

### 4.5 `POST /usuarios`

Cadastra um novo usuário na tabela `users`.

- **Status de sucesso:** `201 Created`
- **Body (`UserCreate`):**

| Campo | Tipo | Obrigatório | Validação Pydantic |
|---|---|---|---|
| `nome` | `str` | Sim | `min_length=2`, `max_length=100` |
| `email` | `str` | Sim | `min_length=5`, `max_length=150` (normalizado com `.strip().lower()`) |

- **Resposta (`UserResponse`):** `{ "id": int, "nome": str, "email": str, "created_at": datetime }`
- **Erros possíveis:**
  - `409 Conflict`: `{ "detail": "Este e-mail já está cadastrado." }` (captura `IntegrityError` da restrição `UNIQUE` em `users.email`).
  - `422 Unprocessable Entity`: erro de validação de tamanho dos campos.

- **Exemplo (`curl`) e resposta:**

```bash
curl -X POST http://127.0.0.1:8000/usuarios \
  -H "Content-Type: application/json" \
  -d '{ "nome": "Mariana Souza", "email": "mariana@exemplo.com" }'
```

```json
{
  "id": 1,
  "nome": "Mariana Souza",
  "email": "mariana@exemplo.com",
  "created_at": "2026-11-29T00:14:00"
}
```

---

### 4.6 `POST /usuarios/entrar`

Localiza um usuário já cadastrado pelo e-mail para retomar o acesso ao histórico em `conta.html`.

- **Status de sucesso:** `200 OK`
- **Body (`UserLogin`):** `{ "email": str }` (`min_length=5`, `max_length=150`, normalizado com `.strip().lower()`)
- **Resposta (`UserResponse`):** `{ "id": int, "nome": str, "email": str, "created_at": datetime }`
- **Erros possíveis:**
  - `404 Not Found`: `{ "detail": "Nenhuma conta encontrada com este e-mail." }`
  - `422 Unprocessable Entity`: erro de validação de tamanho do campo.

- **Exemplo (`curl`):**

```bash
curl -X POST http://127.0.0.1:8000/usuarios/entrar \
  -H "Content-Type: application/json" \
  -d '{ "email": "mariana@exemplo.com" }'
```

---

### 4.7 `GET /usuarios/{user_id}/analises`

Lista as últimas análises associadas ao `user_id` informado, ordenadas da mais recente para a mais antiga.

- **Status de sucesso:** `200 OK`
- **Parâmetros:**
  - Path: `user_id` (`int`)
  - Query: `limite` (`int`, default `20`, mínimo `1`, máximo `100`)
- **Resposta (`list[AnaliseResumo]`):** lista de objetos com `id`, `input_type`, `content`, `score`, `risk_level`, `label`, `flags_json` e `created_at`.
- **Erros possíveis:**
  - `404 Not Found`: `{ "detail": "Usuário não encontrado." }`
  - `422 Unprocessable Entity`: quando `user_id` não é inteiro ou `limite` está fora do intervalo `1..100`.

- **Exemplo (`curl`) e resposta:**

```bash
curl "http://127.0.0.1:8000/usuarios/1/analises?limite=50"
```

```json
[
  {
    "id": 18,
    "input_type": "text_url",
    "content": "Correios: seu pacote foi barrado... https://correios-reentrega.top/rastreio",
    "score": 95,
    "risk_level": "critico",
    "label": "golpe",
    "flags_json": {
      "link_original": "https://correios-reentrega.top/rastreio",
      "justificativa": "A mensagem simula cobrança de taxa dos Correios..."
    },
    "created_at": "2026-11-29T00:10:00"
  }
]
```

---

### 4.8 `GET /health`

Retorna o estado básico da API e indica se a chave do Gemini está presente no ambiente.

- **Status de sucesso:** `200 OK`
- **Exemplo (`curl`) e resposta:**

```bash
curl http://127.0.0.1:8000/health
```

```json
{
  "status": "online",
  "api": "Sentinela Digital",
  "version": "2.1.0",
  "ia_configurada": true,
  "modelo": "gemini-2.5-flash-lite"
}
```

---

## 5. Motor de Análise com IA (`app/gemini.py`)

O módulo `app/gemini.py` implementa o único mecanismo de análise do sistema. Não há fallback heurístico local: se a IA falhar ou estiver sem chave, `analisar_texto` lança `GeminiIndisponivel` e `POST /analisar` retorna `503`.

### 5.1 Inicialização do Cliente e Execução Assíncrona

- **Dependência opcional na importação:** `from google import genai` fica em bloco `try/except`, definindo `GENAI_DISPONIVEL`. O servidor sobe mesmo sem a biblioteca, mas falha com `GeminiIndisponivel` ao tentar analisar.
- **Singleton lazy e thread-safe:** `_obter_cliente()` usa `threading.Lock()` (`_cliente_lock`) para instanciar `genai.Client` apenas na primeira chamada, configurando `HttpOptions(api_version="v1beta", timeout=timeout * 1000)` (necessário para `response_mime_type="application/json"`).
- **Chamada não bloqueante:** em [app/main.py](app/main.py#L314), `analisar_texto(texto)` é chamada via `await run_in_threadpool(analisar_texto, texto)` para não bloquear o event loop do FastAPI durante a requisição HTTP síncrona do SDK.
- **Parâmetros de geração:** `temperature=0.1`, `max_output_tokens=900`, `response_mime_type="application/json"`.

### 5.2 Prompt, Proteção Contra Prompt Injection e Parsing JSON

- **Delimitação e sanitização (`_montar_prompt`):**
  - Limita o texto analisado a `_TRECHO_MAXIMO = 1500` caracteres.
  - Serializa o conteúdo com `json.dumps(..., ensure_ascii=False)` antes de substituir `__CONTEUDO__` dentro das tags `<mensagem>...</mensagem>`. Isso impede que a entrada do usuário feche a tag XML ou quebre o bloco de instruções diretamente.
  - O `_PROMPT` instrui explicitamente o modelo a tratar o conteúdo apenas como dado e ignorar quaisquer comandos ou pedidos dentro dele.
- **Extração de JSON (`_extrair_json`):**
  - Remove eventuais cercas Markdown (` ```json ` / ` ``` `), localiza o primeiro `{` e decodifica com `json.JSONDecoder().raw_decode(...)`. Se não houver dicionário JSON válido, registra warning no log e levanta `GeminiIndisponivel`.

### 5.3 Regras de Normalização da Resposta (`_normalizar_resposta`)

1. **`_indice(valor)`:**
   - Lê `indice_risco` (ou fallbacks `probabilidade`, `score`).
   - Remove `%`, troca `,` por `.`, multiplica por `100` se o valor estiver entre `0` e `1` (fração decimal) e limita o inteiro resultante ao intervalo `0..100`.
2. **`_nivel(indice)` e limiares:**
   - O nível é **derivado matematicamente do índice** para evitar contradições com o texto do modelo:
     - `indice >= 80` (`LIMIAR_CRITICO = 80`) → `"critico"`
     - `indice >= 50` (`LIMIAR_ALTO = 50`) → `"alto"`
     - `indice >= 25` (`LIMIAR_MEDIO = 25`) → `"medio"`
     - `indice < 25` → `"baixo"`
3. **`is_golpe` e `label`:**
   - `is_golpe = nivel in ("critico", "alto")` (ou seja, `indice >= 50`).
   - `label = "golpe"` se `is_golpe`; `"suspeito"` se `indice >= 25`; `"seguro"` se `indice < 25`.
4. **Textos e recomendações padrão:**
   - `tipo_golpe`: truncado em `60` chars (padrão `"nao_identificado"`).
   - `justificativa`: truncada em `400` chars (fallback `"Análise realizada pelo modelo {modelo}."`).
   - `recomendacao`: truncada em `500` chars; caso ausente, usa o dicionário `_RECOMENDACOES[nivel]`.
5. **Indicadores (`_indicadores`):**
   - Extrai até `_MAXIMO_INDICADORES = 10` itens, normalizando `{ "tipo" (<=40), "descricao" (<=240), "peso" (0..100) }`. Se vier vazio mas houver `justificativa`, cria um indicador sintético `{"tipo": "analise_ia", "descricao": justificativa, "peso": indice}`.

### 5.4 Indisponibilidade e Proteção de Credenciais em Log

- Qualquer exceção do SDK ou falta de `GEMINI_API_KEY` levanta `GeminiIndisponivel`.
- `_resumo_erro(exc)` substitui sequências alfanuméricas de 25+ caracteres (`[A-Za-z0-9_\-]{25,}`) por `"[credencial]"` antes de registrar no logger (`logger.warning`), evitando vazamento acidental da chave em logs.

---

## 6. Frontend e Mapa de Integração com a API

### 6.1 Páginas HTML e Navegação

Todas as páginas compartilham a mesma barra de navegação superior (`navbar` com links para `analisar.html`, `alertas.html`, `denunciar.html`, `educativo.html` e `conta.html`, além do CTA `Analisar mensagem`) e rodapé institucional com aviso sobre o **MED (Mecanismo Especial de Devolução)**.

| Página | Arquivo | Responsabilidade | Integração com API |
|---|---|---|---|
| Início | [static/index.html](static/index.html) | Apresentação, **Inspetor Interativo** com 3 casos demonstrativos (`CASES`: Correios, Pix, Banco), catálogo filtrável de golpes comuns e explicação dos 4 passos | Somente local (links direcionam para `analisar.html` e `denunciar.html`) |
| Analisar | [static/analisar.html](static/analisar.html) | Formulário de texto (até 1000 chars) + link opcional, 3 botões de exemplo (`SAMPLES`), área de erro da API e card de resultado | `POST /analisar` |
| Alertas | [static/alertas.html](static/alertas.html) | Painel com 3 métricas gerais, skeleton loader, abas (`Ativos (7 dias)`, `Por categoria`, `Histórico`) e filtro por origem (`Todos`, `Análises`, `Comunidade`) | `GET /alertas/dados` |
| Denunciar | [static/denunciar.html](static/denunciar.html) | Formulário de denúncia (tipo, alvo, empresa/subcategoria, UF, relato, nome de evidência, anonimato) e card lateral de privacidade | `POST /denunciar` |
| Educativo | [static/educativo.html](static/educativo.html) | 8 guias expansíveis (`<details>`) com busca textual sem acentos e filtro por canal, além de 3 passos de emergência | Somente local |
| Minha Conta | [static/conta.html](static/conta.html) | Cadastro rápido (`nome` + `email`), reentrada por e-mail já cadastrado, cartão de perfil ativo e lista expansível de histórico | `POST /usuarios`, `POST /usuarios/entrar`, `GET /usuarios/{user_id}/analises` |

### 6.2 Sistema Visual (`static/style.css`)

- **Paleta e Tokens (`:root`, linhas 1–71):**
  - Tema escuro **"Obsidiana & Lima"**: `--bg: #0B0C0E`, `--surface: #121417`, `--surface-alt: #191C21`, `--surface-hover: #20242B`, `--border: #242830`, `--border-strong: #343A46`.
  - Texto: `--text: #F4F5F7`, `--text-secondary: #9CA3AF`.
  - Destaque principal: `--accent: #C8F542`, `--accent-hover: #D6FA6B`, `--on-accent: #0B0C0E`.
  - Níveis de risco (`data-level`):
    - `critico`: `--risk-critical: #F87171`
    - `alto`: `--risk-high: #FB923C`
    - `medio`: `--risk-medium: #FACC15`
    - `baixo`: `--risk-low: #4ADE80`
- **Tipografia:** `--font-display: "Bricolage Grotesque"`, `--font-sans: "Inter"`, `--font-mono: "JetBrains Mono"` (carregadas via Google Fonts nos `<head>`).
- **Layout e Responsividade:**
  - Container `.wrap` com `width: min(100% - (2 * var(--gutter)), var(--wrap-max))` (`1120px`).
  - Media queries principais: `960px` (empilha o Inspetor Interativo e ajusta `.steps-grid`), `900px` (layout da página Denunciar), `780px` (grid do histórico em Minha Conta), `760px` (menu hambúrguer mobile e grids de cards), `600px` e `560px` (botões em largura total e barras horizontais roláveis) e `@media (prefers-reduced-motion: reduce)` para desativar animações/transições.

### 6.3 Arquitetura do JavaScript (`static/script.js`)

O arquivo único [static/script.js](static/script.js) executa dentro de `DOMContentLoaded` e é modularizado por detecção de elementos na página (`if (analyzeForm)`, `if (alertsApp)`, `if (reportForm)`, `if (eduApp)`, `if (accountApp)`):

- **Helpers compartilhados (linhas 1–75):** `API_BASE`, `createEl()`, `getStoredUser()`, `setStoredUser()`, `clearStoredUser()`, `apiFetch()`, `extractApiError()`, `formatDatePtBr()`.
- **Persistência no navegador:** a chave `sentinela_user_v1` no `localStorage` guarda `{ id, nome, email }`. `getStoredUser()` valida se `id` é inteiro positivo; caso encontre um valor legado inválido, remove a chave automaticamente.
- **Segurança contra XSS na renderização DOM:** todo dado vindo da API (indicadores em `analisar.html`, cards em `alertas.html` e histórico em `conta.html`) é inserido exclusivamente via `document.createElement` (`createEl()`) + `textContent` + `replaceChildren()`, sem `innerHTML`.

### 6.4 Tabela de Integração Frontend ↔ Backend

| Tela / Ação | Função / Listener JS | Endpoint | Campos enviados | Campos consumidos da API | Estados: Loading / Sucesso / Vazio / Erro |
|---|---|---|---|---|---|
| **Analisar** (`analisar.html`) — Envio do formulário ou `Tentar novamente` (`?q=` pré-preenche o campo) | `runAnalysis()` | `POST /analisar` | `mensagem` (`mensagem \|\| link`), `link` (normalizado com `https://` ou `null`), `user_id` (de `localStorage` ou `null`) | `risk_level`, `indice_risco`, `tipo_golpe`, `justificativa`, `recomendacao`, `indicadores[].descricao` | **Loading:** desabilita `#analyze-submit` e exibe spinner (`Analisando...`).<br>**Sucesso:** exibe `#analyze-result` e anima `#risk-meter-fill`.<br>**Erro 404 (usuário inexistente):** limpa `localStorage` e reenvia com `user_id: null`.<br>**Erro 503 / 5xx / rede:** exibe `#api-error`.<br>**Erro 422 / 429:** exibe `#form-error`. |
| **Alertas** (`alertas.html`) — Carregamento inicial, troca de abas e filtro de origem | IIFE assíncrona inicial + `renderAlerts()` | `GET /alertas/dados` | Nenhum | `total_analises`, `total_denuncias`, `ativos[]`, `historico[]`, `por_categoria[].{categoria, itens[]}` (`nivel_risco`, `origem`, `criado_em`, `titulo`, `descricao`, `categoria`) | **Loading:** exibe `#alerts-skeleton`.<br>**Sucesso:** atualiza `#stat-*` e renderiza `#alerts-stage`.<br>**Vazio:** oculta `#alerts-stage` e exibe `#alerts-empty`.<br>**Erro:** exibe `—` nos contadores e mensagem de falha em `#alerts-empty`. |
| **Denunciar** (`denunciar.html`) — Envio do formulário | Listener `submit` em `#report-form` | `POST /denunciar` | `scam_type`, `target_value`, `category`, `description`, `state`, `anonymous`, `evidence_name` | `duplicada`, `message` | **Loading:** desabilita `#report-submit` (`Enviando...`).<br>**Sucesso (`duplicada: false`):** banner verde `#report-status` e `reportForm.reset()`.<br>**Duplicada (`duplicada: true`):** banner amarelo de aviso.<br>**Erro (422 / rede):** exibe mensagem em `#report-error`. |
| **Minha Conta** (`conta.html`) — Cadastro de perfil | Listener `submit` em `#profile-form` | `POST /usuarios` | `nome`, `email` | `id`, `nome`, `email` | **Loading:** desabilita botão submit.<br>**Sucesso (201):** salva em `localStorage`, exibe `#profile-card` e chama `loadUserHistory(id)`.<br>**Erro 409:** exibe `#profile-error` orientando usar `"Já tenho conta (entrar com e-mail)"`.<br>**Erro 422 / rede:** exibe `#profile-error`. |
| **Minha Conta** (`conta.html`) — Reentrada com e-mail já cadastrado | Listener `click` em `#login-email-btn` | `POST /usuarios/entrar` | `email` | `id`, `nome`, `email` | **Loading:** desabilita botões do formulário.<br>**Sucesso (200):** salva em `localStorage`, exibe `#profile-card` e carrega histórico.<br>**Erro 404 / 422 / rede:** exibe `#profile-error`. |
| **Minha Conta** (`conta.html`) — Carga inicial ou pós-cadastro | `loadUserHistory(userId)` | `GET /usuarios/{user_id}/analises?limite=50` | `user_id` na URL, `limite=50` | Lista de `AnaliseResumo`: `id`, `input_type`, `content`, `score`, `risk_level`, `label`, `flags_json.link_original`, `flags_json.justificativa`, `created_at` | **Loading:** texto `"Carregando histórico..."`.<br>**Sucesso:** renderiza `#history-list` expansível.<br>**Vazio:** exibe `#history-empty`.<br>**Erro 404:** limpa `localStorage` e volta para `#profile-form`.<br>**Outro erro:** exibe aviso em `#history-count`. |

---

## 7. Operação, Testes Manuais e Limitações Conhecidas

### 7.1 Fluxo de Teste Manual pela Interface

1. **Verificar saúde da API:** acesse `http://127.0.0.1:8000/health` e confirme `"status": "online"` e `"ia_configurada": true`.
2. **Criar perfil (`conta.html`):** acesse `/conta.html`, cadastre nome e e-mail inédito. Confirme que o cartão `#profile-card` aparece com o `ID` numérico do MySQL e que tentar cadastrar o mesmo e-mail novamente exibe o alerta `409`.
3. **Analisar mensagem (`analisar.html`):** acesse `/analisar.html`, clique em `"SMS dos Correios"` e envie. Verifique o diagnóstico retornado pelo Gemini (`201`) e depois retorne a `/conta.html` para confirmar que a análise aparece no histórico salvo no banco.
4. **Registrar denúncia (`denunciar.html`):** acesse `/denunciar.html`, envie uma denúncia com descrição `>= 10` caracteres. Reenvie exatamente os mesmos valores de `scam_type`, `target_value` e `description` para validar a resposta de duplicidade (`duplicada: true`).
5. **Validar feed de alertas (`alertas.html`):** acesse `/alertas.html` e confira os totais e cards vindos de `analyses` (`label = 'golpe'`) e de `scam_reports` (`status = 'approved'`).

### 7.2 Comandos SQL Úteis para Operação

Como toda denúncia entra com `status = 'pending'`, é necessário aprová-la no MySQL para que passe a aparecer nos cards de `/alertas/dados`:

```sql
USE SentinelaDigital;

-- Listar denúncias pendentes de moderação
SELECT id, scam_type, target_value, category, state, status, created_at
FROM scam_reports
WHERE status = 'pending'
ORDER BY created_at DESC;

-- Aprovar uma denúncia específica para exibição no feed público
UPDATE scam_reports
SET status = 'approved'
WHERE id = 1;

-- Consultar análises registradas recentemente
SELECT id, user_id, input_type, score, risk_level, label, created_at
FROM analyses
ORDER BY created_at DESC
LIMIT 20;
```

### 7.3 Limitações Atuais Conhecidas

- **Identificação sem senha/JWT:** as rotas `POST /usuarios` e `POST /usuarios/entrar` identificam o usuário apenas por nome e e-mail, e `GET /usuarios/{user_id}/analises` não exige token de autenticação.
- **Moderação manual no banco:** não há endpoint administrativo para listar/aprovar denúncias `pending` em `scam_reports`; a aprovação exige `UPDATE` direto no MySQL.
- **Deduplicação exata de denúncias:** `POST /denunciar` considera duplicada apenas uma denúncia em que `scam_type`, `target_value` e `description` coincidam exatamente (case-insensitive pela collation). Relatos diferentes sobre o mesmo `target_value` geram novos registros.
- **Rate limit e configurações de produção ausentes no código:** o código atual em `app/main.py` não implementa rate limiting (`429`), nem desabilita `/docs` automaticamente em produção, e o CORS inicia com `allow_origins=["*"]` quando `APP_ALLOWED_ORIGINS` não é definido.
- **Evidências apenas nominais:** o campo `evidence_name` em `denunciar.html` armazena apenas o nome do arquivo em texto (`VARCHAR(255)`), sem upload ou armazenamento de imagens/anexos.

### 7.4 Checklist Antes de Publicar em Produção

- [ ] Definir `APP_ALLOWED_ORIGINS` no `.env` com o(s) domínio(s) oficiais do frontend (removendo o wildcard `"*"`).
- [ ] Garantir usuário MySQL dedicado com privilégios restritos ao schema `SentinelaDigital` (não usar `root` sem senha).
- [ ] Proteger a chave `GEMINI_API_KEY` com restrições de cota/faturamento e monitorar erros `503`.
- [ ] Implementar autenticação real (ex.: senha/OTP/JWT) antes de expor histórico de usuários (`GET /usuarios/{user_id}/analises`) e reentrada por e-mail (`POST /usuarios/entrar`) publicamente.
- [ ] Adicionar rate limiting em `/analisar`, `/denunciar` e `/usuarios` (via proxy reverso ou middleware) para evitar abuso de cota da API Gemini e spam no banco.
- [ ] Desabilitar Swagger/ReDoc (`docs_url=None, redoc_url=None`) caso a API não deva expor documentação interativa publicamente.
- [ ] Criar fluxo ou painel autenticado de moderação para aprovar/rejeitar `scam_reports`.
