import re

from stack_sentinel.agent.state import AgentState


def extract_ids(text: str) -> dict:
    ticket = re.search(r"TCK-\d+", text)
    build = re.search(r"BLD-\d+", text)
    return {
        "ticket_id": ticket.group() if ticket else None,
        "build_id": build.group() if build else None,
    }


def route_by_intent(state: AgentState) -> str:
    destino = {"ticket": "fetch_ticket", "build": "fetch_build", "docs": "fetch_docs"}
    return destino.get(state["intent"], "fallback")
