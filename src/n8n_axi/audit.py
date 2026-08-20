"""Append-only audit log. Never store response bodies or secrets."""

from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from n8n_axi import CONFIG_VERSION
from n8n_axi.argv_guard import TOKEN_FLAGS, looks_like_token_value

DEFAULT_AUDIT = Path.home() / ".config" / "n8n-axi" / "audit.jsonl"
CONFIG_NAME = "config.json"


def audit_path() -> Path:
    override = os.environ.get("N8N_AXI_AUDIT")
    if override:
        return Path(override).expanduser()
    return DEFAULT_AUDIT


def config_path() -> Path:
    override = os.environ.get("N8N_AXI_CONFIG")
    if override:
        return Path(override).expanduser()
    return audit_path().parent / CONFIG_NAME


def ensure_config() -> None:
    path = config_path()
    if path.exists():
        return
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps({"version": CONFIG_VERSION}, indent=2) + "\n",
            encoding="utf-8",
        )
    except OSError:
        return


def result_hash(result: Any) -> str:
    payload = json.dumps(result, sort_keys=True, separators=(",", ":"), default=str)
    return "sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def sanitize_argv(argv: list[str]) -> list[str]:
    out: list[str] = []
    redact_next = False
    for arg in argv:
        if redact_next:
            out.append("[redacted]")
            redact_next = False
            continue
        name = arg.split("=", 1)[0] if arg.startswith("--") else arg
        if name in TOKEN_FLAGS:
            if "=" in arg:
                out.append(name + "=[redacted]")
            else:
                out.append(name)
                redact_next = True
            continue
        if looks_like_token_value(arg):
            out.append("[redacted]")
            continue
        out.append(arg)
    return out


def append_entry(
    *,
    argv: list[str],
    env: str,
    command: str,
    workflow_ids: list[str],
    result: Any,
    redaction: bool,
    ok: bool,
    exit_code: int,
) -> Optional[str]:
    """Append one audit line. Returns a warning string if the write failed."""
    ensure_config()
    path = audit_path()
    entry = {
        "ts": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "user": os.environ.get("USER") or os.environ.get("LOGNAME") or "",
        "command": command,
        "argv": sanitize_argv(argv),
        "env": env,
        "workflow_ids": list(workflow_ids),
        "result_hash": result_hash(result),
        "redaction": bool(redaction),
        "ok": bool(ok),
        "exit": int(exit_code),
    }
    line = json.dumps(entry, separators=(",", ":"), sort_keys=True) + "\n"
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as handle:
            handle.write(line)
    except OSError as exc:
        return f"audit-write-failed: {exc.__class__.__name__}"
    return None


def read_entries(limit: int = 50) -> tuple[Path, list[dict[str, Any]]]:
    path = audit_path()
    if not path.exists():
        return path, []
    lines = path.read_text(encoding="utf-8").splitlines()
    entries: list[dict[str, Any]] = []
    for raw in lines[-limit:]:
        raw = raw.strip()
        if not raw:
            continue
        try:
            entries.append(json.loads(raw))
        except json.JSONDecodeError:
            entries.append({"ts": None, "parse_error": True})
    return path, entries
