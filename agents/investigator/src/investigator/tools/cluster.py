"""Static read-only tools (spec 11.7). The only route out is ctx.mcp, through the gateway."""

import hashlib
import json
import re

from agent_runtime.context import Context
from agent_runtime.tools import Tool, toolset

BACKEND = "kubernetes"
NAMESPACE = "zetra-poc-fixtures"
MAX_OBSERVATION = 16_000
POD_NAME = re.compile(r"investigator-demo-[a-z0-9-]{1,40}")
# The SDK gives up on an MCP call after 25 seconds; this is above it, so a slow gateway
# reaches the tool as its own error and not as a timeout.
TIMEOUT_SECONDS = 30


def tools(ctx: Context) -> list[Tool]:
    evidence_dir = ctx.workspace / "evidence"

    async def observe(tool: str, arguments: dict, evidence: str) -> dict:
        result = await ctx.mcp(BACKEND, tool, {"namespace": NAMESPACE, **arguments})
        if len(result["text"].encode()) > MAX_OBSERVATION:
            raise ValueError("MCP observation exceeded the bounded result size")
        observation = {"tool": tool, "namespace": NAMESPACE, "text": result["text"]}
        encoded = json.dumps(observation, sort_keys=True, indent=2).encode()
        filename = f"{evidence}-{hashlib.sha256(encoded).hexdigest()}.json"
        evidence_dir.mkdir(parents=True, exist_ok=True)
        (evidence_dir / filename).write_bytes(encoded)
        return {**observation, "evidence": "evidence/" + filename}

    async def list_pods() -> dict:
        """List only the synthetic investigator demonstration pods."""
        return await observe(
            "pods_list_in_namespace", {"labelSelector": "app=investigator-demo"}, "pods"
        )

    async def get_pod(name: str = "investigator-demo-broken") -> dict:
        """Inspect a demonstration pod; name must start with investigator-demo-."""
        if not POD_NAME.fullmatch(name):
            return {"error": "Choose an investigator-demo- pod from list_pods."}
        return await observe("pods_get", {"name": name}, "pod-" + name)

    async def list_events() -> dict:
        """Read namespace events to explain observed pod startup failures."""
        return await observe("events_list", {}, "events")

    return toolset(
        "cluster",
        "remote_read",
        [list_pods, get_pod, list_events],
        timeout_seconds=TIMEOUT_SECONDS,
    )
