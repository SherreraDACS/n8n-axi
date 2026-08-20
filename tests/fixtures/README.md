# Test fixtures

Synthetic n8n workflow JSON used by unit and contract tests.

`workflows/` is stripped of pinData and secrets. Shape is derived from typical n8n exports (name, id, nodes, settings, connections) so inventory/classify can run locally.

`dirty/pinData_api_key.json` is the known failing `api_key` pinData shape. Values are placeholders, not live tokens or patient rows. `n8n-axi redact --check` must exit 5 on that file.

Do not copy live n8n Cloud exports, `api_key` pinData from production, or patient rows into this repo.
