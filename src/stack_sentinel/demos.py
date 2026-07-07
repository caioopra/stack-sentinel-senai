import argparse
import operator
from typing import Annotated, TypedDict

from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver


# ---------- AULA 5 / DEMO 1: memoria de sessao ----------

class SessionState(TypedDict):
    user_input: str
    history: Annotated[list, operator.add]   # acumulador append-only


def _record(state: SessionState) -> dict:
    return {"history": [f"anotado: {state['user_input']}"]}


def _build_session_app():
    g = StateGraph(SessionState)
    g.add_node("record", _record)
    g.add_edge(START, "record")
    g.add_edge("record", END)
    return g.compile(checkpointer=InMemorySaver())


def demo_session():
    app = _build_session_app()

    cfg = {"configurable": {"thread_id": "inv-42"}}
    app.invoke({"user_input": "investigar TCK-101"}, cfg)
    print("historico apos turno 1 (thread inv-42):",
          app.get_state(cfg).values["history"])

    app.invoke({"user_input": "resuma o que sabemos ate agora"}, cfg)
    print("historico apos turno 2 (mesma thread inv-42):",
          app.get_state(cfg).values["history"])

    cfg_novo = {"configurable": {"thread_id": "inv-99"}}
    app.invoke({"user_input": "resuma o que sabemos ate agora"}, cfg_novo)
    print("historico da thread NOVA (inv-99):",
          app.get_state(cfg_novo).values["history"])


from langgraph.store.memory import InMemoryStore


# ---------- AULA 5 / DEMO 2: isolamento por tenant ----------

def demo_persistent(tenant: str):
    store = InMemoryStore()

    # grava uma investigacao do tenant acme, no namespace (tenant, area, servico)
    store.put(("acme", "investigacoes", "auth"), "TCK-101", {
        "text": "erro 403 no dashboard apos troca de role; acao invalidar cache",
        "causa": "cache de permissao apos troca de role",
        "acao": "invalidar cache de permissao",
    })
    print("gravado em namespace ('acme','investigacoes','auth') key=TCK-101")

    # le a partir do tenant informado por --tenant (sem query = lista o namespace)
    hits = store.search((tenant, "investigacoes", "auth"), limit=5)
    print(f"busca do tenant '{tenant}':", [h.key for h in hits])
    if not hits:
        print(f"tenant '{tenant}' nao ve a memoria de acme: isolamento por namespace")


# ---------- runner ----------

def main():
    p = argparse.ArgumentParser(description="Demos do curso IA para DEVs")
    p.add_argument("--aula", type=int, required=True)
    p.add_argument("--demo", type=int, required=True)
    p.add_argument("--tenant", default="acme")
    args = p.parse_args()

    demos = {
        (5, 1): demo_session,
        (5, 2): lambda: demo_persistent(args.tenant),
        # (5, 3) e adicionado no prompt 3
    }
    fn = demos.get((args.aula, args.demo))
    if fn is None:
        print(f"demo nao encontrada: aula={args.aula} demo={args.demo}")
        return
    fn()


if __name__ == "__main__":
    main()
