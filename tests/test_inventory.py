from __future__ import annotations

from tests.conftest import run_cli


def test_inventory_lists_git_workflows(axi_env):
    code, payload = run_cli(["inventory", "--source", "git"])
    assert code == 0
    assert payload["ok"] is True
    assert payload["command"] == "inventory"
    assert payload["env"] == "git"
    assert payload["error"] is None
    result = payload["result"]
    assert result["source"] == "git"
    assert result["count"] == 6
    by_id = {row["id"]: row for row in result["workflows"]}
    assert "gitReadDoctors001" in by_id
    assert by_id["gitReadDoctors001"]["name"] == "doctors_with_agent"
    assert by_id["gitReadDoctors001"]["path"].endswith("core/doctors_with_agent.json")
    assert by_id["gitReadDoctors001"]["layer"] == "core"
    assert by_id["gitMutateHuli0001"]["path"].endswith("tools/gestionar_citas.json")
    assert by_id["gitMsgRemind00001"]["layer"] == "outbound"


def test_inventory_maps_name_and_id(axi_env):
    code, payload = run_cli(["inventory"])
    assert code == 0
    names = {row["name"] for row in payload["result"]["workflows"]}
    ids = {row["id"] for row in payload["result"]["workflows"]}
    assert names == {
        "doctors_with_agent",
        "OBS - Agent Logger",
        "Mensaje_recordatorio_1",
        "gestionar_citas",
        "AGENT",
        "url_calendar",
    }
    assert ids == {
        "gitReadDoctors001",
        "gitWriteObsLog001",
        "gitMsgRemind00001",
        "gitMutateHuli0001",
        "gitAgentWrite0001",
        "gitReadUrlCal0001",
    }


def test_show_by_id_and_name(axi_env):
    code_id, by_id = run_cli(["show", "gitReadDoctors001", "--source", "git"])
    code_name, by_name = run_cli(["show", "doctors_with_agent"])
    assert code_id == 0 and code_name == 0
    assert by_id["result"]["id"] == "gitReadDoctors001"
    assert by_name["result"]["name"] == "doctors_with_agent"
    assert by_id["result"]["path"] == by_name["result"]["path"]
    assert "pinData" in by_id["result"]["workflow"]
    assert by_id["result"]["workflow"]["pinData"] == {}
