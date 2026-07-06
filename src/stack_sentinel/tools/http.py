import httpx

_LIMITS = httpx.Limits(max_connections=20, max_keepalive_connections=10)
_TIMEOUT = httpx.Timeout(5.0, connect=2.0, read=3.0)


def make_client(base_url: str) -> httpx.Client:
    # um cliente por processo, pool reaproveitado
    return httpx.Client(base_url=base_url, limits=_LIMITS, timeout=_TIMEOUT)
