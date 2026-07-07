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


# ---------- runner ----------

def main():
    p = argparse.ArgumentParser(description="Demos do curso IA para DEVs")
    p.add_argument("--aula", type=int, required=True)
    p.add_argument("--demo", type=int, required=True)
    p.add_argument("--tenant", default="acme")
    args = p.parse_args()

    demos = {
        (5, 1): demo_session,
        # (5, 2) e (5, 3) sao adicionados nos prompts 2 e 3
    }
    fn = demos.get((args.aula, args.demo))
    if fn is None:
        print(f"demo nao encontrada: aula={args.aula} demo={args.demo}")
        return
    fn()


if __name__ == "__main__":
    main()
