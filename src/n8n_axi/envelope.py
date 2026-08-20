"""JSON envelope: one object on stdout."""

from __future__ import annotations

import json
import sys
from typing import Any, Optional


def build(
    *,
    ok: bool,
    command: str,
    env: str,
    result: Any = None,
    warnings: Optional[list[str]] = None,
    error: Any = None,
) -> dict[str, Any]:
    return {
        "ok": ok,
        "command": command,
        "env": env,
        "result": {} if result is None else result,
        "warnings": list(warnings or []),
        "error": error,
    }


def emit(payload: dict[str, Any]) -> None:
    json.dump(payload, sys.stdout, ensure_ascii=True, sort_keys=False)
    sys.stdout.write("\n")
