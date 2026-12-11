"""Whole sessions on this machine, as `just run db-admin <scenario>` runs them: the SDK's
own boundary driver, a scripted model and scripted gateway replies. They show the parts
working together (the skill, the tools' policies, the report and the typed output the
session must end with); they say nothing about the live model or the real database."""

import json
from datetime import UTC, datetime
from pathlib import Path

import yaml
from agent_runtime import output
from zetra_agents import local, structure

ROOT = Path(__file__).resolve().parents[1]
SKILL = "postgres-health-check"
CHECKS = ["inspect_instance", "inspect_connections", "inspect_database_stats", "inspect_blocking"]


def advisory(result):
    from db_admin.types import Advisory

    return output.read(result.directory / "sandbox" / "workspace", Advisory)


def test_the_skill_is_the_agents_own_and_has_every_section_of_the_contract():
    manifest = yaml.safe_load((ROOT / "agent.yaml").read_text())
    assert manifest["skills"] == [SKILL]
    assert [p.name for p in (ROOT / "skills").iterdir()] == [SKILL]
    text = (ROOT / "skills" / SKILL / "SKILL.md").read_text()
    assert structure.missing_sections(text.split("---", 2)[2]) == []
    position = [text.index(f"`{name}`") for name in (*CHECKS, "write_report")]
    assert position == sorted(position)  # the procedure names the tools in the order to call
    lock = json.loads((ROOT / "skills.lock").read_text())
    assert [(s["name"], s["version"]) for s in lock["skills"]] == [(SKILL, "1.0.0")]


def test_an_unreachable_database_ends_with_a_report_that_says_unknown(tmp_path):
    result = local.run(ROOT, "smoke", out=tmp_path / "run")
    assert result.ok, (result.outcome, result.detail, result.problems)
    assert [b["tool"] for b in result.boundaries if b.get("tool")] == [
        "skill_use",
        *CHECKS,
        "write_report",
    ]
    assert len(result.mcp) == 4 and {c["backend"] for c in result.mcp} == {"postgres-admin"}
    report = result.report.read_text()
    assert "Incomplete diagnostic coverage; unavailable checks never establish health." in report
    assert report.count("No finding is asserted for this check.") == 4
    found = advisory(result)
    assert found.coverage == "incomplete"
    assert [(c.status, c.error) for c in found.checks] == [("unavailable", "mcp_unavailable")] * 4
    assert "upstream unavailable" not in (result.report.parent / "output.json").read_text()


def test_a_fresh_observation_is_reported_as_available(tmp_path):
    row = {
        "observed_at": datetime.now(UTC).isoformat(),
        "server_version_num": 180000,
        "in_recovery": False,
        "uptime_seconds": 500,
        "max_connections": 200,
        "database_count": 20,
    }
    # One scripted reply answers every call of the tool, so only the instance check can
    # be valid here; the other three views are refused as invalid results, as they must be.
    scenario = local.parse_scenario(
        {
            "task": "Is the PostgreSQL instance healthy?",
            "mcp": [{"tool": "execute_sql", "result": repr([{"payload": json.dumps(row)}])}],
            "model": [
                {"call": "skill_use", "arguments": {"skill": SKILL}},
                *({"call": name} for name in CHECKS),
                {"call": "write_report"},
                {"say": "Report ready."},
            ],
        }
    )
    result = local.run(ROOT, scenario, out=tmp_path / "run")
    assert result.ok, (result.outcome, result.detail, result.problems)
    assert [(c.name, c.status, c.error) for c in advisory(result).checks] == [
        ("instance", "available", None),
        ("connections", "unavailable", "invalid_result"),
        ("database_stats", "unavailable", "invalid_result"),
        ("blocking", "unavailable", "invalid_result"),
    ]


def test_a_session_that_stops_without_the_report_is_an_agent_error(tmp_path):
    scenario = local.parse_scenario(
        {
            "task": "Is the PostgreSQL instance healthy?",
            "mcp": [{"tool": "execute_sql", "error": "upstream unavailable"}],
            "model": [{"call": "inspect_instance"}, {"say": "Report ready."}],
        }
    )
    result = local.run(ROOT, scenario, out=tmp_path / "run")
    assert result.outcome == "agent_error" and not result.ok
    assert "without its output" in result.detail
    assert result.report is None
