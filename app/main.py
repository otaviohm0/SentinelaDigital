"""API FastAPI do Sentinela Digital.

Centraliza os schemas de entrada/saída (Pydantic) e os endpoints da API:
- POST /analisar: analisa mensagem/link com o Gemini e salva no MySQL.
- POST /denunciar: registra e deduplica denúncias de golpes.
- PATCH /denuncias/{report_id}/moderar: modera denúncias via Stored Procedure ou fallback ORM.
- GET /alertas/dados: monta o feed de alertas (usando a view vw_alertas_publicos quando ativa).
- GET /alertas/publicos: lista denúncias aprovadas direto da view vw_alertas_publicos.
- POST /usuarios: cadastra um usuário.
- POST /usuarios/entrar: localiza um usuário já cadastrado pelo e-mail.
- GET /usuarios/resumo: lista o resumo agregado via view vw_resumo_usuarios.
- GET /usuarios/{user_id}/analises: lista as últimas análises do usuário.
- GET /usuarios/{user_id}/estatisticas: consulta Functions SQL de total e perfil de risco.
- GET /auditoria/logs: exibe registros recentes gravados pelas triggers em audit_logs.
- GET /health: retorna o status básico da API e do modo de banco avançado.
"""

import base64
import binascii
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
import os
from pathlib import Path
import ssl
import time
from typing import Optional

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, HttpUrl, model_validator
from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text, func, select
from sqlalchemy.dialects.mysql import JSON, TINYINT
from sqlalchemy.engine import URL
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import declarative_base, sessionmaker
from starlette.concurrency import run_in_threadpool

from app.db_operations import (
    DenunciaNaoEncontradaError,
    ValidacaoModeracaoError,
    listar_audit_logs_bd,
    listar_denuncias_aprovadas,
    listar_resumo_usuarios_bd,
    moderar_denuncia_bd,
    obter_estatisticas_usuario_bd,
    usar_bd_avancado,
)
from app.gemini import (
    LIMIAR_ALTO,
    MODELO_PADRAO,
    GeminiIndisponivel,
    analisar_conteudo,
)

# Carrega as variáveis do arquivo .env na raiz do projeto (sem sobrescrever o ambiente).
load_dotenv(Path(__file__).resolve().parent.parent / ".env", override=False)

APP_NAME = os.getenv("APP_NAME", "Sentinela Digital")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", MODELO_PADRAO)

MIMES_IMAGEM_PERMITIDOS = {"image/png", "image/jpeg", "image/webp"}
MAX_IMAGEM_BYTES = 3 * 1024 * 1024  # 3 MB decodificados (mantém payload seguro na Vercel)

# ------------------------------------------------------------
# Banco de dados (MySQL assíncrono) e modelos SQLAlchemy
# ------------------------------------------------------------
def _criar_ssl_context(db_host: str) -> Optional[ssl.SSLContext]:
    """Cria contexto TLS para o asyncmy quando exigido pelo ambiente ou provedor."""
    db_ssl_ca = os.getenv("DB_SSL_CA", "").strip()
    db_ssl_env = os.getenv("DB_SSL", "").strip().lower()

    if db_ssl_env in {"false", "0", "no", "off", "disable"}:
        return None

    habilitar_ssl = (
        db_ssl_env in {"true", "1", "yes", "on", "require", "required"}
        or bool(db_ssl_ca)
    )
    if not db_ssl_env and not habilitar_ssl:
        host_limpo = db_host.strip().lower()
        eh_remoto = host_limpo not in {"", "localhost", "127.0.0.1", "::1"}
        habilitar_ssl = eh_remoto and (
            "tidbcloud.com" in host_limpo or os.getenv("VERCEL") == "1"
        )

    if not habilitar_ssl:
        return None

    ctx = ssl.create_default_context(cafile=db_ssl_ca or None)
    if not db_ssl_ca and ctx.cert_store_stats().get("x509_ca", 0) == 0:
        try:
            import certifi

            ctx.load_verify_locations(certifi.where())
        except ImportError:
            pass
    return ctx


