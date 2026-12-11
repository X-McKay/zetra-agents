"""Puts the agent together: the cluster tools read through the gateway, and the report
tool writes the workspace."""

from agent_runtime.context import Context

from investigator.tools import cluster, report


def create_agent(ctx: Context) -> dict:
    return {"tools": [*cluster.tools(ctx), *report.tools(ctx)]}
