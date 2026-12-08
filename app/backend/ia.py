"""Genie dentro do app (Conversation API) e a justificativa da OS escrita por um modelo da Foundation Model API."""
import os

from databricks.sdk import WorkspaceClient

from .db import ws

GENIE_SPACE = os.environ.get("GENIE_SPACE_ID", "")
GENIE_TITULO = os.environ.get("GENIE_SPACE_TITULO", "Aurora · Planta ao vivo (Torre de Controle)")
LLM = os.environ.get("LLM_ENDPOINT", "databricks-gpt-6-luna")
_identidade_conversa: dict[str, str] = {}
_espaco: dict[str, str] = {}


def espaco() -> str:
    """Sem GENIE_SPACE_ID, procura pelo título entre os espaços que o service principal do app enxerga."""
    if GENIE_SPACE:
        return GENIE_SPACE
    if "id" not in _espaco:
        try:
            espacos = ws().api_client.do("GET", "/api/2.0/genie/spaces", query={"page_size": 100}).get("spaces", [])
        except Exception:  # noqa: BLE001
            return ""
        achado = next((s["space_id"] for s in espacos if (s.get("title") or "").startswith(GENIE_TITULO)), "")
        if not achado:
            return ""
        _espaco["id"] = achado
    return _espaco["id"]


def cliente(token_usuario: str | None) -> tuple[WorkspaceClient, str]:
    """Com o token do usuário (autorização do usuário no app), o Genie responde com as permissões de quem pergunta."""
    if token_usuario:
        return WorkspaceClient(host=ws().config.host, token=token_usuario, auth_type="pat"), "usuario"
    return ws(), "app"


def perguntar(pergunta: str, conversa: str | None, token_usuario: str | None) -> dict:
    if conversa and _identidade_conversa.get(conversa) == "app":
        token_usuario = None
    if token_usuario:
        try:
            return _perguntar(pergunta, conversa, token_usuario)
        except Exception:  # noqa: BLE001
            if conversa:
                raise
    return _perguntar(pergunta, conversa, None)


def _perguntar(pergunta: str, conversa: str | None, token_usuario: str | None) -> dict:
    w, ident = cliente(token_usuario)
    base = f"/api/2.0/genie/spaces/{espaco()}"
    if conversa:
        r = w.api_client.do("POST", f"{base}/conversations/{conversa}/messages", body={"content": pergunta})
        return {"conversa": conversa, "mensagem": r.get("message_id") or r.get("id"), "identidade": ident}
    r = w.api_client.do("POST", f"{base}/start-conversation", body={"content": pergunta})
    _identidade_conversa[r["conversation_id"]] = ident
    return {"conversa": r["conversation_id"], "mensagem": r["message_id"], "identidade": ident}


def resposta(conversa: str, mensagem: str, token_usuario: str | None) -> dict:
    w, _ = cliente(None if _identidade_conversa.get(conversa) == "app" else token_usuario)
    base = f"/api/2.0/genie/spaces/{espaco()}/conversations/{conversa}/messages/{mensagem}"
    m = w.api_client.do("GET", base)
    status = m.get("status")
    out = {"status": status, "texto": None, "sql": None, "descricao": None, "colunas": [], "linhas": [], "sugestoes": []}
    if status in ("FAILED", "CANCELLED", "QUERY_RESULT_EXPIRED"):
        out["texto"] = (m.get("error") or {}).get("error") or "O Genie não conseguiu responder essa pergunta."
        return out
    for a in m.get("attachments") or []:
        if a.get("text"):
            out["texto"] = a["text"].get("content")
        if a.get("query"):
            q = a["query"]
            out["sql"], out["descricao"] = q.get("query"), q.get("description")
            if status == "COMPLETED":
                try:
                    res = w.api_client.do("GET", f"{base}/attachments/{a['attachment_id']}/query-result")
                    sr = res.get("statement_response") or {}
                    out["colunas"] = [c["name"] for c in (sr.get("manifest") or {}).get("schema", {}).get("columns", [])]
                    out["linhas"] = ((sr.get("result") or {}).get("data_array") or [])[:50]
                except Exception as e:  # noqa: BLE001
                    out["descricao"] = (out["descricao"] or "") + f" (não consegui ler o resultado: {str(e)[:120]})"
        if a.get("suggested_questions"):
            out["sugestoes"] = a["suggested_questions"].get("questions", [])[:3]
    return out


def justificar(ctx: dict) -> tuple[str, str]:
    prompt = (
        "Você é o analista de confiabilidade de uma fábrica de cosméticos. Escreva em português, em no máximo 3 frases curtas e sem markdown, "
        "a justificativa de uma ordem de manutenção para o supervisor aprovar. Cite o sinal que motivou, o risco e o valor em reais que a ordem evita. "
        f"Dados: equipamento {ctx['equipamento_id']} ({ctx['equipamento_nome']}) na linha {ctx['linha_id']}; probabilidade de quebra em 7 dias pelo modelo "
        f"{ctx['prob']:.0%}; principais fatores: {ctx['fatores']}; vibração ao vivo {ctx['vib']:.2f} mm/s contra {ctx['vib_normal']:.2f} mm/s normal; "
        f"{ctx['dias_manut']:.0f} dias desde a última manutenção; hora parada da linha R$ {ctx['custo_hora']:,.0f}; quebra média de {ctx['horas_quebra']:.1f} h; "
        f"custo evitado estimado R$ {ctx['evitado']:,.0f}; ação recomendada: {ctx['acao']}."
    )
    try:
        r = ws().api_client.do("POST", f"/serving-endpoints/{LLM}/invocations",
                               body={"messages": [{"role": "user", "content": prompt}], "max_tokens": 300})
        txt = r["choices"][0]["message"]["content"]
        if isinstance(txt, list):
            txt = " ".join(p.get("text", "") for p in txt if isinstance(p, dict))
        return txt.strip(), LLM
    except Exception:  # noqa: BLE001
        texto = (f"O modelo de manutenção preditiva estima {ctx['prob']:.0%} de chance de quebra da {ctx['equipamento_id']} em 7 dias, "
                 f"com vibração ao vivo de {dec(ctx['vib'])} mm/s ({dec(ctx['vib'] / max(ctx['vib_normal'], 0.01), 1)}× o normal) e {ctx['dias_manut']:.0f} dias sem manutenção. "
                 f"Uma quebra pararia a {ctx['linha_id']} por cerca de {dec(ctx['horas_quebra'], 1)} h a R$ {brl(ctx['custo_hora'])} por hora; "
                 f"a preventiva agora evita cerca de R$ {brl(ctx['evitado'])}.")
        return texto, "deterministico"


def brl(v: float) -> str:
    return f"{v:,.0f}".replace(",", ".")


def dec(v: float, casas: int = 2) -> str:
    return f"{v:.{casas}f}".replace(".", ",")
