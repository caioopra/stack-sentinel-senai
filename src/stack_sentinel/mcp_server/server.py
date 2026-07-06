import os
import httpx
from pydantic import BaseModel
from mcp.server.fastmcp import FastMCP
from tenacity import retry, stop_after_attempt, wait_exponential_jitter, retry_if_exception
from stack_sentinel.tools.http import make_client

BASE = os.getenv("STACK_SENTINEL_API", "http://localhost:8000")
mcp = FastMCP("stack-sentinel")

_client = make_client(BASE)


class TicketContext(BaseModel):
    summary: str
    severity: str
    service: str
    status: str


@mcp.tool()
def fetch_ticket_context(ticket_id: str) -> TicketContext:
    """Retorna summary, severity, service e status de um ticket."""
    try:
        r = httpx.get(f"{BASE}/tickets/{ticket_id}", timeout=5)
        r.raise_for_status()
    except httpx.HTTPError:
        raise ValueError(f"ticket {ticket_id} indisponível")
    return TicketContext(**r.json())


class BuildStatus(BaseModel):
    service: str
    status: str
    branch: str
    commit: str


@mcp.tool()
def fetch_build_status(build_id: str) -> BuildStatus:
    """Retorna service, status, branch e commit de um build."""
    try:
        r = httpx.get(f"{BASE}/builds/{build_id}", timeout=5)
        r.raise_for_status()
    except httpx.HTTPError:
        raise ValueError(f"build {build_id} indisponível")
    return BuildStatus(**r.json())


def _transitorio(exc: Exception) -> bool:
    if isinstance(exc, (httpx.TimeoutException, httpx.ConnectError)):
        return True
    if isinstance(exc, httpx.HTTPStatusError):
        return exc.response.status_code in {429, 500, 502, 503, 504}
    return False


class ServiceHealth(BaseModel):
    service: str
    status: str


# waits curtos e 2 tentativas para a demo ser rapida
@retry(stop=stop_after_attempt(2),
       wait=wait_exponential_jitter(initial=0.2, max=1.0),
       retry=retry_if_exception(_transitorio), reraise=True)
def _health_call(service: str) -> dict:
    r = _client.get(f"/services/{service}/health")
    r.raise_for_status()
    return r.json()


@mcp.tool()
def fetch_service_health(service: str) -> ServiceHealth:
    """Retorna service e status de saude de um servico interno."""
    return ServiceHealth(**_health_call(service))


@mcp.resource("docs://severity-policy")
def severity_policy() -> str:
    """Política de severidade de incidentes (contexto só-leitura)."""
    r = httpx.get(f"{BASE}/docs/severity-policy", timeout=5)
    r.raise_for_status()
    return r.json()["content"]


@mcp.prompt()
def incident_triage(user_question: str, available_context: str) -> str:
    """Template reutilizável de triagem de incidente."""
    return (
        "Faca a triagem do incidente. Resuma o problema, cite a severidade "
        "se houver evidencia e sugira o proximo passo. Nao invente dados.\n"
        f"Pergunta: {user_question}\nContexto: {available_context}"
    )


if __name__ == "__main__":
    mcp.run()
