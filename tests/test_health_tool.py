from stack_sentinel.mcp_server.server import fetch_service_health


def test_health_conhecido():
    health = fetch_service_health("auth")
    assert health.service == "auth"
    assert health.status == "degraded"


def test_health_desconhecido():
    health = fetch_service_health("nao-existe")
    assert health.status == "unknown"
