"""What a monitoring result must be before any of it is kept, and what its rows do not say."""

import ast
import unicodedata

from db_admin.strict import InvalidResult, json_object, timestamp
from db_admin.tools.monitoring.views import BACKEND, FIELDS, MAX_RESULT


def parse_result(check, result, collected):
    if (
        not isinstance(result, dict)
        or set(result) != {"backend", "tool", "text"}
        or result["backend"] != BACKEND
        or result["tool"] != "execute_sql"
        or not isinstance(result["text"], str)
        or len(result["text"].encode()) > MAX_RESULT
    ):
        raise InvalidResult()
    tree = ast.parse(result["text"], mode="eval")
    nodes = list(ast.walk(tree))
    if len(nodes) > 256 or any(
        not isinstance(n, (ast.Expression, ast.List, ast.Dict, ast.Constant, ast.Load))
        for n in nodes
    ):
        raise InvalidResult()
    for node in nodes:
        if isinstance(node, ast.Dict):
            keys = [
                key.value
                for key in node.keys
                if isinstance(key, ast.Constant) and isinstance(key.value, str)
            ]
            if len(keys) != len(node.keys) or len(keys) != len(set(keys)):
                raise InvalidResult()
    outer = ast.literal_eval(tree)
    if (
        not isinstance(outer, list)
        or not 1 <= len(outer) <= 16
        or (check in {"instance", "blocking"} and len(outer) != 1)
    ):
        raise InvalidResult()
    rows = []
    for item in outer:
        if (
            not isinstance(item, dict)
            or set(item) != {"payload"}
            or not isinstance(item["payload"], str)
            or len(item["payload"].encode()) > 4096
        ):
            raise InvalidResult()
        row = json_object(item["payload"])
        if set(row) != set(FIELDS[check]):
            raise InvalidResult()
        for key, kind in FIELDS[check].items():
            value = row[key]
            if kind in {"?i", "r"} and value is None:
                continue
            if kind in {"i", "?i", "p"}:
                if (
                    type(value) is not int
                    or not (1 if kind == "p" else 0) <= value <= (1 << 63) - 1
                ):
                    raise InvalidResult()
            elif kind == "b":
                if type(value) is not bool:
                    raise InvalidResult()
            elif kind in {"t", "r"}:
                observed = timestamp(value)
                if kind == "t" and not -60 <= (collected - observed).total_seconds() <= 300:
                    raise InvalidResult()
            elif kind in {"n", "s"} and (
                not isinstance(value, str)
                or not 1 <= len(value.encode()) <= (63 if kind == "n" else 64)
                or any(unicodedata.category(char) in {"Cc", "Cf", "Cs"} for char in value)
            ):
                raise InvalidResult()
        rows.append(row)
    if len({row["observed_at"] for row in rows}) != 1:
        raise InvalidResult()
    if check == "database_stats" and len({row["database_name"] for row in rows}) != len(rows):
        raise InvalidResult()
    if check == "connections" and len(
        {(row["state"], row["wait_event_type"]) for row in rows}
    ) != len(rows):
        raise InvalidResult()
    if check == "connections":
        totals = {(r["total_groups"], r["total_connections"]) for r in rows}
        if len(totals) != 1:
            raise InvalidResult()
        groups, connections = next(iter(totals))
        returned_connections = sum(r["connections"] for r in rows)
        # The view groups actual clients (each group has at least one), then
        # limits to16. Entire-group coverage must reconcile exactly; omitted
        # groups must still contribute at least one client apiece to the total.
        if (
            len(rows) != min(groups, 16)
            or connections < returned_connections + groups - len(rows)
            or (groups <= 16 and connections != returned_connections)
        ):
            raise InvalidResult()
    if check == "blocking":
        row = rows[0]
        ages = (
            row["oldest_wait_seconds"],
            row["max_blocked_query_age_seconds"],
            row["max_blocked_transaction_age_seconds"],
        )
        if row["blocking_edges"] < row["blocked_connections"] or (
            row["blocked_connections"] == 0
            and (row["blocking_edges"] != 0 or any(age is not None for age in ages))
        ):
            raise InvalidResult()
    return rows


def observation_notes(check, rows):
    notes = []
    if check == "database_stats":
        notes.append(
            "Only the top 16 connectable non-template databases by size are covered; statistics are cumulative snapshots, not growth or incident rates."
        )
        if any(r["stats_reset"] is None for r in rows):
            notes.append(
                "A null stats_reset means no recorded reset timestamp, not missing cumulative counters; rates cannot be inferred."
            )
    elif check == "connections":
        groups, connections = rows[0]["total_groups"], rows[0]["total_connections"]
        notes.append(
            f"Returned {len(rows)} of {groups} client connection groups; omitted groups: {groups - len(rows)}. Total client connections: {connections}."
        )
        if any(r["state"] != "active" and r["max_query_age_seconds"] is None for r in rows):
            notes.append(
                "Query age is not applicable to non-active groups; idle time is not active-query duration."
            )
        if any(r["state"] == "active" and r["max_query_age_seconds"] is None for r in rows):
            notes.append("An active group has no recorded query-start age; that age is unknown.")
        if any(r["max_transaction_age_seconds"] is None for r in rows):
            notes.append(
                "Some groups have no recorded transaction start; no transaction age is asserted for them."
            )
    elif check == "blocking":
        row = rows[0]
        if row["blocked_connections"] == 0:
            notes.append(
                "Zero blocked connections observed; lock-wait and blocked query/transaction ages are not applicable in this snapshot."
            )
        else:
            if row["oldest_wait_seconds"] is None:
                notes.append(
                    "Blocked connections exist but no lock wait-start is recorded; actual wait age is unknown."
                )
            if (
                row["max_blocked_query_age_seconds"] is None
                or row["max_blocked_transaction_age_seconds"] is None
            ):
                notes.append(
                    "A blocked query/transaction age upper bound is unavailable; it is distinct from actual lock-wait age."
                )
    return notes