_db_host = os.getenv("DB_HOST", "localhost")
_ssl_context = _criar_ssl_context(_db_host)
_connect_args = {"ssl": _ssl_context} if _ssl_context is not None else {}

# Monta a URL de conexão com escape seguro de usuário/senha para o driver asyncmy.
DATABASE_URL = URL.create(
    drivername="mysql+asyncmy",
    username=os.getenv("DB_USER", "root") or None,
    password=os.getenv("DB_PASSWORD", "") or None,
    host=_db_host or None,
    port=int(os.getenv("DB_PORT", "3306")),
    database=os.getenv("DB_NAME", "SentinelaDigital") or None,
    query={"charset": os.getenv("DB_CHARSET", "utf8mb4")},
)

# Engine assíncrono com verificação de conexão (pool_pre_ping) e reciclagem a cada 5 min.
engine = create_async_engine(
    DATABASE_URL,
    connect_args=_connect_args,
    pool_pre_ping=True,
    pool_recycle=300,
)

# Fábrica de sessões assíncronas usadas pelas rotas.
AsyncSessionLocal = sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

# Classe base para os modelos ORM.
Base = declarative_base()


async def get_db():
    """Dependência do FastAPI que fornece uma sessão de banco por requisição.

    Faz rollback automático em caso de erro e fecha a sessão ao final.
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


class Analysis(Base):
    """Modelo da tabela ``analyses``: guarda as análises feitas pela IA."""

    __tablename__ = "analyses"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)  # Usuário opcional
    input_type = Column(String(30), nullable=False)          # "text" ou "text_url"
    content = Column(Text, nullable=False)                   # Texto (+ link) enviado para análise
    score = Column(TINYINT(unsigned=True), nullable=False)   # Índice de risco (0 a 100)
    risk_level = Column(String(20), nullable=False)          # critico | alto | medio | baixo
    label = Column(String(30), nullable=False)               # golpe | suspeito | seguro
    flags_json = Column(JSON, nullable=False)                # Metadados, justificativa e indicadores
    created_at = Column(DateTime, server_default=func.now())


class ScamReport(Base):
    """Modelo da tabela ``scam_reports``: guarda denúncias enviadas pelos usuários."""

    __tablename__ = "scam_reports"

    id = Column(Integer, primary_key=True, autoincrement=True)
    scam_type = Column(String(40), nullable=False)           # Categoria do golpe (ex.: phishing, pix)
    target_value = Column(String(500), nullable=False)       # Alvo denunciado (link, telefone, chave)
    category = Column(String(120), nullable=True)            # Subcategoria opcional
    description = Column(Text, nullable=False)               # Relato do ocorrido
    state = Column(String(80), nullable=True)                # UF/estado opcional
    anonymous = Column(TINYINT(1), nullable=False, default=1)  # 1 = anônima, 0 = identificada
    evidence_name = Column(String(255), nullable=True)       # Nome do arquivo de evidência
    status = Column(String(30), nullable=False, default="pending")  # Status da moderação
    created_at = Column(DateTime, server_default=func.now())


class User(Base):
    """Modelo da tabela ``users``: identifica o usuário para consultar suas análises."""

    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    nome = Column(String(100), nullable=False)
    email = Column(String(150), nullable=False, unique=True)  # Único por usuário
    created_at = Column(DateTime, server_default=func.now())

# Mapeamento dos tipos de denúncia para nomes legíveis no feed de alertas.
CATEGORIAS_DENUNCIA = {
    "phishing": "Phishing",
    "sms": "SMS",
    "whatsapp": "WhatsApp",
    "telefone": "Ligação telefônica",
    "falso_boleto": "Falso boleto",
    "golpe_pix": "Golpes de PIX",
    "falso_emprego": "Falso emprego",
    "falso_premio": "Falso prêmio",
    "outro": "Outros",
}
# Ordem de gravidade usada para ordenar categorias no feed.
ORDEM_RISCO = ["critico", "alto", "medio", "baixo", "nao_avaliado"]


# ------------------------------------------------------------
# Schemas (contratos de entrada e saída da API)
# ------------------------------------------------------------
class RequestAnalise(BaseModel):
    """Corpo esperado em POST /analisar (texto, link e/ou print de tela)."""

    mensagem: Optional[str] = Field(None, max_length=1000)
    link: Optional[HttpUrl] = None
    imagem_base64: Optional[str] = Field(None, max_length=4_500_000)
    imagem_mime: Optional[str] = Field(None, max_length=32)
    user_id: Optional[int] = None

    @model_validator(mode="after")
    def validar_entrada_minima(self):
        self.mensagem = (self.mensagem or "").strip() or None
        self.imagem_base64 = (self.imagem_base64 or "").strip() or None
        self.imagem_mime = (self.imagem_mime or "").strip().lower() or None
        if not self.mensagem and not self.link and not self.imagem_base64:
            raise ValueError("Informe uma mensagem, um link ou envie um print de tela.")
        return self


class Indicador(BaseModel):
    """Indício específico identificado pela IA na mensagem."""

    tipo: str
    descricao: str
    peso: int = 0


class ResponseAnalise(BaseModel):
    """Resposta devolvida por POST /analisar."""

    id: int
    user_id: Optional[int] = None
    mensagem: str
    link: Optional[str] = None
    possui_imagem: bool = False
    texto_extraido: Optional[str] = None
    indice_risco: int
    is_golpe: bool
    risk_level: str
    label: str
    metodo: str
    tipo_golpe: str
    justificativa: str
    recomendacao: str
    indicadores: list[Indicador] = Field(default_factory=list)
    criado_em: datetime


class RequestDenuncia(BaseModel):
    """Corpo esperado em POST /denunciar."""

    scam_type: str = Field(..., min_length=1, max_length=40)
    target_value: str = Field(..., min_length=3, max_length=500)
    category: Optional[str] = Field(None, max_length=120)
    description: str = Field(..., min_length=10, max_length=2000)
    state: Optional[str] = Field(None, max_length=80)
    anonymous: bool = True
    evidence_name: Optional[str] = Field(None, max_length=255)


class ResponseDenuncia(BaseModel):
    """Resposta devolvida por POST /denunciar."""

    id: int
    message: str
    criado_em: Optional[str] = None
    duplicada: bool = False


class UserCreate(BaseModel):
    """Corpo esperado em POST /usuarios."""

    nome: str = Field(..., min_length=2, max_length=100)
    email: str = Field(..., min_length=5, max_length=150)


class UserLogin(BaseModel):
    """Corpo esperado em POST /usuarios/entrar."""

    email: str = Field(..., min_length=5, max_length=150)


class UserResponse(BaseModel):
    """Resposta devolvida por POST /usuarios."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    nome: str
    email: str
    created_at: datetime


