# Sentinela Digital

Aplicação full-stack para analisar mensagens e links suspeitos com IA (Google Gemini), registrar denúncias de golpes e acompanhar alertas da comunidade. O backend é uma API FastAPI assíncrona conectada ao MySQL que também serve o frontend estático (`static/`) na raiz.

## Arquitetura

```text
Navegador (static/) -> FastAPI (app/main.py) -> app/gemini.py (Gemini) -> SQLAlchemy/asyncmy -> MySQL
```

## Como rodar

### 1. Pré-requisitos
- Python 3.12+ (ambiente configurado para 3.13)
- MySQL 8+ em execução
- Chave da API Gemini (`GEMINI_API_KEY`, obrigatória para analisar mensagens)
- MySQL Workbench ou cliente CLI (opcional)

### 2. Ambiente virtual e dependências
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 3. Banco de dados
Execute o script [database.sql](database.sql) no **MySQL Workbench** (ou CLI MySQL) para criar o banco `SentinelaDigital`, as tabelas (`users`, `analyses`, `scam_reports`) e seus índices. A API não cria tabelas automaticamente na subida.

### 4. Variáveis de ambiente (`.env`)
Copie [.env.example](.env.example) para `.env` na raiz do projeto (não versionado; listado no `.gitignore`) e preencha suas credenciais. Variáveis lidas pelo código:

| Variável | Obrigatória | Padrão | Descrição |
|---|---|---|---|
| `GEMINI_API_KEY` | sim | — | chave da API Gemini |
| `DB_HOST` | sim | `localhost` | host do MySQL |
| `DB_PORT` | não | `3306` | porta do MySQL |
| `DB_USER` | sim | `root` | usuário do MySQL |
| `DB_PASSWORD` | depende do MySQL | `""` | senha do MySQL |
| `DB_NAME` | sim | `SentinelaDigital` | nome do banco |
| `DB_CHARSET` | não | `utf8mb4` | charset da conexão `asyncmy` |
| `APP_NAME` | não | `Sentinela Digital` | nome da aplicação |
| `APP_ALLOWED_ORIGINS` | não | `*` | origens CORS separadas por vírgula |
| `GEMINI_MODEL` | não | `gemini-2.5-flash-lite` | modelo Gemini utilizado |
| `GEMINI_TIMEOUT` | não | `30` | timeout em segundos (mínimo `5`) |

`GEMINI_API_KEY` é **obrigatória**: é o único mecanismo de análise. Sem a chave, ou se a API falhar, `POST /analisar` responde **503** e nada é gravado no banco.

### 5. Executando
```powershell
.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```
- Aplicação web (frontend): `http://127.0.0.1:8000/`
- Documentação interativa da API: `http://127.0.0.1:8000/docs`
- Health check: `http://127.0.0.1:8000/health`

## Estrutura do projeto

- `app/main.py` — aplicação FastAPI, conexão/modelos MySQL, schemas Pydantic, endpoints REST e entrega de `static/`.
- `app/gemini.py` — integração com o Gemini, prompt anti-injection e normalização da resposta.
- `static/` — frontend HTML/CSS/JS puro (`index.html`, `analisar.html`, `alertas.html`, `denunciar.html`, `educativo.html`, `conta.html`, `style.css`, `script.js`).
- `database.sql` — script DDL do banco MySQL.
- `.env.example` e `requirements.txt` — modelo de configuração e dependências Python.
- `DOCUMENTACAO.md` — documentação técnica completa ponta a ponta.

## API

| Método | Rota | Função |
|---|---|---|
| POST | `/analisar` | analisa a mensagem/link com a IA e grava em `analyses` (`201`) |
| POST | `/denunciar` | registra denúncia em `scam_reports` com deduplicação (`201`) |
| GET | `/alertas/dados` | feed de alertas montado a partir do banco (`200`) |
| POST | `/usuarios` | cadastra usuário (`201`; `409` se o e-mail já existe) |
| POST | `/usuarios/entrar` | localiza usuário já cadastrado pelo e-mail (`200`; `404` se não existir) |
| GET | `/usuarios/{user_id}/analises` | lista as últimas análises do usuário (`200`; `404` se não existir) |
| GET | `/health` | status básico da API e disponibilidade da IA (`200`) |

### Contrato de `POST /analisar`

Requisição:
```json
{
  "mensagem": "texto de 1 a 1000 caracteres",
  "link": "https://exemplo.com (opcional)",
  "user_id": 1
}
```

Resposta `201`:
```json
{
  "id": 12,
  "user_id": 1,
  "mensagem": "...",
  "link": null,
  "indice_risco": 95,
  "is_golpe": true,
  "risk_level": "critico",
  "label": "golpe",
  "metodo": "gemini/gemini-2.5-flash-lite",
  "tipo_golpe": "phishing_bancario",
  "justificativa": "...",
  "recomendacao": "...",
  "indicadores": [{ "tipo": "urgencia", "descricao": "...", "peso": 0 }],
  "criado_em": "2026-11-23T18:18:09"
}
```

- A análise é feita exclusivamente pela IA; `metodo` informa o modelo usado.
- `indice_risco` (`0`–`100`) é um **índice de risco**, não uma probabilidade estatística.
- Níveis: `critico` (`>=80`), `alto` (`>=50`), `medio` (`>=25`) e `baixo` (`<25`).

## Falha da IA

Sem chave, sem conexão ou com erro/limite da API, `POST /analisar` responde **503** com `{ "detail": "Não foi possível analisar a mensagem agora. Tente novamente em instantes." }`. Nada é gravado e nenhum resultado aproximado é devolvido.

## Solução de problemas

| Sintoma | Causa provável | O que fazer |
|---|---|---|
| `503` em `/analisar` | IA sem chave, sem rede ou recusando | conferir `GEMINI_API_KEY`, `GEMINI_MODEL` e o log |
| `Unknown database` | banco não criado | executar `database.sql` |
| `Invalid requirement` no pip | `requirements.txt` com BOM | salvar o arquivo em UTF-8 sem BOM |

## Observação de encoding

Todos os arquivos devem ser salvos em **UTF-8 sem BOM**.
