from functools import partial

from langgraph.graph import StateGraph, START, END
from langgraph.types import RetryPolicy, Command
from langgraph.errors import NodeError

from stack_sentinel.agent.state import AgentState
from stack_sentinel.agent.classify import classify_intent_node
from stack_sentinel.agent.routing import route_by_intent
from stack_sentinel.agent.nodes import (
    fetch_ticket_node,
    fetch_build_node,
    enrich_health_node,
    dispatch_incident_node,
    health_node,
    docs_node,
    fallback_node,
    final_answer_node,
)


policy = RetryPolicy(max_attempts=2, initial_interval=0.2, backoff_factor=2.0, jitter=True)


def health_error_handler(state: AgentState, error: NodeError) -> Command:
    # retries esgotados: registra e segue sem derrubar o run
    return Command(update={"context": {**(state.get("context") or {}),
                                       "health": {"status": "unknown"}}},
                   goto="final_answer_node")


def build_agent(client, tools_by_name, llm):
    g = StateGraph(AgentState)
    g.add_node("classify_intent", partial(classify_intent_node, llm=llm))
    g.add_node("fetch_ticket_node", partial(fetch_ticket_node, tools_by_name=tools_by_name))
    g.add_node("fetch_build_node", partial(fetch_build_node, tools_by_name=tools_by_name))
    g.add_node("enrich_health_node",
               partial(enrich_health_node, tools_by_name=tools_by_name),
               retry_policy=policy,
               timeout=3.0,               # so em no async
               error_handler=health_error_handler)
    g.add_node("dispatch_incident", dispatch_incident_node)
    g.add_node("health_node", partial(health_node, tools_by_name=tools_by_name),
               retry_policy=RetryPolicy(max_attempts=2, initial_interval=0.2))
    g.add_node("docs_node", partial(docs_node, client=client, llm=llm))
    g.add_node("fallback_node", fallback_node)
    # fan-in: agregador deferido, so roda quando todos os ramos terminam
    g.add_node("final_answer_node", final_answer_node, defer=True)

    g.add_edge(START, "classify_intent")
    g.add_conditional_edges("classify_intent", route_by_intent, {
        "fetch_ticket": "fetch_ticket_node",
        "fetch_build": "fetch_build_node",
        "fetch_docs": "docs_node",
        "incident": "dispatch_incident",
        "fallback": "fallback_node",
    })
    # o caminho de ticket passa por enrich antes do final_answer
    g.add_edge("fetch_ticket_node", "enrich_health_node")
    g.add_edge("enrich_health_node", "final_answer_node")
    # fan-out: o incidente dispara build, health e docs em paralelo
    for destino in ["fetch_build_node", "health_node", "docs_node"]:
        g.add_edge("dispatch_incident", destino)
    # fan-in: build, health e docs convergem no agregador deferido
    for origem in ["fetch_build_node", "health_node", "docs_node"]:
        g.add_edge(origem, "final_answer_node")
    g.add_edge("fallback_node", "final_answer_node")
    g.add_edge("final_answer_node", END)
    return g.compile()


def initial_state(pergunta: str) -> AgentState:
    return {
        "user_input": pergunta, "intent": None, "ticket_id": None, "build_id": None,
        "service": None, "context": {}, "error": None, "final_answer": None,
    }
