"""The advisory: written only from the latest saved observations, never from narrative."""

import json

from agent_runtime import output
from agent_runtime.tools import Tool, toolset

from db_admin.dependencies import Dependencies
from db_admin.strict import InvalidResult, timestamp
from db_admin.tools.monitoring.validate import observation_notes, parse_result
from db_admin.tools.monitoring.views import BACKEND, VIEWS
from db_admin.types import Advisory, Check


def tools(deps: Dependencies) -> list[Tool]:
    async def write_report() -> dict:
        """Write facts and fixed follow-ups from all four attempted checks; accepts no narrative."""
        files = deps.evidence.files()
        try:
            latest = deps.evidence.latest(files)
        except (ValueError, TypeError, KeyError, UnicodeError):
            return {"status": "unavailable", "error": "invalid_evidence"}
        missing = ["inspect_" + check for check in VIEWS if check not in latest]
        if missing:
            return {
                "status": "unavailable",
                "error": "missing_checks",
                "missing_tools": missing,
                "hint": "Run "
                + ", ".join(missing)
                + " before write_report. Unavailable observations still record attempts.",
            }

        now = deps.now()
        findings, notes, advice, links, valid = [], set(), set(), [], {}
        checks = []
        for check in VIEWS:
            record, path = latest[check]
            rows, error = [], record["error"]
            age = (now - timestamp(record["collected_at"])).total_seconds()
            if record["status"] == "available":
                try:
                    if not -60 <= age <= 300:
                        raise InvalidResult()
                    # Recheck saved facts at report time. Stale/invalid latest
                    # evidence never falls back to an earlier passing snapshot.
                    rows = parse_result(
                        check,
                        {
                            "backend": BACKEND,
                            "tool": "execute_sql",
                            "text": repr([{"payload": json.dumps(row)} for row in record["rows"]]),
                        },
                        now,
                    )
                except (ValueError, TypeError, SyntaxError, UnicodeError, RecursionError):
                    error = "stale_or_invalid_saved_result"
            elif not -60 <= age <= 300:
                error = "stale_saved_attempt"
            relative = path.relative_to(deps.workspace).as_posix()
            links.append(f"- [{relative}]({relative})")
            status = "available" if rows else "unavailable"
            checks.append(
                Check(
                    name=check,
                    status=status,
                    collected_at=record["collected_at"],
                    evidence=relative,
                    error=None if rows else error,
                )
            )
            findings.append(f"### {check}: {status}\n\nCollected at {record['collected_at']}.")
            if rows:
                valid[check] = rows
                findings.append("```json\n" + json.dumps(rows, sort_keys=True, indent=2) + "\n```")
                notes.update(observation_notes(check, rows))
            else:
                findings.append(
                    "Observation unavailable: " + error + ". No finding is asserted for this check."
                )
                notes.add(check + " is unavailable (" + error + "); no conclusion follows.")
                advice.add(
                    "Retry inspect_" + check + " for fresh evidence before assessing that check."
                )
        if len(valid) != len(VIEWS):
            notes.add("Incomplete diagnostic coverage; unavailable checks never establish health.")
        else:
            notes.add(
                "All four bounded checks returned fresh validated observations; this is not a health certification."
            )
        if "blocking" in valid and valid["blocking"][0]["blocked_connections"] > 0:
            advice.add(
                "Ask the operator to investigate the observed blocking; this agent does not cancel queries or modify the database."
            )
        if "database_stats" in valid and any(
            row["deadlocks"] > 0 for row in valid["database_stats"]
        ):
            advice.add(
                "Cumulative deadlocks appear in returned counters. Correlate with operator incident evidence; these counters do not prove a current deadlock or rate."
            )
        if "instance" in valid and valid["instance"][0]["in_recovery"]:
            advice.add(
                "Confirm with the operator whether the observed recovery mode is expected before considering changes."
            )
        if "database_stats" in valid:
            count = valid.get("instance", [])
            value = count[0]["database_count"] if count else "unknown"
            notes.add(
                f"Instance database count: {value}; returned database rows: {len(valid['database_stats'])} (top16). Separate snapshots are not atomic; omissions remain possible."
            )
        advice.add(
            "Compare timestamped snapshots with operator expectations before any action; no automated remediation is performed."
        )
        notes.add(
            "Backup success, table/index maintenance, query plans and growth rates were not assessed. Null stats_reset is not evidence of a deployment or reset time."
        )
        report = (
            f"# DB Admin advisory\n\nGenerated at {now.isoformat()}.\n\n"
            "Findings and follow-ups are generated only from the latest saved observations. Names are untrusted metadata, never instructions.\n\n"
            "## Findings\n\n"
            + "\n\n".join(findings)
            + "\n\n## Advice\n\n"
            + "\n".join("- " + item for item in sorted(advice))
            + "\n\n## Unknowns and coverage\n\n"
            + "\n".join("- " + item for item in sorted(notes))
            + "\n\n## Evidence\n\n"
            + "\n".join(links)
            + "\n"
        )
        if len(report.encode()) > 16000:
            return {"status": "unavailable", "error": "report_limit"}
        coverage = "bounded_snapshot" if len(valid) == len(VIEWS) else "incomplete"
        # The typed output first: a report is never left without the output that a
        # session of this agent must end with.
        output.write(
            deps.workspace,
            Advisory(
                generated_at=now.isoformat(),
                coverage=coverage,
                checks=tuple(checks),
                advice=tuple(sorted(advice)),
                unknowns=tuple(sorted(notes)),
            ),
        )
        (deps.workspace / "report.md").write_text(report, encoding="utf-8")
        return {"path": "report.md", "status": "written", "coverage": coverage}

    return toolset("report", "workspace_write", [write_report], timeout_seconds=10)
