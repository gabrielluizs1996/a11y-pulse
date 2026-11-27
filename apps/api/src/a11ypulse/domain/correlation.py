from __future__ import annotations

import re
from uuid import uuid4

_CORRELATION_ID_PATTERN = re.compile(r"[A-Za-z0-9._-]{1,128}")


def normalize_correlation_id(value: str | None) -> str:
    """Normaliza um identificador de correlação sem depender de framework.

    Valores inválidos são substituídos por um UUID4, mantendo o identificador
    seguro para logs e para o payload do job.
    """

    candidate = value.strip() if value is not None else None
    if candidate and _CORRELATION_ID_PATTERN.fullmatch(candidate):
        return candidate
    return str(uuid4())