class AnaliseResumo(BaseModel):
    """Resumo de uma análise no histórico do usuário."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    input_type: str
    content: str
    score: int
    risk_level: str
    label: str
    flags_json: Optional[dict] = None
    created_at: datetime


class AlertaItem(BaseModel):
    """Item individual exibido no feed de alertas."""

    id: int
    origem: str       # "analise" ou "denuncia"
    categoria: str
    nivel_risco: str  # critico | alto | medio | baixo | nao_avaliado
    titulo: str
    descricao: str
    ativo: bool       # True se criado nos últimos 7 dias
    criado_em: Optional[datetime] = None


class AlertaGrupo(BaseModel):
    """Agrupamento de alertas por categoria."""

    categoria: str
    total: int
    maior_risco: str
    itens: list[AlertaItem]


class AlertasFeed(BaseModel):
    """Resposta completa de GET /alertas/dados."""

    ativos: list[AlertaItem]
    historico: list[AlertaItem]
    por_categoria: list[AlertaGrupo]
    total_analises: int
    total_denuncias: int
    gerado_em: datetime


class AlertaPublicoViewItem(BaseModel):
    """Item retornado pela view ``vw_alertas_publicos``."""

    id: int
    scam_type: str
    categoria: str
    target_value: str
    empresa_imitada: Optional[str] = None
    uf: Optional[str] = None
    description: str
    anonymous: bool
    created_at: Optional[datetime] = None
    ativo_7_dias: bool


class ResponseAlertasPublicos(BaseModel):
    """Resposta de GET /alertas/publicos."""

    origem_consulta: str
    total: int
    alertas: list[AlertaPublicoViewItem]


class RequestModerarDenuncia(BaseModel):
    """Corpo esperado em PATCH /denuncias/{report_id}/moderar."""

    status: str = Field(..., description="Novo status: pending, approved ou rejected")


class ResponseModeracaoDenuncia(BaseModel):
    """Resposta devolvida após moderar uma denúncia."""

    id: int
    scam_type: str
    target_value: str
    category: Optional[str] = None
    state: Optional[str] = None
    status: str
    created_at: Optional[datetime] = None
    metodo_bd: str


class ResponseEstatisticasUsuario(BaseModel):
    """Resposta de GET /usuarios/{user_id}/estatisticas."""

    user_id: int
    nome: str
    email: str
    total_analises: int
    perfil_exposicao: str
    origem_consulta: str


class ResumoUsuarioViewItem(BaseModel):
    """Item retornado pela view ``vw_resumo_usuarios``."""

    user_id: int
    nome: str
    email: str
    cadastrado_em: Optional[datetime] = None
    total_analises: int
    total_golpes_detectados: int
    maior_score: int
    ultima_analise_em: Optional[datetime] = None
    total_denuncias_relacionadas: int


class ResponseResumoUsuarios(BaseModel):
    """Resposta de GET /usuarios/resumo."""

    origem_consulta: str
    total: int
    usuarios: list[ResumoUsuarioViewItem]


class AuditLogItem(BaseModel):
    """Registro da tabela de auditoria ``audit_logs``."""

    id: int
    tabela_afetada: str
    registro_id: int
    acao: str
    detalhe: str
    criado_em: Optional[datetime] = None


class ResponseAuditLogs(BaseModel):
    """Resposta de GET /auditoria/logs."""

    origem_consulta: str
    total: int
    logs: list[AuditLogItem]


# ------------------------------------------------------------
# App & Rotas
# ------------------------------------------------------------
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Gerencia o ciclo de vida da aplicação, liberando o pool do banco ao encerrar."""
    try:
        yield
    finally:
        await engine.dispose()


