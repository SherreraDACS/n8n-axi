from __future__ import annotations

import json

from tests.conftest import run_cli


def test_audit_appends_without_bodies(axi_env):
    code, payload = run_cli(["inventory"])
    assert code == 0
    assert axi_env.exists()
    lines = axi_env.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 1
    entry = json.loads(lines[0])
    assert entry["command"] == "inventory"
    assert entry["env"] == "git"
    assert entry["argv"] == ["inventory"]
    assert "gitReadDoctors001" in entry["workflow_ids"]
    assert entry["result_hash"].startswith("sha256:")
    assert "workflows" not in entry
    assert payload["result"] not in (entry, {})
    raw = axi_env.read_text(encoding="utf-8")
    assert "nodes" not in raw
    assert "pinData" not in raw


def test_audit_show_tail(axi_env):
    run_cli(["version"])
    run_cli(["classify", "AGENT"])
    code, payload = run_cli(["audit", "--show"])
    assert code == 0
    assert payload["command"] == "audit"
    assert payload["result"]["count"] >= 2
    commands = [row.get("command") for row in payload["result"]["entries"]]
    assert "version" in commands
    assert "classify" in commands
    for row in payload["result"]["entries"]:
        assert "result" not in row or "nodes" not in json.dumps(row)


def test_audit_redaction_flag_on_check_failure(axi_env, dirty_api_key):
    code, _payload = run_cli(["redact", "--check", str(dirty_api_key)])
    assert code == 5
    entry = json.loads(axi_env.read_text(encoding="utf-8").strip().splitlines()[-1])
    assert entry["ok"] is False
    assert entry["exit"] == 5
    assert "TEST_PLACEHOLDER_NOT_A_LIVE_SECRET" not in axi_env.read_text(encoding="utf-8")


def test_version_json(axi_env):
    code, payload = run_cli(["version"])
    assert code == 0
    assert payload["result"]["name"] == "n8n-axi"
    assert payload["result"]["live"] is False
    assert payload["result"]["source"] == "git-only"
    assert payload["result"]["version"]
