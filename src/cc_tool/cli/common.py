from __future__ import annotations

import dataclasses

from rich.console import Console

from cc_tool.sdcp import SDCPClient

console = Console()


def fmt_size(n: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if abs(n) < 1024:
            return f"{n:.1f} {unit}" if isinstance(n, float) else f"{n} {unit}"
        n /= 1024  # type: ignore[assignment]
    return f"{n:.1f} TB"


@dataclasses.dataclass(frozen=True, kw_only=True)
class Context:
    host: str
    mainboard_id: str

    def client(self) -> SDCPClient:
        return SDCPClient(host=self.host, mainboard_id=self.mainboard_id)