app = FastAPI(
    title=APP_NAME,
    description="API para análise e denúncia de golpes digitais",
    version="2.1.0",
    lifespan=lifespan,
)

# Libera requisições do frontend (usa APP_ALLOWED_ORIGINS do .env ou "*" em desenvolvimento).
_origens_cors = [
    o.strip() for o in os.getenv("APP_ALLOWED_ORIGINS", "*").split(",") if o.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_origens_cors,
    allow_methods=["GET", "POST", "PATCH"],
    allow_headers=["Content-Type"],
    allow_credentials=False,
)


def _decodificar_imagem_print(
    imagem_base64: Optional[str],
    imagem_mime: Optional[str],
) -> tuple[Optional[bytes], Optional[str]]:
    """Valida e decodifica um print enviado em base64 (ou data URL)."""
    if not imagem_base64:
        return None, None

    bruto = imagem_base64
    mime = imagem_mime
    if bruto.startswith("data:") and "," in bruto:
        cabecalho, bruto = bruto.split(",", 1)
        if not mime and ";" in cabecalho:
            mime = cabecalho[5:].split(";", 1)[0].strip().lower()

    if mime == "image/jpg":
        mime = "image/jpeg"
    if mime not in MIMES_IMAGEM_PERMITIDOS:
        raise HTTPException(
            status_code=400,
            detail="Formato de imagem inválido. Envie um print em PNG, JPG ou WebP.",
        )

    try:
        dados = base64.b64decode(bruto, validate=True)
    except (binascii.Error, ValueError):
        raise HTTPException(status_code=400, detail="A imagem enviada está corrompida.")

    if not dados or len(dados) > MAX_IMAGEM_BYTES:
        raise HTTPException(
            status_code=400,
            detail="O print excede o limite máximo de 3 MB.",
        )

    # Verifica os magic bytes reais para evitar arquivos mascarados.
    assinatura_valida = (
        (mime == "image/png" and dados.startswith(b"\x89PNG\r\n\x1a\n"))
        or (mime == "image/jpeg" and dados.startswith(b"\xff\xd8\xff"))
        or (mime == "image/webp" and len(dados) >= 12 and dados[:4] == b"RIFF" and dados[8:12] == b"WEBP")
    )
    if not assinatura_valida:
        raise HTTPException(
            status_code=400,
            detail="O arquivo enviado não corresponde a uma imagem PNG, JPG ou WebP válida.",
        )

    return dados, mime


