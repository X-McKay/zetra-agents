"""What the tools are built from, so a test can build them from something else."""

from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from agent_runtime.context import Context, Mcp

from db_admin.tools.evidence import EvidenceStore


def now_utc() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True)
class Dependencies:
    workspace: Path
    mcp: Mcp  # the only route out: `await mcp(backend, tool, arguments)`, through the gateway
    evidence: EvidenceStore

    @classmethod
    def of(cls, ctx: Context) -> "Dependencies":
        return cls(workspace=ctx.workspace, mcp=ctx.mcp, evidence=EvidenceStore(ctx.workspace))

    def now(self) -> datetime:
        return now_utc()  # read at each call, so a test can set the clock
