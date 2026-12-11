---
name: postgres-health-check
description: The order of the four PostgreSQL monitoring checks, how to end with the generated report, and what an observation does and does not establish. Use for any task about the health, connections, databases or blocking of the PostgreSQL instance.
metadata:
  owner: 4785437+X-McKay@users.noreply.github.com
  version: 1.0.0
---

# PostgreSQL health check

## Use this skill when

- The task asks about the health of the PostgreSQL instance, or about its connections, its
  databases and their sizes, or blocking. Every such task gets the whole check, because the
  report is only written from all four observations.

## Do not use this skill when

- The task asks for a change to the database, a query of your own, application data, query
  text or a query plan. Those are outside what this agent may do; say so and stop.

## Procedure

1. Call each of these four tools at least once, in this order:
   1. `inspect_instance`
   2. `inspect_connections`
   3. `inspect_database_stats`
   4. `inspect_blocking`
2. Do not skip blocking because the other checks look normal. An observation that comes back
   unavailable still records an attempted check; do not invent its missing facts.
3. Call `write_report` with no arguments. It requires all four attempted checks and
   generates Findings, Unknowns and fixed human follow-ups from their latest validated
   evidence.
4. If `write_report` returns `missing_checks`, call every tool named in `missing_tools`,
   then call `write_report` again.
5. When `write_report` returns status `written`, reply only: Report ready.

## Safety constraints

- A stale or malformed result, a missing field or an unavailable observation is unknown,
  never healthy.
- Zero blocked connections makes blocked ages inapplicable. Query and transaction age
  bounds are distinct from actual lock-wait age.
- A null `stats_reset` is no recorded reset timestamp, not evidence of a deployment, a reset
  or missing counters. Cumulative counters do not establish growth or incident rates.
- Idle groups have no active-query duration.
- Snapshots are not atomic. Connection coverage is capped at 16 groups, and database
  statistics cover the top 16 connectable non-template databases by size.
- No backup success, index or table health, query-plan suitability or overall health
  certification is measured.
- Never make a narrative claim the observations do not support, such as no blocking
  detected without a successful blocking observation.

## Completion criteria

- `write_report` returned status `written`. A refused write is not a report, and the session
  is not complete without one.
