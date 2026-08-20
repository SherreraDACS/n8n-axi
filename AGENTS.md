# n8n-axi

Standalone git-only CLI for n8n workflow inventory, inspect, classify, and redact checks.

This is not huli-stack. Do not call live n8n, huliops, WhatsApp, or any clinic system from this repo.

## Hard safety

- v1 is git-only. `--source live` exits 10 (`live-disabled`).
- `prod` env is forbidden (`forbidden-plane`, exit 4).
- `run`, `activate`, `update`, `deploy`, `rollback`, credential CRUD, and execution payloads are forbidden (`forbidden-plane`, exit 4).
- Never pass tokens on argv.
- Do not copy pinData, patient rows, or live secrets into this repo.
- Default-deny execution. Classify before treating a workflow as harmless.

Authoritative command contract and exit codes: `README.md`.

## Layout

- `src/n8n_axi/` CLI implementation
- `tests/fixtures/workflows/` clean synthetic n8n JSON (no pinData, no secrets)
- `tests/fixtures/dirty/` redact-fail fixtures (`api_key` pinData shape with placeholders)

## Validation

```
uv run pytest
PYTHONPATH=src python3 -m n8n_axi inventory --source git
```

Set `N8N_AXI_WORKFLOWS` to a workflows directory. Set `N8N_AXI_AUDIT` in tests so the real `~/.config/n8n-axi/audit.jsonl` is not used.

No test and no v1 command talks to n8n Cloud.

## Maintaining this file

Keep this file for knowledge useful to almost every future agent session in this project.
Do not repeat what the codebase already shows; point to the authoritative file or command instead.
Prefer rewriting or pruning existing entries over appending new ones.
When updating this file, preserve this bar for all agents and keep entries concise.
