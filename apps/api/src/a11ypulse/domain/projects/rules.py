from __future__ import annotations

import ipaddress
from collections.abc import Iterable
from urllib.parse import urlsplit, urlunsplit

_BLOCKED_HOSTNAMES = frozenset({"localhost", "localhost.localdomain"})
_BLOCKED_HOST_SUFFIXES = (".localhost", ".local", ".internal")


class DomainValidationError(ValueError):
    """Regra de negócio violada, sem detalhes de infraestrutura."""


def normalize_name(name: str, *, field_name: str = "nome") -> str:
    normalized = name.strip()
    if not normalized:
        raise DomainValidationError(f"{field_name} não pode ser vazio")
    return normalized


def ensure_unique_names(names: Iterable[str], *, field_name: str = "nome") -> None:
    seen: set[str] = set()
    for name in names:
        normalized = normalize_name(name, field_name=field_name).casefold()
        if normalized in seen:
            raise DomainValidationError(f"{field_name} duplicado")
        seen.add(normalized)


def validate_monitored_url(value: str) -> str:
    raw = value.strip()
    if not raw:
        raise DomainValidationError("URL monitorada não pode ser vazia")
    if "\\" in raw:
        raise DomainValidationError("URL monitorada não pode conter barra invertida")

    try:
        parsed = urlsplit(raw)
    except ValueError as exc:
        raise DomainValidationError("URL monitorada inválida") from exc

    scheme = parsed.scheme.lower()
    if scheme not in {"http", "https"}:
        raise DomainValidationError("URL monitorada deve usar http ou https")
    if parsed.username is not None or parsed.password is not None:
        raise DomainValidationError("URL monitorada não pode conter credenciais")

    hostname = parsed.hostname
    if not hostname:
        raise DomainValidationError("URL monitorada não possui host")
    host = hostname.lower().rstrip(".")
    if not host:
        raise DomainValidationError("URL monitorada não possui host")
    if host in _BLOCKED_HOSTNAMES or host.endswith(_BLOCKED_HOST_SUFFIXES):
        raise DomainValidationError("Host da URL monitorada não é permitido")

    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        address = None
    if address is not None and (
        address.is_private
        or address.is_loopback
        or address.is_link_local
        or address.is_multicast
        or address.is_reserved
        or address.is_unspecified
    ):
        raise DomainValidationError("Host da URL monitorada não é permitido")

    try:
        port = parsed.port
    except ValueError as exc:
        raise DomainValidationError("Porta da URL monitorada é inválida") from exc

    default_port = 80 if scheme == "http" else 443
    netloc_host = f"[{host}]" if ":" in host else host
    netloc = netloc_host if port in (None, default_port) else f"{netloc_host}:{port}"
    return urlunsplit((scheme, netloc, parsed.path or "/", parsed.query, ""))


def ensure_unique_monitored_urls(entries: Iterable[tuple[str, str]]) -> None:
    seen: set[tuple[str, str]] = set()
    for raw_url, environment in entries:
        key = (validate_monitored_url(raw_url), environment.casefold())
        if key in seen:
            raise DomainValidationError("URL monitorada duplicada para o ambiente")
        seen.add(key)
