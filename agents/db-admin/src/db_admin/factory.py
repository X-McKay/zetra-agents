"""Puts the agent together. The tools are in `tools/`, what they are built from is in
`dependencies.py`, and the procedure is the skill `postgres-health-check`."""

from agent_runtime.context import Context

from db_admin.dependencies import Dependencies
from db_admin.tools import monitoring, report


def create_agent(ctx: Context) -> dict:
    deps = Dependencies.of(ctx)
    return {"tools": [*monitoring.tools(deps), *report.tools(deps)]}
