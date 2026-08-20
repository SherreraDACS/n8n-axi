from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
FIXTURES = Path(__file__).resolve().parent / "fixtures"
WORKFLOWS = FIXTURES / "workflows"
DIRTY = FIXTURES / "dirty"

if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))


@pytest.fixture
def workflows_dir() -> Path:
    return WORKFLOWS


@pytest.fixture
def dirty_api_key() -> Path:
    return DIRTY / "pinData_api_key.json"


@pytest.fixture
def axi_env(tmp_path: Path, workflows_dir: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    audit = tmp_path / "audit.jsonl"
    monkeypatch.setenv("N8N_AXI_WORKFLOWS", str(workflows_dir))
    monkeypatch.setenv("N8N_AXI_AUDIT", str(audit))
    monkeypatch.setenv("N8N_AXI_CONFIG", str(tmp_path / "config.json"))
    monkeypatch.delenv("N8N_API_KEY", raising=False)
    monkeypatch.delenv("N8N_API_KEY_MCP", raising=False)
    return audit


def run_cli(args: list[str]):
    from n8n_axi.cli import dispatch

    payload, code = dispatch(args)
    return code, payload


def parse_obj(payload: dict) -> dict:
    # Round-trip to ensure JSON-serializable envelope.
    return json.loads(json.dumps(payload))
