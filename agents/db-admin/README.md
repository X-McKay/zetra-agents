# db-admin

On-demand, read-only PostgreSQL diagnostics through agentgateway. This agent
uses agent identity in tenant-test and calls only `postgres-admin/execute_sql`.
It has no database credentials, direct network client, process launcher, schedule
or automatic repair path. Kubani owns backend permissions and applied resources;
standard release assets remain unapproved until a separate reviewed change.
The model budget is1,000,000tokens/day and200,000/session. The session limit
covers llm-main's existing131,072-token first-request reservation; reservation
and ledger enforcement are unchanged.

Four argument-free tools read only `db_admin_monitor.instance_health`,
`connection_summary`, `database_stats` and `blocking_summary`. Each SQL string is
fixed in source, selects `row_to_json(result)::text AS payload` from its one view,
and ends with `LIMIT 16`. No user/model SQL, database/schema/table parameters,
application rows, raw query text or EXPLAIN ANALYZE are accepted. The dedicated
MCP login must have only the independently reviewed monitoring-view grants; it
must not inherit pg_monitor/pg_read_all_stats/admin. Backend restricted mode and
database permissions remain required independently of the fixed agent tools.

The stock MCP server returns Python's representation of a list of dictionaries,
not JSON. The views project JSON text into one `payload` field to avoid raw
Python datetime/Decimal representations. The agent accepts at most16000UTF-8
bytes, a bounded literal list with at most16 exact payload dictionaries, and
strict JSON with known columns, scalar types, fresh timezone-aware observation
timestamps and no duplicate keys. It saves only validated redacted rows or fixed
unavailability codes. Raw results, SQL and arbitrary exception text are not saved.
The SDK's larger truncation boundary cannot turn an oversized result into a pass.

Instance and blocking views require one row. Database names are allowed metadata,
but all returned strings are untrusted data. Database statistics cover the top16
connectable non-template databases by size; instance database_count covers that
population before the limit. Separate snapshots are not atomic. Connection totals
cover all client state/wait groups before the limit, making omitted group counts
explicit. Counters are cumulative, not growth or incident rates. A null reset
timestamp means no recorded reset; zero blocked connections makes blocked ages
inapplicable. Actual lock wait age and query/transaction age bounds remain distinct.
Missing fields, errors, stale/malformed results and absent active measurements
remain unknown; none establishes an overall health certification.

`write_report()` accepts no arguments and requires all four diagnostic checks to
have recorded an attempt. A missing attempt refuses the write and names the
exact missing tools. Unavailable attempts may produce an explicitly incomplete
report. Findings, unknowns and a small set of conditional operator follow-ups are
generated only from the latest saved observations, revalidated for freshness,
schema and cross-field consistency at report time. A latest error/stale result
never falls back to an earlier success. Prior observations remain saved, but only
the latest records are cited as current evidence. No model-authored prose enters
the report, and the model-facing SDK schema has zero parameters.

Reports retain timestamps, SHA-256 citations and the16KiB bound. Evidence remains
bounded to32 records; no backup-success, table/index-maintenance, query-plan or
overall health claims are made. v0.1.1 corrects v0.1.0's ability to write freeform
findings before all four checks were attempted. Source/fake-MCP tests do not
establish live gateway/role behavior; root owns normal-session smoke, source/image
verification, release and separate approval. No live operation or publication is
performed by this package's diagnostic tools.

v0.1.2 changes no agent code. It is the same agent rebuilt on the SDK at zetra `67c908a`.

v0.1.3 moves the agent to the one-file layout. Edit `agent.yaml` only: its `requires` block
holds the owner, tenant, identity, budget, MCP grants and runtime, and `zetra-agents render`
writes `deploy/agent.yaml` from it (never edit that file by hand). The model is named by its
alias `main`, which the gateway backend `llm-main` resolves; the agent's grants are otherwise
unchanged. `evaluation/suite.yaml` holds three read-only cases that every release runs against
a live model; each asks for diagnostics and is judged by strings the written report must or
must not contain.

v0.2.0 gives the agent the structure in zetra `docs/agent-structure.md` (spec schema 2). The
tools, their names, the SQL, the validation and the report text are unchanged; they moved:

```
agent.yaml                         the Agent Spec: governance block, tool policies, output
skills/postgres-health-check/      the procedure and how to read an observation
src/db_admin/factory.py            create_agent: assembles, holds no logic
src/db_admin/dependencies.py       workspace, gateway route, evidence store, clock
src/db_admin/types.py              Advisory, the typed output
src/db_admin/strict.py             strict timestamp and JSON readers
src/db_admin/instructions/base.md  the role and its hard limits
src/db_admin/tools/monitoring/     toolset `monitoring`: the four fixed view reads (30 s each)
src/db_admin/tools/report.py       toolset `report`: write_report (10 s)
src/db_admin/tools/evidence.py     the bounded, content-addressed evidence store
scenarios/smoke.yaml               `just run db-admin`: a scripted session, no database
```

Three things are new. `write_report` also writes `output.json`, a `db_admin.types.Advisory`
(coverage, the four checks with fixed status and error codes, advice and unknowns), and the
runtime completes a session only when that file is valid, so a session that stops without a
report is an agent error. Each tool has a timeout the runtime enforces. The order of the
checks and the rules for reading them moved from the system prompt to the skill, which the
instructions tell the model to load first; `write_report` still refuses until all four checks
were attempted, whatever the model read. How the live model behaves with the procedure in a
skill is shown only by the evaluation suite a release runs, not by the tests here.
