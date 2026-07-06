# stack-sentinel

Hub de investigação técnica para devs. Serviço mockado (FastAPI), tools tipadas,
um MCP Server e os primeiros nós de um agente em LangGraph.

O código vive no pacote `src/stack_sentinel/`.

## Rodar

```bash
uv run uvicorn stack_sentinel.mock.api:app --port 8000   # sobe a mock API (necessária p/ as tools/resource)
uv run mcp dev src/stack_sentinel/mcp_server/server.py   # abre o MCP Inspector pra chamar a tool
uv run pytest                                            # roda os testes
```

Os testes sobem a mock API sozinhos (uvicorn em background), então
`uv run pytest` passa verde sem precisar subir nada manualmente.

A base da API usada pelas tools vem de `STACK_SENTINEL_API`
(default `http://localhost:8000`).

## Demos da Aula 2

```bash
uv run mcp dev src/stack_sentinel/mcp_server/server.py   # Demo 1: Inspector (Resources/Prompts)
uv run python -m stack_sentinel.agent.graph_min          # Demo 2: grafo mínimo
uv run pytest tests/test_classify.py -v                  # Demo 3: classify com FakeLLM
uv run pytest                                            # tudo verde
```

- **Demo 1** — `stack_sentinel/mcp_server/server.py` expõe a tool `fetch_build_status`, o resource
  `docs://severity-policy` e o prompt `incident_triage` (precisa da mock API no ar).
- **Demo 2** — `stack_sentinel/agent/graph_min.py`: grafo mínimo do LangGraph (`START → echo → END`)
  que imprime o state final.
- **Demo 3** — `classify_intent_node` (em `stack_sentinel/agent/classify.py`) usa structured output
  (`IntentResult`) pra classificar a intenção. Os testes injetam o `FakeClassifier`
  (`stack_sentinel/agent/fakes.py`), que espelha a interface do chat model real, sem exigir chave de API.

## Demos da Aula 3

A mock API precisa estar no ar (deixe rodando num terminal):

```bash
uv run uvicorn stack_sentinel.mock.api:app --port 8000   # sobe a mock API (deixe rodando)
uv run pytest tests/test_routing.py -v                   # Demo: qual rota o agente escolhe
uv run pytest tests/test_fetch_nodes.py -v               # Demo: node consultando via MCP
uv run python -m stack_sentinel.agent.demo               # Demo: incidente ponta a ponta
uv run pytest                                            # tudo verde
```

- **Routing** — `stack_sentinel/agent/routing.py`: `extract_ids` (regex de `TCK-\d+`/`BLD-\d+`)
  e `route_by_intent` (intenção → nó, com `fallback`). O `classify_intent_node` passou a
  devolver a intenção **e** os ids num passo só.
- **Fetch nodes** — `stack_sentinel/agent/nodes.py`: nós assíncronos que pegam a tool pelo nome
  em `tools_by_name` (tools do MCP já convertidas pelo `langchain-mcp-adapters`) e a invocam.
  Nenhum nó monta JSON-RPC na mão; id ausente vira erro controlado no state.
- **Grafo** — `stack_sentinel/agent/graph.py` (`build_agent`): `classify → rota condicional →
  fetch_ticket | fetch_build | docs | fallback → final_answer`. O `docs_node` lê o resource
  `docs://severity-policy` e carrega o prompt `incident_triage` pela sessão do adapter.
- **Ponta a ponta** — `stack_sentinel/agent/demo.py` sobe o MCP Server via stdio, monta o grafo
  com o `FakeClassifier` (determinístico) e roda as 4 perguntas do cenário, com fallback honesto
  na pergunta fora do domínio.

### LLM real (opcional)

Em produção, no lugar do `FakeClassifier`, injeta-se um chat model de verdade —
o `classify_intent_node` não muda, só muda quem é o `llm`:

```python
from langchain.chat_models import init_chat_model
llm = init_chat_model("google_genai:gemini-2.5-flash")  # Gemini free tier
# ou
from langchain_ollama import ChatOllama
llm = ChatOllama(model="llama3.1")                       # Ollama local
```

## Demos da Aula 4

A mock API precisa estar no ar (deixe rodando num terminal):

```bash
uv run uvicorn stack_sentinel.mock.api:app --port 8000   # sobe a mock API (deixe rodando)
uv run pytest tests/test_health_tool.py -v               # Demo 1: tool MCP resiliente
uv run python -m stack_sentinel.agent.demo               # Demos 2 e 3: enriquecimento + incidente paralelo
uv run pytest                                            # tudo verde
```

- **Demo 1 — tool resiliente** — `fetch_service_health` (em `mcp_server/server.py`) usa um cliente
  httpx compartilhado com pool e timeouts granulares (`tools/http.py`) e retry seletivo no transitório
  (`tenacity`).
- **Demo 2 — enriquecimento sequencial** — `enrich_health_node` encadeia ticket → serviço → saúde; o nó
  tem `retry_policy`, `timeout` e um `error_handler` que mantém o run de pé quando a saúde falha (segue
  com status `unknown`). Para simular a falha, suba a mock com `STACK_SENTINEL_HEALTH_FAIL=1`.
- **Demo 3 — fan-out/fan-in paralelo** — a intenção `incident` dispara build, health e docs em paralelo,
  junta as evidências num agregador deferido (`defer=True`) e usa `context` com reducer (`operator.or_`)
  para não perder dado, com `max_concurrency` no invoke.
