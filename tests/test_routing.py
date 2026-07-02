from stack_sentinel.agent.routing import extract_ids, route_by_intent


def rota(intent):
    return route_by_intent({"intent": intent})


def test_rota_ticket():
    assert rota("ticket") == "fetch_ticket"


def test_rota_build():
    assert rota("build") == "fetch_build"


def test_rota_docs():
    assert rota("docs") == "fetch_docs"


def test_rota_unknown():
    assert rota("unknown") == "fallback"


def test_extrai_ticket_id():
    assert extract_ids("status do TCK-101")["ticket_id"] == "TCK-101"


def test_extrai_build_id():
    assert extract_ids("o build BLD-203 quebrou")["build_id"] == "BLD-203"
