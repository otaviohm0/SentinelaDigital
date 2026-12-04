"""Operações avançadas de banco de dados (MySQL 8+) com fallback seguro via ORM.

Encapsula o consumo de Views, Stored Procedures, Functions e logs de auditoria
definidos em ``database/avaliacao_bd.sql``. Quando a variável de ambiente
``USE_ADVANCED_DB`` está desativada (padrão na Vercel / TiDB Cloud Serverless)
ou quando algum objeto avançado não existe no banco conectado, as funções
executam automaticamente o equivalente via SQLAlchemy ORM sem quebrar a API.
"""

from datetime import datetime, timedelta
import logging
import os
from typing import Optional

from sqlalchemy import case, func, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

STATUS_MODERACAO_VALIDOS = {"pending", "approved", "rejected"}
# Códigos MySQL/TiDB que indicam objeto ausente, não suportado ou privilégio ausente:
# 1105: Unknown/unsupported feature (ex.: TiDB Cloud), 1146: Table/View doesn't exist,
# 1305: PROCEDURE/FUNCTION does not exist, 1356: View invalid, 1370: execute command denied.
CODIGOS_FALLBACK_BD = {1105, 1146, 1305, 1356, 1370}


class DenunciaNaoEncontradaError(Exception):
    """Erro de domínio quando a denúncia solicitada não existe."""


class ValidacaoModeracaoError(Exception):
    """Erro de domínio quando os parâmetros de moderação são inválidos."""


def usar_bd_avancado() -> bool:
    """Retorna True somente quando ``USE_ADVANCED_DB`` estiver explicitamente ativo."""
    valor = os.getenv("USE_ADVANCED_DB", "false").strip().lower()
    return valor in {"true", "1", "yes", "on"}


def _codigo_erro_mysql(exc: Exception) -> Optional[int]:
    """Extrai o código numérico do erro retornado pelo driver asyncmy, se existir."""
    orig = getattr(exc, "orig", None)
    args = getattr(orig, "args", None) if orig is not None else getattr(exc, "args", None)
    if args and isinstance(args[0], int):
        return args[0]
    return None


def _deve_fazer_fallback(exc: SQLAlchemyError) -> bool:
    """Indica se o erro SQL deve acionar o fallback ORM transparente."""
    codigo = _codigo_erro_mysql(exc)
    if codigo in CODIGOS_FALLBACK_BD:
        return True
    msg = str(getattr(exc, "orig", exc)).lower()
    termos_ausencia = (
        "doesn't exist",
        "does not exist",
        "unknown procedure",
        "not supported",
        "execute command denied",
    )
    return any(termo in msg for termo in termos_ausencia)


def _classificar_nivel_risco_perfil(total: int, golpes: int, max_score: int) -> str:
    """Replica em Python a regra da function SQL ``fn_nivel_risco_usuario``."""
    if total == 0:
        return "sem_historico"
    if max_score >= 80 or golpes >= 3:
        return "exposicao_critica"
    if max_score >= 50 or golpes >= 1:
        return "exposicao_alta"
    if max_score >= 25:
        return "exposicao_moderada"
    return "exposicao_baixa"


async def listar_denuncias_aprovadas(
    db: AsyncSession,
    scam_report_model,
    categorias_mapa: dict[str, str],
    limite: int = 200,
) -> tuple[list[dict], str]:
    """Lista denúncias aprovadas via view ``vw_alertas_publicos`` ou fallback ORM."""
    if usar_bd_avancado():
        try:
            resultado = await db.execute(
                text(
                    """
                    SELECT
                        id,
                        scam_type,
                        categoria,
                        target_value,
                        empresa_imitada,
                        uf,
                        description,
                        anonymous,
                        created_at,
                        ativo_7_dias
                    FROM vw_alertas_publicos
                    ORDER BY created_at DESC
                    LIMIT :limite
                    """
                ),
                {"limite": limite},
            )
            linhas = resultado.mappings().all()
            registros = [
                {
                    "id": int(row["id"]),
                    "scam_type": row["scam_type"],
                    "categoria": row["categoria"],
                    "target_value": row["target_value"],
                    "empresa_imitada": row["empresa_imitada"],
                    "uf": row["uf"],
                    "description": row["description"],
                    "anonymous": bool(row["anonymous"]),
                    "created_at": row["created_at"],
                    "ativo_7_dias": bool(row["ativo_7_dias"]),
                }
                for row in linhas
            ]
            return registros, "view:vw_alertas_publicos"
        except SQLAlchemyError as exc:
            await db.rollback()
            if not _deve_fazer_fallback(exc):
                raise
            logger.warning("Fallback para ORM ao consultar vw_alertas_publicos: %s", exc)

    limite_ativo = datetime.now() - timedelta(days=7)
    denuncias = (
        await db.execute(
            select(scam_report_model)
            .where(scam_report_model.status == "approved")
            .order_by(scam_report_model.created_at.desc())
            .limit(limite)
        )
    ).scalars().all()

    registros = [
        {
            "id": int(d.id),
            "scam_type": d.scam_type,
            "categoria": categorias_mapa.get((d.scam_type or "").lower(), "Outros"),
            "target_value": d.target_value,
            "empresa_imitada": d.category,
            "uf": d.state,
            "description": d.description,
            "anonymous": bool(d.anonymous),
            "created_at": d.created_at,
            "ativo_7_dias": bool(d.created_at and d.created_at >= limite_ativo),
        }
        for d in denuncias
    ]
    return registros, "orm:scam_reports"


