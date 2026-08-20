from __future__ import annotations

import json

from n8n_axi.redact import check_document, redact_document
from tests.conftest import DIRTY, WORKFLOWS, run_cli


def test_clean_fixtures_pass_check():
    hits = []
    for path in WORKFLOWS.rglob("*.json"):
        data = json.loads(path.read_text(encoding="utf-8"))
        hits.extend(check_document(data, str(path)))
    assert hits == []


def test_api_key_pindata_shape_fails_check():
    path = DIRTY / "pinData_api_key.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    hits = check_document(data, str(path))
    kinds = {hit["kind"] for hit in hits}
    keys = {hit.get("key") for hit in hits}
    assert "pindata" in kinds
    assert "sensitive-key" in kinds
    assert "id_number" in kinds
    assert "phone" in kinds
    assert "api_key" in keys
    assert "id_number" in keys
    assert "phone_number" in keys


def test_redact_check_cli_fails_on_api_key_fixture(axi_env, dirty_api_key):
    code, payload = run_cli(["redact", "--check", str(dirty_api_key)])
    assert code == 5
    assert payload["ok"] is False
    assert payload["error"]["code"] == "redaction-failed"
    assert payload["result"]["checked"] == 1
    assert payload["result"]["hits"]
    assert any(hit.get("key") == "api_key" for hit in payload["result"]["hits"])
    dumped = json.dumps(payload)
    assert "TEST_PLACEHOLDER_NOT_A_LIVE_SECRET" not in dumped


def test_redact_check_clean_workflows(axi_env):
    code, payload = run_cli(["redact", "--check"])
    assert code == 0
    assert payload["ok"] is True
    assert payload["result"]["hits"] == []
    assert payload["result"]["checked"] == 6


def test_redact_document_strips_pindata_and_secrets():
    data = json.loads((DIRTY / "pinData_api_key.json").read_text(encoding="utf-8"))
    cleaned, hit = redact_document(data)
    assert hit is True
    assert cleaned["pinData"] == {}
    dumped = json.dumps(cleaned)
    assert "TEST_PLACEHOLDER_NOT_A_LIVE_SECRET" not in dumped
    assert "+10000000000" not in dumped
    assert "000000000" not in dumped


def test_show_does_not_emit_pindata_secrets(axi_env, monkeypatch, tmp_path, dirty_api_key):
    dest = tmp_path / "workflows"
    dest.mkdir()
    dest.joinpath("dirty.json").write_text(dirty_api_key.read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setenv("N8N_AXI_WORKFLOWS", str(dest))
    code, payload = run_cli(["show", "dirty_api_key_pindata"])
    assert code == 0
    dumped = json.dumps(payload)
    assert "TEST_PLACEHOLDER_NOT_A_LIVE_SECRET" not in dumped
    assert payload["result"]["workflow"]["pinData"] == {}
