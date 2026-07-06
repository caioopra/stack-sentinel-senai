import re

from stack_sentinel.agent.state import AgentState


def extract_ids(text: str) -> dict:
    ticket = re.search(r"TCK-\d+", text)
    build = re.search(r"BLD-\d+", text)
    return {
        "ticket_id": ticket.group() if ticket else None,
        "build_id": build.group() if build else None,
    }


def extract_service(text: str) -> str | None:
    m = re.search(r"\b(auth|billing)\b", text)
    return m.group(1) if m else None


def route_by_intent(state: AgentState) -> str:
    destino = {
        "ticket": "fetch_ticket", "build": "fetch_build",
        "docs": "fetch_docs", "incident": "incident",
    }
    return destino.get(state["intent"], "fallback")