async def listar_resumo_usuarios_bd(
    db: AsyncSession,
    user_model,
    analysis_model,
    limite: int = 50,
) -> tuple[list[dict], str]:
    """Lista o resumo por usuário via view ``vw_resumo_usuarios`` ou fallback ORM."""
    if usar_bd_avancado():
        try:
            resultado = await db.execute(
                text(
                    """
                    SELECT
                        user_id,
                        nome,
                        email,
                        cadastrado_em,
                        total_analises,
                        total_golpes_detectados,
                        maior_score,
                        ultima_analise_em,
                        total_denuncias_relacionadas
                    FROM vw_resumo_usuarios
                    ORDER BY total_analises DESC, user_id ASC
                    LIMIT :limite
                    """
                ),
                {"limite": limite},
            )
            linhas = resultado.mappings().all()
            registros = [
                {
                    "user_id": int(row["user_id"]),
                    "nome": row["nome"],
                    "email": row["email"],
                    "cadastrado_em": row["cadastrado_em"],
                    "total_analises": int(row["total_analises"] or 0),
                    "total_golpes_detectados": int(row["total_golpes_detectados"] or 0),
                    "maior_score": int(row["maior_score"] or 0),
                    "ultima_analise_em": row["ultima_analise_em"],
                    "total_denuncias_relacionadas": int(row["total_denuncias_relacionadas"] or 0),
                }
                for row in linhas
            ]
            return registros, "view:vw_resumo_usuarios"
        except SQLAlchemyError as exc:
            await db.rollback()
            if not _deve_fazer_fallback(exc):
                raise
            logger.warning("Fallback para ORM ao consultar vw_resumo_usuarios: %s", exc)

    golpe_expr = case((analysis_model.label == "golpe", 1), else_=0)
    consulta = (
        select(
            user_model.id.label("user_id"),
            user_model.nome,
            user_model.email,
            user_model.created_at.label("cadastrado_em"),
            func.count(analysis_model.id).label("total_analises"),
            func.coalesce(func.sum(golpe_expr), 0).label("total_golpes_detectados"),
            func.coalesce(func.max(analysis_model.score), 0).label("maior_score"),
            func.max(analysis_model.created_at).label("ultima_analise_em"),
        )
        .outerjoin(analysis_model, analysis_model.user_id == user_model.id)
        .group_by(user_model.id, user_model.nome, user_model.email, user_model.created_at)
        .order_by(func.count(analysis_model.id).desc(), user_model.id.asc())
        .limit(limite)
    )
    linhas = (await db.execute(consulta)).mappings().all()
    registros = [
        {
            "user_id": int(row["user_id"]),
            "nome": row["nome"],
            "email": row["email"],
            "cadastrado_em": row["cadastrado_em"],
            "total_analises": int(row["total_analises"] or 0),
            "total_golpes_detectados": int(row["total_golpes_detectados"] or 0),
            "maior_score": int(row["maior_score"] or 0),
            "ultima_analise_em": row["ultima_analise_em"],
            "total_denuncias_relacionadas": 0,
        }
        for row in linhas
    ]
    return registros, "orm:users+analyses"