@app.post("/analisar", response_model=ResponseAnalise, status_code=201)
async def analisar_mensagem(
    requisicao: RequestAnalise,
    db: AsyncSession = Depends(get_db),
):
    """Analisa texto, link e/ou print de tela via Gemini e salva o resultado no banco."""
    if requisicao.user_id is not None:
        usuario_existe = (
            await db.execute(select(User.id).where(User.id == requisicao.user_id).limit(1))
        ).first()
        if usuario_existe is None:
            raise HTTPException(status_code=404, detail="Usuário não encontrado.")

    imagem_bytes, imagem_mime = _decodificar_imagem_print(
        requisicao.imagem_base64,
        requisicao.imagem_mime,
    )
    link = str(requisicao.link) if requisicao.link else None
    partes_texto = [p for p in (requisicao.mensagem, link) if p]
    texto = " ".join(partes_texto).strip()

    inicio = time.monotonic()
    try:
        # Executa a chamada síncrona da API Gemini em thread separada para não travar o event loop.
        resultado = await run_in_threadpool(
            analisar_conteudo,
            texto,
            imagem_bytes,
            imagem_mime,
        )
    except GeminiIndisponivel:
        raise HTTPException(
            status_code=503,
            detail="Não foi possível analisar o conteúdo agora. Tente novamente em instantes.",
        )

    duracao_ms = int((time.monotonic() - inicio) * 1000)
    possui_imagem = imagem_bytes is not None
    if possui_imagem:
        input_type = "image_url" if link else ("image_text" if requisicao.mensagem else "image")
    else:
        input_type = "text_url" if link else "text"

    texto_extraido = resultado.get("texto_extraido") or None
    conteudo_salvo = texto or f"[Print de tela] {texto_extraido or 'Imagem analisada'}"

    nova_analise = Analysis(
        user_id=requisicao.user_id,
        input_type=input_type,
        content=conteudo_salvo,
        score=resultado["indice_risco"],
        risk_level=resultado["nivel_risco"],
        label=resultado["label"],
        flags_json={
            "link_original": link,
            "possui_imagem": possui_imagem,
            "imagem_mime": imagem_mime,
            "indice_risco": resultado["indice_risco"],
            "limiar_golpe": LIMIAR_ALTO,
            "modelo_usado": resultado["metodo"],
            "tipo_golpe_detectado": resultado["tipo_golpe"],
            "justificativa": resultado["justificativa"],
            "recomendacao": resultado["recomendacao"],
            "indicadores": resultado["indicadores"],
            "duracao_ms": duracao_ms,
        },
    )

    db.add(nova_analise)
    try:
        await db.commit()
        await db.refresh(nova_analise)
    except Exception:
        await db.rollback()
        raise

    return ResponseAnalise(
        id=nova_analise.id,
        user_id=nova_analise.user_id,
        mensagem=requisicao.mensagem or (texto_extraido or "[Print de tela analisado]"),
        link=link,
        possui_imagem=possui_imagem,
        texto_extraido=texto_extraido,
        indice_risco=resultado["indice_risco"],
        is_golpe=resultado["is_golpe"],
        risk_level=resultado["nivel_risco"],
        label=resultado["label"],
        metodo=resultado["metodo"],
        tipo_golpe=resultado["tipo_golpe"],
        justificativa=resultado["justificativa"],
        recomendacao=resultado["recomendacao"],
        indicadores=resultado["indicadores"],
        criado_em=nova_analise.created_at or datetime.now(),
    )


