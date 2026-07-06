import asyncio
import os
import sys

from langchain_mcp_adapters.client import MultiServerMCPClient

from stack_sentinel.agent.graph import build_agent, initial_state
from stack_sentinel.agent.fakes import FakeClassifier


async def main():
    client = MultiServerMCPClient({
        "stack-sentinel": {
            "command": sys.executable,
            "args": ["-m", "stack_sentinel.mcp_server.server"],
            "transport": "stdio",
            "env": dict(os.environ),
        },
    })
    tools = await client.get_tools()
    tools_by_name = {t.name: t for t in tools}
    llm = FakeClassifier()
    app = build_agent(client, tools_by_name, llm)

    perguntas = [
        "Qual o status do ticket TCK-101?",
        "O build BLD-203 esta quebrado?",
        "Como devo tratar um incidente critico?",
        "O incidente do servico auth no build BLD-203 e sistemico?",
        "Qual a capital da Franca?",
    ]
    for q in perguntas:
        out = await app.ainvoke(initial_state(q), {"max_concurrency": 8})
        print(q, "->", out["final_answer"])


if __name__ == "__main__":
    asyncio.run(main())
