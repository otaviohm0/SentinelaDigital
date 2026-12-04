"""Script de verificação ponta a ponta das operações avançadas de BD via API FastAPI.

Executa requisições reais contra a API em execução (usando apenas a biblioteca
padrão do Python) para comprovar:
1. Status da API e da flag USE_ADVANCED_DB em GET /health;
2. Cadastro/login de usuário e consumo das Functions SQL em GET /usuarios/{id}/estatisticas;
3. Consumo da View vw_resumo_usuarios em GET /usuarios/resumo;
4. Registro transacional em POST /denunciar (disparando trigger AFTER INSERT);
5. Validação de erro controlado (400 / ROLLBACK) e moderação via Stored Procedure
   sp_moderar_denuncia em PATCH /denuncias/{id}/moderar (disparando trigger AFTER UPDATE);
6. Consumo da View vw_alertas_publicos em GET /alertas/publicos e GET /alertas/dados;
7. Conferência dos registros gravados pelas triggers em GET /auditoria/logs.

Uso:
    python scripts/testar_avaliacao_bd.py
    python scripts/testar_avaliacao_bd.py --base-url http://127.0.0.1:8000
"""

import argparse
import json
import sys
import time
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


def _requisitar(
    base_url: str,
    metodo: str,
    caminho: str,
    corpo: dict[str, Any] | None = None,
) -> tuple[int, Any]:
    """Executa uma requisição HTTP JSON e retorna (status_code, payload_decodificado)."""
    url = f"{base_url.rstrip('/')}{caminho}"
    dados = None
    headers = {"Accept": "application/json"}
    if corpo is not None:
        dados = json.dumps(corpo).encode("utf-8")
        headers["Content-Type"] = "application/json"

    req = Request(url=url, data=dados, headers=headers, method=metodo)
    try:
        with urlopen(req, timeout=15) as resp:
            conteudo = resp.read().decode("utf-8")
            return resp.status, json.loads(conteudo) if conteudo else None
    except HTTPError as exc:
        conteudo = exc.read().decode("utf-8", errors="replace")
        try:
            payload = json.loads(conteudo) if conteudo else {"detail": exc.reason}
        except json.JSONDecodeError:
            payload = {"detail": conteudo}
        return exc.code, payload
    except URLError as exc:
        raise RuntimeError(
            f"Não foi possível conectar em {url}. Certifique-se de que o uvicorn está ativo."
        ) from exc


