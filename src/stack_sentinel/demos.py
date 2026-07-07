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


import hashlib, math, re


# ---------- AULA 5 / DEMO 3: recuperacao contextual ----------

_DIMS = 256

# stopwords PT: termos muito comuns casam por acaso e poluem a similaridade
# lexica (ex.: "de" aproxima incidentes nao relacionados). PRODUCAO: um modelo
# de embedding real captura significado e dispensa esta lista.
_STOP = {"de", "a", "o", "no", "na", "com", "apos", "e", "do", "da",
         "os", "as", "um", "uma"}

def local_embed(texts: list[str]) -> list[list[float]]:
    # embedding didatico local, lexico, offline e deterministico.
    # PRODUCAO: troque por gemini-embedding-001, bge/sentence-transformers,
    # ou nomic-embed-text via Ollama, e ajuste _DIMS.
    vecs = []
    for t in texts:
        v = [0.0] * _DIMS
        for tok in re.findall(r"[a-z0-9]+", t.lower()):
            if tok in _STOP:
                continue
            h = int(hashlib.md5(tok.encode()).hexdigest(), 16)
            v[h % _DIMS] += 1.0
        norm = math.sqrt(sum(x * x for x in v)) or 1.0
        vecs.append([x / norm for x in v])
    return vecs


def _seed(store, tenant):
    ns = (tenant, "investigacoes", "auth")
    store.put(ns, "TCK-090", {
        "text": "erro 403 no dashboard apos alterar a role; causa cache de permissao com TTL de 15 minutos; acao invalidar cache",
        "causa": "cache de permissao, TTL 15min", "fonte": "runbook-auth"})
    store.put(ns, "TCK-101", {
        "text": "usuario recebe 403 no recurso; role sem permissao apos troca; acao revisar role",
        "causa": "role sem permissao no recurso", "fonte": "TCK-101"})
    store.put(ns, "BLD-203", {
        "text": "build falhou no passo de testes de integracao; dependencia quebrada",
        "causa": "dependencia quebrada no build", "fonte": "BLD-203"})
    store.put(ns, "UI-12", {
        "text": "botao de exportar sumiu no dashboard apos deploy de front",
        "causa": "regressao de UI", "fonte": "UI-12"})


def demo_retrieval(tenant: str):
    # index de embeddings habilita busca por significado; embed o campo "text"
    store = InMemoryStore(index={"dims": _DIMS, "embed": local_embed, "fields": ["text"]})
    _seed(store, tenant)

    query = "erro 403 depois de trocar a role"
    hits = store.search((tenant, "investigacoes", "auth"), query=query, limit=2)

    print(f"query: {query}")
    for h in hits:
        print(f"  {h.key}  score={h.score:.2f}  causa={h.value['causa']}  fonte={h.value['fonte']}")
    print("injetado no prompt: so esses top-k, com a fonte. Nao a base inteira.")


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
        (5, 3): lambda: demo_retrieval(args.tenant),
    }
    fn = demos.get((args.aula, args.demo))
    if fn is None:
        print(f"demo nao encontrada: aula={args.aula} demo={args.demo}")
        return
    fn()


if __name__ == "__main__":
    main()
