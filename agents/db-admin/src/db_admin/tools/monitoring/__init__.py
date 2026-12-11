"""Fixed, bounded monitoring-view reads; all remote access is through the gateway."""

from agent_runtime.tools import Tool, toolset

from db_admin.dependencies import Dependencies
from db_admin.tools.monitoring.validate import observation_notes, parse_result
from db_admin.tools.monitoring.views import BACKEND, SQL

# Above the 25 seconds an MCP call may take, so that a slow backend is recorded as an
# unavailable attempt by the tool itself and never cut off before it is.
TIMEOUT_SECONDS = 30


def tools(deps: Dependencies) -> list[Tool]:
    async def observe(check):
        if deps.evidence.full():
            return {"status": "unavailable", "error": "evidence_limit"}
        collected = deps.now()
        record = {
            "schema": "db-admin-observation-v1",
            "check": check,
            "collected_at": collected.isoformat(),
            "status": "unavailable",
            "rows": [],
            "error": None,
            "unknowns": [],
        }
        try:
            result = await deps.mcp(BACKEND, "execute_sql", {"sql": SQL[check]})
        except Exception:  # noqa: BLE001 - SDK errors are deliberately sanitized, never persisted.
            record.update(
                error="mcp_unavailable",
                unknowns=[
                    "The monitoring observation was unavailable; no health conclusion follows."
                ],
            )
            return deps.evidence.save(record)
        collected = deps.now()
        record["collected_at"] = collected.isoformat()
        try:
            rows = parse_result(check, result, collected)
        except (ValueError, TypeError, SyntaxError, UnicodeError, RecursionError):
            record.update(
                error="invalid_result",
                unknowns=[
                    "The monitoring result was missing, malformed, stale or outside its bounded schema."
                ],
            )
            return deps.evidence.save(record)
        record.update(status="available", rows=rows)
        record["unknowns"] = observation_notes(check, rows)
        return deps.evidence.save(record)

    async def inspect_instance() -> dict:
        """Read one bounded instance summary: version, recovery, uptime, limits and database count."""
        return await observe("instance")

    async def inspect_connections() -> dict:
        """Read at most 16 redacted client-connection state/wait groups; no query or user data."""
        return await observe("connections")

    async def inspect_database_stats() -> dict:
        """Read top 16 connectable database names/sizes and cumulative counters; never application rows."""
        return await observe("database_stats")

    async def inspect_blocking() -> dict:
        """Read redacted blocking counts and ages; actual lock wait is distinct from query/transaction age."""
        return await observe("blocking")

    return toolset(
        "monitoring",
        "remote_read",
        [inspect_instance, inspect_connections, inspect_database_stats, inspect_blocking],
        timeout_seconds=TIMEOUT_SECONDS,
    )
