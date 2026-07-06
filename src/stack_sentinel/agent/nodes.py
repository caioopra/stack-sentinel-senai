import json
import logging

from langchain_mcp_adapters.prompts import load_mcp_prompt

from stack_sentinel.agent.state import AgentState

logger = logging.getLogger("stack_sentinel")


def _as_dict(result):
    """Normaliza o retorno da tool do adapter em dict.

    O adapter pode devolver um dict, um modelo, uma string JSON ou uma lista
    de blocos de conteudo (ex.: [{"type": "text", "text": "<json>"}]).
    """
    if isinstance(result, list):
        textos = [b.get("text", "") for b in result
                  if isinstance(b, dict) and b.get("type") == "text"]
        result = textos[0] if textos else ""
    if isinstance(result, dict):
        return result
    if isinstance(result, str):
        try:
            return json.loads(result)
        except (ValueError, TypeError):
            return {"raw": result}
    if hasattr(result, "model_dump"):
        return result.model_dump()
    return dict(result)


async def fetch_ticket_node(state: AgentState, tools_by_name) -> dict:
    ticket_id = state.get("ticket_id")
    if not ticket_id:
        return {"error": "ticket_id ausente na pergunta"}
    try:
        result = await tools_by_name["fetch_ticket_context"].ainvoke({"ticket_id": ticket_id})
    except Exception as e:
        logger.info("fetch_ticket_node erro ticket_id=%s", ticket_id)
        return {"error": f"falha ao buscar ticket: {e}"}
    logger.info("fetch_ticket_node ok ticket_id=%s", ticket_id)
    return {"context": {"ticket": _as_dict(result)}}


async def fetch_build_node(state: AgentState, tools_by_name) -> dict:
    build_id = state.get("build_id")
    if not build_id:
        return {"error": "build_id ausente na pergunta"}
    try:
        result = await tools_by_name["fetch_build_status"].ainvoke({"build_id": build_id})
    except Exception as e:
        logger.info("fetch_build_node erro build_id=%s", build_id)
        return {"error": f"falha ao buscar build: {e}"}
    logger.info("fetch_build_node ok build_id=%s", build_id)
    return {"context": {"build": _as_dict(result)}}


def dispatch_incident_node(state: AgentState) -> dict:
    return {}  # no de fan-out; nao altera o state, so ancora as arestas


async def health_node(state: AgentState, tools_by_name) -> dict:
    service = state.get("service") or "auth"
    health = await tools_by_name["fetch_service_health"].ainvoke({"service": service})
    logger.info("health_node ok service=%s", service)
    return {"context": {"health": _as_dict(health)}}


async def enrich_health_node(state: AgentState, tools_by_name) -> dict:
    ticket = (state.get("context") or {}).get("ticket")
    if not ticket:
        return {}  # nada a enriquecer; segue o fluxo
    service = ticket["service"]
    health = await tools_by_name["fetch_service_health"].ainvoke(
        {"service": service}
    )
    ctx = dict(state.get("context") or {})   # merge manual (funciona em serie)
    ctx["health"] = _as_dict(health)
    logger.info("enrich_health_node ok service=%s", service)
    return {"context": ctx}


async def docs_node(state: AgentState, client, llm) -> dict:
    async with client.session("stack-sentinel") as session:
        res = await session.read_resource("docs://severity-policy")
        policy = res.contents[0].text
        msgs = await load_mcp_prompt(
            session,
            "incident_triage",
            arguments={"user_question": state["user_input"], "available_context": policy},
        )
    # opcional: llm.invoke(msgs) para gerar a triagem; aqui guardamos a evidencia
    logger.info("docs_node ok policy_len=%d", len(policy))
    return {"context": {"policy": policy}}


def fallback_node(state: AgentState) -> dict:
    return {}  # fora do dominio; o final_answer trata de forma honesta


def final_answer_node(state: AgentState) -> dict:
    ctx = state.get("context")
    intent = state.get("intent")
    if intent == "unknown" or not ctx:
        return {"final_answer": "Fora do meu dominio ou sem contexto. Nao vou inventar dados."}
    resposta = montar_resumo(intent, ctx)
    return {"final_answer": resposta}


def montar_resumo(intent: str, ctx: dict) -> str:
    if intent == "incident" or ({"build", "health", "policy"} <= ctx.keys()):
        partes = ["Incidente (visao ampla):"]
        b = ctx.get("build")
        if b:
            partes.append(f"build no servico {b['service']} esta {b['status']} "
                          f"(branch {b['branch']}, commit {b['commit']}).")
        h = ctx.get("health")
        if h:
            partes.append(f"Saude do servico {h.get('service', '?')}: "
                          f"{h.get('status', 'unknown')}.")
        p = ctx.get("policy")
        if p:
            partes.append(f"Politica aplicavel: {p}")
        partes.append("Proximo passo: correlacionar build, saude e politica "
                      "para decidir a severidade.")
        return " ".join(partes)
    if "ticket" in ctx:
        t = ctx["ticket"]
        resumo = (f"Resumo: {t['summary']} (servico {t['service']}). "
                  f"Severidade: {t['severity']}. Status: {t['status']}. "
                  f"Proximo passo: priorizar conforme a severidade.")
        health = ctx.get("health")
        if health:
            status = health.get("status", "unknown")
            if status == "unknown":
                resumo += (f" Saude do servico {t['service']} nao pode ser confirmada "
                           f"(status unknown).")
            else:
                resumo += f" Saude do servico {t['service']}: {status}."
        return resumo
    if "build" in ctx:
        b = ctx["build"]
        return (f"Resumo: build no servico {b['service']} esta {b['status']} "
                f"(branch {b['branch']}, commit {b['commit']}). "
                f"Proximo passo: investigar o ultimo commit.")
    if "policy" in ctx:
        return f"Politica de severidade aplicavel: {ctx['policy']}"
    return "Sem contexto suficiente para responder."
