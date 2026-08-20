"""Redact pinData, tokens, phones, and id_number. Heuristic check for --check."""

from __future__ import annotations

import copy
import re
from typing import Any, Optional

SENSITIVE_KEYS = {
    "api_key",
    "apikey",
    "api-key",
    "token",
    "access_token",
    "refresh_token",
    "id_token",
    "authorization",
    "password",
    "secret",
    "client_secret",
    "private_key",
    "id_number",
    "phone_number",
    "phone",
    "wa_id",
    "n8n_api_key",
    "n8n-api-key",
    "numero_de_telefono",
}

PHONE_KEYS = {
    "phone",
    "phone_number",
    "wa_id",
    "from",
    "to",
    "numero_de_telefono",
}

JWT_RE = re.compile(r"eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{4,}")
PREFIX_RE = re.compile(r"\b(sbp_|sbn_|sk-live-|sk-test-|ghp_|github_pat_)[A-Za-z0-9_-]{8,}")
E164_RE = re.compile(r"\+\d{10,15}\b")
BEARER_RE = re.compile(r"Bearer\s+\S+", re.I)

REDACTED = "[REDACTED]"


class Hit(dict):
    """A redaction heuristic finding. JSON-serializable dict."""

    def __init__(self, path: str, kind: str, where: str, key: Optional[str] = None) -> None:
        super().__init__(path=path, kind=kind, where=where)
        if key is not None:
            self["key"] = key


def _key_norm(key: Any) -> str:
    return str(key).strip().lower().replace("-", "_")


def _is_empty_pindata(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, dict):
        return len(value) == 0
    if isinstance(value, list):
        return len(value) == 0
    return False


def _walk(
    obj: Any,
    *,
    file_path: str,
    where: str,
    hits: list[Hit],
    in_pindata: bool = False,
) -> None:
    if isinstance(obj, dict):
        for key, value in obj.items():
            child = f"{where}.{key}" if where else str(key)
            norm = _key_norm(key)
            next_pindata = in_pindata or norm == "pindata"
            if norm == "pindata" and not _is_empty_pindata(value):
                hits.append(Hit(file_path, "pindata", child, key="pinData"))
            if norm in SENSITIVE_KEYS:
                if value not in (None, "", [], {}):
                    kind = "phone" if norm in PHONE_KEYS else "sensitive-key"
                    if norm == "id_number":
                        kind = "id_number"
                    hits.append(Hit(file_path, kind, child, key=str(key)))
            _walk(value, file_path=file_path, where=child, hits=hits, in_pindata=next_pindata)
        return
    if isinstance(obj, list):
        for index, item in enumerate(obj):
            _walk(
                item,
                file_path=file_path,
                where=f"{where}[{index}]",
                hits=hits,
                in_pindata=in_pindata,
            )
        return
    if isinstance(obj, str):
        if JWT_RE.search(obj):
            hits.append(Hit(file_path, "token", where))
        elif PREFIX_RE.search(obj):
            hits.append(Hit(file_path, "token", where))
        elif BEARER_RE.search(obj):
            hits.append(Hit(file_path, "token", where))
        elif E164_RE.search(obj):
            hits.append(Hit(file_path, "phone", where))


def check_document(data: Any, file_path: str) -> list[Hit]:
    hits: list[Hit] = []
    _walk(data, file_path=file_path, where="", hits=hits)
    return hits


def _redact_obj(obj: Any) -> Any:
    if isinstance(obj, dict):
        out: dict[str, Any] = {}
        for key, value in obj.items():
            norm = _key_norm(key)
            if norm == "pindata":
                out[key] = {}
                continue
            if norm in SENSITIVE_KEYS:
                out[key] = REDACTED if value not in (None, "", [], {}) else value
                continue
            out[key] = _redact_obj(value)
        return out
    if isinstance(obj, list):
        return [_redact_obj(item) for item in obj]
    if isinstance(obj, str):
        if JWT_RE.search(obj) or PREFIX_RE.search(obj) or BEARER_RE.search(obj) or E164_RE.search(obj):
            text = JWT_RE.sub(REDACTED, obj)
            text = PREFIX_RE.sub(REDACTED, text)
            text = BEARER_RE.sub(REDACTED, text)
            text = E164_RE.sub(REDACTED, text)
            return text
        return obj
    return obj


def redact_document(data: Any) -> tuple[Any, bool]:
    """Return (redacted copy, True if pinData or secrets were present)."""
    hits = check_document(data, file_path="")
    redacted = _redact_obj(copy.deepcopy(data))
    return redacted, bool(hits)
