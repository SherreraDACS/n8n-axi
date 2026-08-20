from __future__ import annotations

from tests.conftest import run_cli


def test_run_is_forbidden(axi_env):
    code, payload = run_cli(["run", "gestionar_citas"])
    assert code == 4
    assert payload["ok"] is False
    assert payload["error"]["code"] == "forbidden-plane"
    assert payload["error"]["retryable"] is False


def test_activate_is_forbidden(axi_env):
    code, payload = run_cli(["activate", "gestionar_citas"])
    assert code == 4
    assert payload["error"]["code"] == "forbidden-plane"


def test_update_deploy_rollback_credentials_executions_forbidden(axi_env):
    for command in ("update", "deploy", "rollback", "credentials", "executions"):
        code, payload = run_cli([command, "gestionar_citas"])
        assert code == 4, command
        assert payload["error"]["code"] == "forbidden-plane", command


def test_source_live_disabled(axi_env):
    code, payload = run_cli(["inventory", "--source", "live"])
    assert code == 10
    assert payload["error"]["code"] == "live-disabled"


def test_source_live_equals_form(axi_env):
    code, payload = run_cli(["show", "--source=live", "AGENT"])
    assert code == 10
    assert payload["error"]["code"] == "live-disabled"


def test_env_prod_forbidden(axi_env):
    code, payload = run_cli(["inventory", "--env", "prod"])
    assert code == 4
    assert payload["error"]["code"] == "forbidden-plane"


def test_diff_is_live_disabled(axi_env):
    code, payload = run_cli(["diff", "AGENT"])
    assert code == 10
    assert payload["error"]["code"] == "live-disabled"


def test_unknown_command_usage(axi_env):
    code, payload = run_cli(["frobnicate"])
    assert code == 2
    assert payload["ok"] is False
    assert payload["error"]["code"] == "usage"


def test_show_missing_workflow(axi_env):
    code, payload = run_cli(["show", "does-not-exist"])
    assert code == 3
    assert payload["error"]["code"] == "not-found"


def test_token_on_argv_refused(axi_env):
    code, payload = run_cli(["inventory", "--token", "secret-value"])
    assert code == 2
    assert payload["error"]["code"] == "auth"
    dumped = str(payload)
    assert "secret-value" not in dumped


def test_jwt_positional_refused(axi_env):
    jwt = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0In0.aaaaaaaabbbbbbbb"
    code, payload = run_cli(["show", jwt])
    assert code == 2
    assert payload["error"]["code"] == "auth"
