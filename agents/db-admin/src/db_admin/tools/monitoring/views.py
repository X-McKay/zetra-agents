"""The four monitoring views, the one fixed query for each and what a row of each holds."""

BACKEND = "postgres-admin"
MAX_RESULT = 16_000
VIEWS = {
    "instance": "instance_health",
    "connections": "connection_summary",
    "database_stats": "database_stats",
    "blocking": "blocking_summary",
}
# i=nonnegative bigint, p=positive integer, b=boolean, t=observed timestamp,
# r=optional reset timestamp, n=database name, s=normalized bounded state/type.
FIELDS = {
    "instance": {
        "observed_at": "t",
        "server_version_num": "p",
        "in_recovery": "b",
        "uptime_seconds": "i",
        "max_connections": "p",
        "database_count": "i",
    },
    "connections": {
        "observed_at": "t",
        "state": "s",
        "wait_event_type": "s",
        "connections": "p",
        "total_groups": "p",
        "total_connections": "p",
        "max_transaction_age_seconds": "?i",
        "max_query_age_seconds": "?i",
    },
    "database_stats": {
        "observed_at": "t",
        "database_name": "n",
        "size_bytes": "i",
        "numbackends": "i",
        "xact_commit": "i",
        "xact_rollback": "i",
        "blks_read": "i",
        "blks_hit": "i",
        "deadlocks": "i",
        "temp_bytes": "i",
        "stats_reset": "r",
    },
    "blocking": {
        "observed_at": "t",
        "blocked_connections": "i",
        "blocking_edges": "i",
        "oldest_wait_seconds": "?i",
        "max_blocked_query_age_seconds": "?i",
        "max_blocked_transaction_age_seconds": "?i",
    },
}
SQL = {
    key: f"SELECT row_to_json(result)::text AS payload FROM db_admin_monitor.{view} AS result LIMIT 16;"
    for key, view in VIEWS.items()
}
