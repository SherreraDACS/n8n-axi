from __future__ import annotations

import json

from n8n_axi.classify import classify_workflow
from tests.conftest import WORKFLOWS, run_cli


def _load(rel: str) -> dict:
    return json.loads((WORKFLOWS / rel).read_text(encoding="utf-8"))


def test_classify_read_workflow():
    result = classify_workflow(_load("core/doctors_with_agent.json"))
    assert result["side_effect_class"] == "read"
    assert result["classes"] == ["read"]
    assert result["trigger"] == "schedule"


def test_classify_write_db():
    result = classify_workflow(_load("evaluation/OBS_Agent_Logger.json"))
    assert result["side_effect_class"] == "write-db"
    assert "write-db" in result["classes"]
    assert result["trigger"] == "executeWorkflow"


def test_classify_message_patient():
    result = classify_workflow(_load("outbount/Mensaje_recordatorio_1.json"))
    assert result["side_effect_class"] == "message-patient"
    assert "write-db" in result["classes"]
    assert "message-patient" in result["classes"]


def test_classify_mutate_huli():
    result = classify_workflow(_load("tools/gestionar_citas.json"))
    assert result["side_effect_class"] == "mutate-huli"
    assert "write-db" in result["classes"]
    assert "mutate-huli" in result["classes"]
    details = " ".join(r["detail"] for r in result["reasons"] if r["class"] == "mutate-huli")
    assert "POST" in details
    assert "appointment" in details
    assert "oauth/token" not in details


def test_classify_token_post_is_not_mutate():
    result = classify_workflow(_load("core/doctors_with_agent.json"))
    assert result["side_effect_class"] == "read"


def test_classify_cli_by_name(axi_env):
    code, payload = run_cli(["classify", "gestionar_citas"])
    assert code == 0
    assert payload["result"]["side_effect_class"] == "mutate-huli"
    assert payload["result"]["id"] == "gitMutateHuli0001"
    assert payload["result"]["availableInMCP"] is False


def test_classify_agent_default_insert_is_write_db(axi_env):
    code, payload = run_cli(["classify", "AGENT"])
    assert code == 0
    assert payload["result"]["side_effect_class"] == "write-db"


def test_inventory_includes_side_effect_class(axi_env):
    code, payload = run_cli(["inventory"])
    assert code == 0
    by_id = {row["id"]: row["side_effect_class"] for row in payload["result"]["workflows"]}
    assert by_id["gitReadDoctors001"] == "read"
    assert by_id["gitWriteObsLog001"] == "write-db"
    assert by_id["gitMsgRemind00001"] == "message-patient"
    assert by_id["gitMutateHuli0001"] == "mutate-huli"
    assert by_id["gitAgentWrite0001"] == "write-db"
    assert by_id["gitReadUrlCal0001"] == "read"
