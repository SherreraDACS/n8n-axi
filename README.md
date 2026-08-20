# n8n-axi

Read-only CLI for n8n workflow inventory, inspect, classify, and redact checks.

**v1 is git-only. No live n8n. No activate. No run. No deploy.**

This is a standalone product. It is not a folder inside huli-stack and it is not a control plane. It does not wrap n8n MCP. It never calls n8n Cloud, huliops, or WhatsApp.

## What it does

- Inventory workflow JSON from a git tree (`./workflows` or `$N8N_AXI_WORKFLOWS`)
- Map git path to n8n id
- Classify each workflow with a default-deny side-effect class: `read`, `write-db`, `message-patient`, `mutate-huli`
- Strip and check pinData, tokens, phones, and `id_number`
- Append an audit line per invocation (no response bodies, no secrets)

## What it refuses

| Input | Exit | Error code |
| --- | --- | --- |
| `--source live` | 10 | `live-disabled` |
| `--env prod` (or any non-`git` env) | 4 | `forbidden-plane` |
| `run`, `activate`, `update`, `deploy`, `rollback`, credential CRUD, execution payloads | 4 | `forbidden-plane` |
| `diff` (needs live n8n) | 10 | `live-disabled` |
| Token on argv (`--token`, JWT, `sbp_` / `sk-` prefixes) | 2 | `auth` |
| `redact --check` heuristic hit | 5 | `redaction-failed` |

Never pass an API token on the command line. Git-only commands use no network and no tokens.

## Commands

```
n8n-axi version
n8n-axi inventory [--source git] [--env git]
n8n-axi show <id-or-name> [--source git]
n8n-axi classify <id-or-name>
n8n-axi redact --check [path]
n8n-axi audit --show
```

Every command prints one JSON object on stdout:

```json
{
  "ok": true,
  "command": "inventory",
  "env": "git",
  "result": {},
  "warnings": [],
  "error": null
}
```

Exit codes: `0` ok, `2` usage, `3` not-found, `4` forbidden, `5` drift/redaction, `10` live-disabled.

## Side-effect classes

Classification is default-deny. The reported `side_effect_class` is the highest match:

1. `read` - selects, GETs, token fetches, no writes
2. `write-db` - postgres/supabase insert/update/upsert/delete, or `executeQuery` that is not a SELECT
3. `message-patient` - WhatsApp (or equivalent messaging) nodes
4. `mutate-huli` - mutating HTTP to Huli `/practice/v2/` (create/confirm/cancel/reschedule). Token endpoints are excluded.

`show` always redacts pinData and secret-shaped values before printing.

## Install

Python 3.9+. No runtime dependencies.

```
uv sync --group dev
uv run n8n-axi version
```

Or:

```
PYTHONPATH=src python3 -m n8n_axi version
```

Point the CLI at a workflows directory:

```
export N8N_AXI_WORKFLOWS=/path/to/repo/workflows
n8n-axi inventory --source git
```

## Audit log

Append-only JSONL at `~/.config/n8n-axi/audit.jsonl`, or `$N8N_AXI_AUDIT`.

Each line stores timestamp, argv (token-shaped values stripped), env, workflow ids, result hash, and a redaction flag. Response bodies and secrets are never stored.

Optional config file (same directory, or `$N8N_AXI_CONFIG`) has a `version` field. v1 writes `{"version": 1}` on first audit.

## Tests

```
uv run pytest
```

Fixtures under `tests/fixtures/workflows/` are synthetic n8n JSON with pinData and secrets stripped. `tests/fixtures/dirty/pinData_api_key.json` is the known-failing `api_key` pinData shape (placeholder values only). No test talks to n8n Cloud, huliops, or WhatsApp.

## Out of scope (v1)

- Live n8n diff
- Writes, activate, deploy, rollback
- Wrapping MCP
- Credential CRUD
- Full execution payloads
- Huli-specific product features beyond using workflow JSON shape for fixtures
