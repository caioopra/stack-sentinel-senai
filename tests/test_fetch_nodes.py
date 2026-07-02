import asyncio

from stack_sentinel.agent.nodes import fetch_ticket_node


class FakeTool:
    def __init__(self, data):
        self.data = data

    async def ainvoke(self, args):
        return self.data


tools_by_name = {
    "fetch_ticket_context": FakeTool(
        {"summary": "Login cai", "severity": "high", "service": "auth", "status": "open"}
    ),
}


def base_state(**over):
    s = {"user_input": "", "intent": None, "ticket_id": None, "build_id": None,
         "context": None, "error": None, "final_answer": None}
    s.update(over)
    return s


def test_fetch_ticket_preenche_context():
    out = asyncio.run(fetch_ticket_node(base_state(ticket_id="TCK-101"), tools_by_name))
    assert out["context"]["ticket"]["severity"] == "high"


def test_fetch_ticket_id_ausente():
    out = asyncio.run(fetch_ticket_node(base_state(ticket_id=None), tools_by_name))
    assert "error" in out
