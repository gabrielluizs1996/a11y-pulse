from __future__ import annotations

from a11ypulse.domain.scans.entities import Scan
from a11ypulse.domain.scans.value_objects import ScanExecutionResult

_NO_VERIFICATIONS_NOTE = (
    "Execução automatizada de acessibilidade será introduzida na Etapa 3; "
    "nenhuma verificação foi executada nesta etapa."
)


class NoOpScanExecutor:
    """Executor provisório: orquestra o ciclo de vida sem fingir auditoria.

    A Etapa 3 substitui esta implementação pelo motor com Playwright/axe-core.
    """

    def execute(self, scan: Scan) -> ScanExecutionResult:
        return ScanExecutionResult(checks_executed=0, note=_NO_VERIFICATIONS_NOTE)