@app.post("/denunciar", response_model=ResponseDenuncia, status_code=201)
async def denunciar_golpe(
    denuncia: RequestDenuncia,
    db: AsyncSession = Depends(get_db),
):
    """Registra uma denúncia no banco; se já existir igual, retorna o registro existente."""
    tipo = denuncia.scam_type.strip().lower()
    alvo = denuncia.target_value.strip()
    descricao = denuncia.description.strip()

    # Evita duplicar denúncias idênticas (a collation utf8mb4_unicode_ci já é case-insensitive).
    existente = (
        await db.execute(
            select(ScamReport.id, ScamReport.created_at)
            .where(
                ScamReport.scam_type == tipo,
                ScamReport.target_value == alvo,
                ScamReport.description == descricao,
            )
            .limit(1)
        )
    ).first()

    if existente is not None:
        return ResponseDenuncia(
            id=existente.id,
            message="Esta denúncia já havia sido registrada. Obrigado por contribuir!",
            criado_em=str(existente.created_at) if existente.created_at else None,
            duplicada=True,
        )

    nova_denuncia = ScamReport(
        scam_type=tipo,
        target_value=alvo,
        category=denuncia.category,
        description=descricao,
        state=denuncia.state,
        anonymous=1 if denuncia.anonymous else 0,
        evidence_name=denuncia.evidence_name,
        status="pending",
    )

    db.add(nova_denuncia)
    try:
        await db.commit()
        await db.refresh(nova_denuncia)
    except Exception:
        await db.rollback()
        raise

    return ResponseDenuncia(
        id=nova_denuncia.id,
        message="Denúncia registrada com sucesso. Obrigado por contribuir!",
        criado_em=str(nova_denuncia.created_at) if nova_denuncia.created_at else None,
        duplicada=False,
    )