def _exigir(condicao: bool, mensagem: str) -> None:
    """Interrompe com erro claro caso alguma verificação falhe."""
    if not condicao:
        raise AssertionError(mensagem)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Valida os endpoints do Sentinela Digital integrados ao MySQL 8+."
    )
    parser.add_argument(
        "--base-url",
        default="http://127.0.0.1:8000",
        help="URL base da API FastAPI em execução (padrão: http://127.0.0.1:8000).",
    )
    parser.add_argument(
        "--email",
        default="avaliacao.bd@sentinela.local",
        help="E-mail usado no teste de usuário/estatísticas.",
    )
    args = parser.parse_args()

    base = args.base_url.rstrip("/")
    print(f"=== Testando Sentinela Digital em {base} ===")

    # 1. Health check
    status, health = _requisitar(base, "GET", "/health")
    _exigir(status == 200, f"GET /health retornou {status}: {health}")
    bd_avancado = bool(health.get("bd_avancado_ativo"))
    print(f"[1/7] GET /health -> status={health.get('status')} | bd_avancado_ativo={bd_avancado}")
    if not bd_avancado:
        print(
            "      AVISO: USE_ADVANCED_DB=false; a API usará o fallback ORM seguro "
            "(ideal para Vercel/TiDB). Para testar Views/Procedure/Functions reais no MySQL local, "
            "defina USE_ADVANCED_DB=true no .env e reinicie o uvicorn."
        )

    # 2. Criar ou recuperar usuário para testar Functions e View de resumo
    status, usuario = _requisitar(
        base,
        "POST",
        "/usuarios",
        {"nome": "Avaliação BD", "email": args.email},
    )
    if status == 409:
        status, usuario = _requisitar(
            base,
            "POST",
            "/usuarios/entrar",
            {"email": args.email},
        )
    _exigir(status in {200, 201}, f"Falha ao obter usuário ({status}): {usuario}")
    user_id = int(usuario["id"])
    print(f"[2/7] Usuário pronto -> id={user_id} | email={usuario.get('email')}")

    # 3. Functions SQL (fn_total_analises_usuario + fn_nivel_risco_usuario)
    status, stats = _requisitar(base, "GET", f"/usuarios/{user_id}/estatisticas")
    _exigir(status == 200, f"GET /usuarios/{user_id}/estatisticas falhou ({status}): {stats}")
    print(
        "[3/7] Functions SQL -> "
        f"origem={stats.get('origem_consulta')} | "
        f"total_analises={stats.get('total_analises')} | "
        f"perfil_exposicao={stats.get('perfil_exposicao')}"
    )
    if bd_avancado:
        _exigir(
            str(stats.get("origem_consulta", "")).startswith("function:"),
            f"Esperava origem function:..., recebeu: {stats.get('origem_consulta')}",
        )

    # 4. View vw_resumo_usuarios
    status, resumo_usuarios = _requisitar(base, "GET", "/usuarios/resumo?limite=50")
    _exigir(status == 200, f"GET /usuarios/resumo falhou ({status}): {resumo_usuarios}")
    print(
        "[4/7] View vw_resumo_usuarios -> "
        f"origem={resumo_usuarios.get('origem_consulta')} | "
        f"usuarios={resumo_usuarios.get('total')}"
    )
    if bd_avancado:
        _exigir(
            resumo_usuarios.get("origem_consulta") == "view:vw_resumo_usuarios",
            f"Esperava view:vw_resumo_usuarios, recebeu: {resumo_usuarios.get('origem_consulta')}",
        )

    # 5. Criar denúncia (controle transacional + Trigger AFTER INSERT)
    marca = int(time.time())
    payload_denuncia = {
        "scam_type": "golpe_pix",
        "target_value": f"https://validacao-api-{marca}.example/pix",
        "category": "Banco Teste",
        "description": "Denúncia automatizada para validar transação, trigger e stored procedure.",
        "state": "SP",
        "anonymous": True,
    }
    status, denuncia = _requisitar(base, "POST", "/denunciar", payload_denuncia)
    _exigir(status == 201, f"POST /denunciar falhou ({status}): {denuncia}")
    report_id = int(denuncia["id"])
    print(f"[5/7] POST /denunciar -> report_id={report_id} | message={denuncia.get('message')}")

    # 6. Testar erro controlado na Stored Procedure e depois moderação válida
    status_err, resp_err = _requisitar(
        base,
        "PATCH",
        f"/denuncias/{report_id}/moderar",
        {"status": "status_invalido"},
    )
    _exigir(
        status_err == 400,
        f"Esperava HTTP 400 para status inválido, recebeu {status_err}: {resp_err}",
    )
    status_mod, moderacao = _requisitar(
        base,
        "PATCH",
        f"/denuncias/{report_id}/moderar",
        {"status": "approved"},
    )
    _exigir(status_mod == 200, f"PATCH moderar falhou ({status_mod}): {moderacao}")
    print(
        "[6/7] Stored Procedure sp_moderar_denuncia -> "
        f"status_invalido=HTTP {status_err} | "
        f"aprovada={moderacao.get('status')} | "
        f"metodo_bd={moderacao.get('metodo_bd')}"
    )
    if bd_avancado:
        _exigir(
            moderacao.get("metodo_bd") == "procedure:sp_moderar_denuncia",
            f"Esperava procedure:sp_moderar_denuncia, recebeu: {moderacao.get('metodo_bd')}",
        )

    # 7. View vw_alertas_publicos + feed /alertas/dados + Triggers em audit_logs
    status_pub, alertas_pub = _requisitar(base, "GET", "/alertas/publicos?limite=200")
    _exigir(status_pub == 200, f"GET /alertas/publicos falhou ({status_pub}): {alertas_pub}")
    ids_publicos = {int(item["id"]) for item in alertas_pub.get("alertas", [])}
    _exigir(
        report_id in ids_publicos,
        f"Denúncia aprovada id={report_id} não apareceu em GET /alertas/publicos.",
    )

    status_feed, feed = _requisitar(base, "GET", "/alertas/dados")
    _exigir(status_feed == 200, f"GET /alertas/dados falhou ({status_feed}): {feed}")

    status_logs, audit = _requisitar(base, "GET", "/auditoria/logs?limite=50")
    _exigir(status_logs == 200, f"GET /auditoria/logs falhou ({status_logs}): {audit}")
    logs_da_denuncia = [
        log for log in audit.get("logs", []) if int(log.get("registro_id", 0)) == report_id
    ]
    acoes = {log.get("acao") for log in logs_da_denuncia}
    print(
        "[7/7] View vw_alertas_publicos & Triggers audit_logs -> "
        f"origem_alertas={alertas_pub.get('origem_consulta')} | "
        f"feed_total_denuncias={feed.get('total_denuncias')} | "
        f"audit_origem={audit.get('origem_consulta')} | acoes_report={sorted(acoes)}"
    )
    if bd_avancado:
        _exigir(
            alertas_pub.get("origem_consulta") == "view:vw_alertas_publicos",
            f"Esperava view:vw_alertas_publicos, recebeu: {alertas_pub.get('origem_consulta')}",
        )
        _exigir(
            {"INSERT", "UPDATE_STATUS"}.issubset(acoes),
            f"Esperava ações INSERT e UPDATE_STATUS em audit_logs para id={report_id}, obteve: {acoes}",
        )

    print("=== Verificação concluída com sucesso! ===")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (AssertionError, RuntimeError) as exc:
        print(f"ERRO: {exc}", file=sys.stderr)
        raise SystemExit(1)
