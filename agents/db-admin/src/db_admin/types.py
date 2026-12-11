"""What a session of this agent ends with: `output.json` in the workspace, beside the
report it summarises. The runtime completes a session only when the file is a valid
`Advisory`."""

from dataclasses import dataclass
from typing import Literal

CheckName = Literal["instance", "connections", "database_stats", "blocking"]
# Fixed codes only. No text from the database or the gateway is ever one of these.
Unavailable = Literal[
    "invalid_result", "mcp_unavailable", "stale_or_invalid_saved_result", "stale_saved_attempt"
]


@dataclass(frozen=True)
class Check:
    name: CheckName
    status: Literal["available", "unavailable"]
    collected_at: str
    evidence: str  # the observation's file, relative to the workspace
    error: Unavailable | None = None


@dataclass(frozen=True)
class Advisory:
    generated_at: str
    coverage: Literal["bounded_snapshot", "incomplete"]
    checks: tuple[Check, ...]
    advice: tuple[str, ...]
    unknowns: tuple[str, ...]