@app.get("/alertas/dados", response_model=AlertasFeed)
async def dados_alertas(db: AsyncSession = Depends(get_db)):
    """Monta o feed de alertas combinando análises de golpe e denúncias do banco."""
    agora = datetime.now()
    limite_ativo = agora - timedelta(days=7)

    # Busca as 200 análises de golpe e denúncias aprovadas (via vw_alertas_publicos ou ORM).
    analises = (
        await db.execute(
            select(Analysis)
            .where(Analysis.label == "golpe")
            .order_by(Analysis.created_at.desc())
            .limit(200)
        )
    ).scalars().all()
    denuncias, _ = await listar_denuncias_aprovadas(
        db,
        ScamReport,
        CATEGORIAS_DENUNCIA,
        limite=200,
    )
    total_analises = (await db.execute(select(func.count()).select_from(Analysis))).scalar_one()
    total_denuncias = (await db.execute(select(func.count()).select_from(ScamReport))).scalar_one()

    itens: list[AlertaItem] = []

    # Converte apenas análises classificadas como "golpe" em itens do feed.
    for analise in analises:
        if not analise.label or analise.label.lower() != "golpe":
            continue
        nivel = analise.risk_level if analise.risk_level in ORDEM_RISCO else "baixo"
        itens.append(
            AlertaItem(
                id=analise.id,
                origem="analise",
                categoria="Análise de mensagens",
                nivel_risco=nivel,
                titulo=f"Padrão de golpe detectado (risco {nivel})",
                descricao=(
                    "Uma mensagem analisada foi classificada como golpe "
                    f"com índice de risco {analise.score}/100."
                ),
                ativo=bool(analise.created_at and analise.created_at >= limite_ativo),
                criado_em=analise.created_at,
            )
        )

    # Converte as denúncias da comunidade em itens do feed.
    for denuncia in denuncias:
        categoria = denuncia["categoria"] or CATEGORIAS_DENUNCIA.get(
            (denuncia["scam_type"] or "").lower(),
            "Outros",
        )
        alvo_denuncia = denuncia["target_value"] or ""
        descricao = (
            f"Alvo denunciado: {alvo_denuncia[:80]} "
            "(denúncia da comunidade, sem classificação automática de risco)."
            if alvo_denuncia
            else "Denúncia registrada pela comunidade."
        )
        criado_em = denuncia["created_at"]
        itens.append(
            AlertaItem(
                id=denuncia["id"],
                origem="denuncia",
                categoria=categoria,
                nivel_risco="nao_avaliado",
                titulo=f"Denúncia registrada: {categoria}",
                descricao=descricao,
                ativo=bool(denuncia["ativo_7_dias"]),
                criado_em=criado_em,
            )
        )

    # Ordena do mais recente para o mais antigo e separa ativos (7 dias) do histórico.
    itens.sort(key=lambda item: item.criado_em or datetime.min, reverse=True)
    ativos = [item for item in itens if item.ativo][:20]
    historico = [item for item in itens if not item.ativo][:20]

    # Agrupa os itens por categoria e ordena pelo maior nível de risco encontrado.
    grupos: dict[str, list[AlertaItem]] = {}
    for item in itens:
        grupos.setdefault(item.categoria, []).append(item)

    por_categoria = [
        AlertaGrupo(
            categoria=categoria,
            total=len(lista),
            maior_risco=min(
                (item.nivel_risco for item in lista),
                key=lambda r: ORDEM_RISCO.index(r),
            ),
            itens=lista[:10],
        )
        for categoria, lista in grupos.items()
    ]
    por_categoria.sort(key=lambda g: (ORDEM_RISCO.index(g.maior_risco), -g.total))

    return AlertasFeed(
        ativos=ativos,
        historico=historico,
        por_categoria=por_categoria,
        total_analises=total_analises,
        total_denuncias=total_denuncias,
        gerado_em=agora,
    )


@app.get("/alertas/publicos", response_model=ResponseAlertasPublicos)
async def listar_alertas_publicos_view(
    limite: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
):
    """Lista denúncias aprovadas consumindo a view ``vw_alertas_publicos`` (ou fallback ORM)."""
    alertas, origem = await listar_denuncias_aprovadas(
        db,
        ScamReport,
        CATEGORIAS_DENUNCIA,
        limite=limite,
    )
    return ResponseAlertasPublicos(
        origem_consulta=origem,
        total=len(alertas),
        alertas=alertas,
    )


@app.patch("/denuncias/{report_id}/moderar", response_model=ResponseModeracaoDenuncia)
async def moderar_denuncia(
    report_id: int,
    corpo: RequestModerarDenuncia,
    db: AsyncSession = Depends(get_db),
):
    """Modera o status de uma denúncia executando ``sp_moderar_denuncia`` (ou fallback ORM)."""
    try:
        registro, metodo_bd = await moderar_denuncia_bd(
            db,
            ScamReport,
            report_id=report_id,
            novo_status=corpo.status,
        )
    except DenunciaNaoEncontradaError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValidacaoModeracaoError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return ResponseModeracaoDenuncia(**registro, metodo_bd=metodo_bd)


