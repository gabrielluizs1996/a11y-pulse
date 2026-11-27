import httpx


def create_http_client(*, timeout_seconds: float = 10.0) -> httpx.Client:
    """Cliente HTTP para integrações futuras. O chamador fecha o cliente."""

    return httpx.Client(timeout=timeout_seconds)