async def moderar_denuncia_bd(
    db: AsyncSession,
    scam_report_model,
    report_id: int,
    novo_status: str,
) -> tuple[dict, str]:
    """Modera denúncia via ``CALL sp_moderar_denuncia`` ou transação ORM explícita."""
    if report_id <= 0:
        raise ValidacaoModeracaoError("ID da denúncia inválido: informe um inteiro positivo.")

    status_norm = (novo_status or "").strip().lower()
    if status_norm not in STATUS_MODERACAO_VALIDOS:
        raise ValidacaoModeracaoError("Status inválido: utilize pending, approved ou rejected.")

    if usar_bd_avancado():
        try:
            resultado = await db.execute(
                text("CALL sp_moderar_denuncia(:report_id, :novo_status)"),
                {"report_id": report_id, "novo_status": status_norm},
            )
            linhas = resultado.mappings().all()
            resultado.close()
            await db.commit()
            if not linhas:
                raise DenunciaNaoEncontradaError("Denúncia não encontrada na tabela scam_reports.")
            row = linhas[0]
            return (
                {
                    "id": int(row["id"]),
                    "scam_type": row["scam_type"],
                    "target_value": row["target_value"],
                    "category": row["category"],
                    "state": row["state"],
                    "status": row["status"],
                    "created_at": row["created_at"],
                },
                "procedure:sp_moderar_denuncia",
            )
        except DenunciaNaoEncontradaError:
            raise
        except SQLAlchemyError as exc:
            await db.rollback()
            codigo = _codigo_erro_mysql(exc)
            msg_bruta = str(getattr(exc, "orig", exc))
            if codigo == 1644:
                if "não encontrada" in msg_bruta.lower():
                    raise DenunciaNaoEncontradaError(
                        "Denúncia não encontrada na tabela scam_reports."
                    ) from exc
                raise ValidacaoModeracaoError(msg_bruta) from exc
            if not _deve_fazer_fallback(exc):
                raise
            logger.warning("Fallback para ORM ao chamar sp_moderar_denuncia: %s", exc)

    try:
        denuncia = (
            await db.execute(
                select(scam_report_model)
                .where(scam_report_model.id == report_id)
                .limit(1)
            )
        ).scalar_one_or_none()

        if denuncia is None:
            raise DenunciaNaoEncontradaError("Denúncia não encontrada na tabela scam_reports.")

        denuncia.status = status_norm
        await db.commit()
        await db.refresh(denuncia)
        return (
            {
                "id": int(denuncia.id),
                "scam_type": denuncia.scam_type,
                "target_value": denuncia.target_value,
                "category": denuncia.category,
                "state": denuncia.state,
                "status": denuncia.status,
                "created_at": denuncia.created_at,
            },
            "orm:scam_reports",
        )
    except DenunciaNaoEncontradaError:
        raise
    except Exception:
        await db.rollback()
        raise


async def obter_estatisticas_usuario_bd(
    db: AsyncSession,
    user_model,
    analysis_model,
    user_id: int,
) -> Optional[dict]:
    """Obtém total de análises e perfil de exposição via Functions SQL ou fallback ORM."""
    usuario = (
        await db.execute(select(user_model).where(user_model.id == user_id).limit(1))
    ).scalar_one_or_none()
    if usuario is None:
        return None

    if usar_bd_avancado():
        try:
            resultado = await db.execute(
                text(
                    """
                    SELECT
                        fn_total_analises_usuario(:user_id) AS total_analises,
                        fn_nivel_risco_usuario(:user_id) AS perfil_exposicao
                    """
                ),
                {"user_id": user_id},
            )
            linha = resultado.mappings().first()
            if linha is not None:
                return {
                    "user_id": int(usuario.id),
                    "nome": usuario.nome,
                    "email": usuario.email,
                    "total_analises": int(linha["total_analises"] or 0),
                    "perfil_exposicao": str(linha["perfil_exposicao"] or "sem_historico"),
                    "origem_consulta": "function:fn_total_analises_usuario+fn_nivel_risco_usuario",
                }
        except SQLAlchemyError as exc:
            await db.rollback()
            if not _deve_fazer_fallback(exc):
                raise
            logger.warning("Fallback para ORM ao chamar functions de usuário: %s", exc)

    golpe_expr = case((analysis_model.label == "golpe", 1), else_=0)
    resumo = (
        await db.execute(
            select(
                func.count(analysis_model.id).label("total_analises"),
                func.coalesce(func.sum(golpe_expr), 0).label("total_golpes"),
                func.coalesce(func.max(analysis_model.score), 0).label("max_score"),
            ).where(analysis_model.user_id == user_id)
        )
    ).mappings().one()

    total_analises = int(resumo["total_analises"] or 0)
    total_golpes = int(resumo["total_golpes"] or 0)
    max_score = int(resumo["max_score"] or 0)

    return {
        "user_id": int(usuario.id),
        "nome": usuario.nome,
        "email": usuario.email,
        "total_analises": total_analises,
        "perfil_exposicao": _classificar_nivel_risco_perfil(
            total_analises,
            total_golpes,
            max_score,
        ),
        "origem_consulta": "orm:analyses",
    }


async def listar_audit_logs_bd(
    db: AsyncSession,
    limite: int = 20,
) -> tuple[list[dict], str]:
    """Lista registros recentes gravados pelas triggers em ``audit_logs``."""
    if not usar_bd_avancado():
        return [], "desativado"

    try:
        resultado = await db.execute(
            text(
                """
                SELECT
                    id,
                    tabela_afetada,
                    registro_id,
                    acao,
                    detalhe,
                    criado_em
                FROM audit_logs
                ORDER BY id DESC
                LIMIT :limite
                """
            ),
            {"limite": limite},
        )
        linhas = resultado.mappings().all()
        logs = [
            {
                "id": int(row["id"]),
                "tabela_afetada": row["tabela_afetada"],
                "registro_id": int(row["registro_id"]),
                "acao": row["acao"],
                "detalhe": row["detalhe"],
                "criado_em": row["criado_em"],
            }
            for row in linhas
        ]
        return logs, "table:audit_logs"
    except SQLAlchemyError as exc:
        await db.rollback()
        if not _deve_fazer_fallback(exc):
            raise
        logger.warning("Tabela audit_logs indisponível para leitura: %s", exc)
        return [], "indisponivel"