@app.post("/usuarios", response_model=UserResponse, status_code=201)
async def registrar_usuario(
    usuario_in: UserCreate,
    db: AsyncSession = Depends(get_db),
):
    """Cadastra um usuário; retorna 409 se o e-mail já existir."""
    usuario = User(
        nome=usuario_in.nome,
        email=usuario_in.email.strip().lower(),
    )

    db.add(usuario)
    try:
        await db.commit()
        await db.refresh(usuario)
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Este e-mail já está cadastrado.",
        )
    except Exception:
        await db.rollback()
        raise

    return usuario


@app.post("/usuarios/entrar", response_model=UserResponse)
async def entrar_usuario(
    credencial: UserLogin,
    db: AsyncSession = Depends(get_db),
):
    """Recupera um usuário já cadastrado pelo e-mail para consultar seu histórico."""
    email_normalizado = credencial.email.strip().lower()
    usuario = (
        await db.execute(select(User).where(User.email == email_normalizado).limit(1))
    ).scalar_one_or_none()
    if usuario is None:
        raise HTTPException(
            status_code=404,
            detail="Nenhuma conta encontrada com este e-mail.",
        )
    return usuario


@app.get("/usuarios/resumo", response_model=ResponseResumoUsuarios)
async def resumo_usuarios_view(
    limite: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
):
    """Retorna o resumo agregado de usuários via view ``vw_resumo_usuarios`` (ou fallback ORM)."""
    usuarios, origem = await listar_resumo_usuarios_bd(
        db,
        User,
        Analysis,
        limite=limite,
    )
    return ResponseResumoUsuarios(
        origem_consulta=origem,
        total=len(usuarios),
        usuarios=usuarios,
    )


@app.get("/usuarios/{user_id}/analises", response_model=list[AnaliseResumo])
async def listar_analises_usuario(
    user_id: int,
    limite: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    """Retorna as últimas análises realizadas pelo usuário informado."""
    usuario_existe = (
        await db.execute(select(User.id).where(User.id == user_id).limit(1))
    ).first()
    if usuario_existe is None:
        raise HTTPException(status_code=404, detail="Usuário não encontrado.")

    analises = (
        await db.execute(
            select(Analysis)
            .where(Analysis.user_id == user_id)
            .order_by(Analysis.created_at.desc())
            .limit(limite)
        )
    ).scalars().all()
    return analises


@app.get("/usuarios/{user_id}/estatisticas", response_model=ResponseEstatisticasUsuario)
async def estatisticas_usuario(
    user_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Retorna estatísticas e risco do usuário via Functions SQL (ou fallback ORM)."""
    resumo = await obter_estatisticas_usuario_bd(
        db,
        User,
        Analysis,
        user_id=user_id,
    )
    if resumo is None:
        raise HTTPException(status_code=404, detail="Usuário não encontrado.")
    return ResponseEstatisticasUsuario(**resumo)


@app.get("/auditoria/logs", response_model=ResponseAuditLogs)
async def listar_logs_auditoria(
    limite: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    """Lista os registros gravados pelas triggers de auditoria em ``audit_logs``."""
    logs, origem = await listar_audit_logs_bd(db, limite=limite)
    return ResponseAuditLogs(
        origem_consulta=origem,
        total=len(logs),
        logs=logs,
    )


@app.get("/health")
async def health_check():
    """Retorna o status atual da API, configuração da IA e modo de banco avançado."""
    return {
        "status": "online",
        "api": APP_NAME,
        "version": "2.1.0",
        "ia_configurada": bool(os.getenv("GEMINI_API_KEY")),
        "modelo": GEMINI_MODEL,
        "bd_avancado_ativo": usar_bd_avancado(),
    }


# Serve o frontend estático na raiz; registrado por último para não sobrepor as rotas da API.
STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
if STATIC_DIR.is_dir():
    app.mount("/", StaticFiles(directory=str(STATIC_DIR), html=True), name="static")
