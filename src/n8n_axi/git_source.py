"""Load n8n workflow JSON from a git working tree. No network."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

from n8n_axi.errors import not_found, usage


@dataclass
class WorkflowRecord:
    path: Path
    relpath: str
    data: dict[str, Any]

    @property
    def workflow_id(self) -> Optional[str]:
        value = self.data.get("id")
        if value is None or value == "" or value == "None":
            return None
        return str(value)

    @property
    def name(self) -> str:
        return str(self.data.get("name") or self.path.stem)


def workflows_root(explicit: Optional[Path] = None) -> Path:
    if explicit is not None:
        return explicit
    env = os.environ.get("N8N_AXI_WORKFLOWS")
    if env:
        return Path(env).expanduser().resolve()
    cwd_workflows = Path.cwd() / "workflows"
    if cwd_workflows.is_dir():
        return cwd_workflows.resolve()
    raise usage(
        "no workflows directory; set N8N_AXI_WORKFLOWS or run from a repo with ./workflows"
    )


def _looks_like_workflow(data: Any) -> bool:
    if not isinstance(data, dict):
        return False
    if "nodes" not in data:
        return False
    if "name" not in data and "id" not in data:
        return False
    return True


def load_workflows(root: Optional[Path] = None) -> tuple[Path, list[WorkflowRecord]]:
    base = workflows_root(root)
    if not base.exists():
        raise not_found(f"workflows path not found: {base}")
    if base.is_file():
        files = [base]
        scan_root = base.parent
    else:
        files = sorted(p for p in base.rglob("*.json") if p.is_file())
        scan_root = base

    records: list[WorkflowRecord] = []
    for path in files:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not _looks_like_workflow(data):
            continue
        try:
            rel = str(path.resolve().relative_to(scan_root.resolve()))
        except ValueError:
            rel = str(path)
        records.append(WorkflowRecord(path=path, relpath=rel, data=data))
    return scan_root, records


def find_workflow(
    records: list[WorkflowRecord],
    id_or_name: str,
) -> tuple[list[WorkflowRecord], list[str]]:
    """Match by id first, then exact name. Returns (matches, warnings)."""
    by_id = [row for row in records if row.workflow_id == id_or_name]
    if by_id:
        warnings = []
        if len(by_id) > 1:
            paths = ", ".join(row.relpath for row in by_id)
            warnings.append(f"duplicate-id: {id_or_name} at {paths}")
        return by_id, warnings
    by_name = [row for row in records if row.name == id_or_name]
    warnings = []
    if len(by_name) > 1:
        ids = ", ".join(row.workflow_id or row.relpath for row in by_name)
        warnings.append(f"ambiguous-name: {id_or_name} matches {ids}; using all matches")
    return by_name, warnings


def layer_of(relpath: str) -> Optional[str]:
    parts = Path(relpath).parts
    known = {"core", "inbound", "outbount", "outbound", "tools", "evaluation"}
    for part in parts:
        if part in known:
            return "outbound" if part == "outbount" else part
    return None
