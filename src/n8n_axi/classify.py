"""Default-deny side-effect classification for n8n workflow JSON."""

from __future__ import annotations

import re
from typing import Any, Optional

# Increasing severity. A workflow's side_effect_class is the highest match.
CLASS_ORDER = ("read", "write-db", "message-patient", "mutate-huli")

WHATSAPP_TYPE_MARKERS = ("whatsapp", "whats_app")
MESSAGE_TYPES = {
    "n8n-nodes-base.whatsApp",
    "n8n-nodes-base.whatsAppTrigger",
    "n8n-nodes-base.emailSend",
    "n8n-nodes-base.twilio",
    "n8n-nodes-base.sms",
    "n8n-nodes-base.telegram",
}

DB_TYPES = {
    "n8n-nodes-base.postgres",
    "n8n-nodes-base.supabase",
    "n8n-nodes-base.mySql",
    "n8n-nodes-base.mongoDb",
}

DB_READ_OPS = {"select", "get", "getall", "executequery"}
DB_WRITE_OPS = {
    "insert",
    "update",
    "upsert",
    "delete",
    "deletetable",
    "create",
    "insertorupdate",
}

TRIGGER_TYPES = {
    "n8n-nodes-base.scheduleTrigger": "schedule",
    "n8n-nodes-base.webhook": "webhook",
    "n8n-nodes-base.executeWorkflowTrigger": "executeWorkflow",
    "n8n-nodes-base.formTrigger": "form",
    "n8n-nodes-base.whatsAppTrigger": "whatsapp",
    "n8n-nodes-base.manualTrigger": "manual",
    "n8n-nodes-base.chatTrigger": "chat",
}

HULI_MARKERS = ("api.huli.io", "huli.io/practice", "/practice/v2/")
MUTATING_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
TOKEN_NAME_RE = re.compile(r"(get[_ ]?token|obtener[_ ]?token|token\d*$)", re.I)
WRITE_SQL_RE = re.compile(
    r"\b(INSERT|UPDATE|DELETE|UPSERT|MERGE|TRUNCATE|CREATE|ALTER|DROP)\b",
    re.I,
)
SELECT_SQL_RE = re.compile(r"\bSELECT\b", re.I)
URL_RE = re.compile(r"https?://[^\s\"']+", re.I)


def _severity(name: str) -> int:
    try:
        return CLASS_ORDER.index(name)
    except ValueError:
        return 0


def _node_type(node: dict[str, Any]) -> str:
    return str(node.get("type") or "")


def _type_l(node: dict[str, Any]) -> str:
    return _node_type(node).lower()


def _params(node: dict[str, Any]) -> dict[str, Any]:
    params = node.get("parameters")
    return params if isinstance(params, dict) else {}


def _walk_strings(obj: Any) -> list[str]:
    out: list[str] = []
    if isinstance(obj, dict):
        for value in obj.values():
            out.extend(_walk_strings(value))
    elif isinstance(obj, list):
        for item in obj:
            out.extend(_walk_strings(item))
    elif isinstance(obj, str):
        out.append(obj)
    return out


def _first_method(params: dict[str, Any]) -> str:
    for key in ("method", "requestMethod"):
        value = params.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip().lstrip("=").upper()
    found: list[str] = []

    def hunt(obj: Any) -> None:
        if isinstance(obj, dict):
            for key, value in obj.items():
                if key in {"method", "requestMethod"} and isinstance(value, str) and value.strip():
                    found.append(value.strip().lstrip("=").upper())
                else:
                    hunt(value)
        elif isinstance(obj, list):
            for item in obj:
                hunt(item)

    hunt(params)
    return found[0] if found else "GET"


def _urls(params: dict[str, Any]) -> list[str]:
    urls: list[str] = []
    raw = params.get("url")
    if isinstance(raw, str) and raw.strip():
        urls.append(raw.strip().lstrip("="))
    for text in _walk_strings(params):
        urls.extend(URL_RE.findall(text))
    # de-dupe, preserve order
    seen = set()
    out = []
    for url in urls:
        if url not in seen:
            seen.add(url)
            out.append(url)
    return out


def _safe_url(url: str) -> str:
    stripped = url.split("?", 1)[0]
    if len(stripped) > 180:
        return stripped[:180] + "..."
    return stripped


def _is_huli(url: str) -> bool:
    lower = url.lower()
    return any(marker in lower for marker in HULI_MARKERS)


def _is_token_endpoint(url: str, node_name: str) -> bool:
    hay = f"{url} {node_name}".lower()
    if "oauth" in hay or "/token" in hay or "get_token" in hay:
        return True
    if TOKEN_NAME_RE.search(node_name or ""):
        return True
    return False


def _is_messaging_url(url: str) -> bool:
    lower = url.lower()
    return any(
        marker in lower
        for marker in (
            "graph.facebook.com",
            "whatsapp",
            "waba",
            "api.telegram.org",
            "api.twilio.com",
        )
    )


def _db_operation(node: dict[str, Any]) -> Optional[str]:
    params = _params(node)
    op = params.get("operation")
    if isinstance(op, str) and op.strip():
        return op.strip()
    return None


def _query_text(node: dict[str, Any]) -> str:
    params = _params(node)
    query = params.get("query")
    return query if isinstance(query, str) else ""


def _is_write_query(query: str) -> bool:
    if not query.strip():
        return True
    if WRITE_SQL_RE.search(query):
        return True
    if SELECT_SQL_RE.search(query):
        return False
    return True


def triggers_of(data: dict[str, Any]) -> list[str]:
    found: list[str] = []
    for node in data.get("nodes") or []:
        if not isinstance(node, dict):
            continue
        ntype = _node_type(node)
        label = TRIGGER_TYPES.get(ntype)
        if label and label not in found:
            found.append(label)
        elif ntype.lower().endswith("trigger") and "trigger" not in found:
            found.append("trigger")
    return found or ["unknown"]


def classify_workflow(data: dict[str, Any]) -> dict[str, Any]:
    """Return side-effect classification. Highest class wins; reasons stay secret-safe."""
    classes: set[str] = set()
    reasons: list[dict[str, str]] = []

    nodes = data.get("nodes") or []
    if not isinstance(nodes, list):
        nodes = []

    for node in nodes:
        if not isinstance(node, dict):
            continue
        name = str(node.get("name") or "")
        ntype = _node_type(node)
        tl = ntype.lower()
        params = _params(node)

        if ntype in MESSAGE_TYPES or any(marker in tl for marker in WHATSAPP_TYPE_MARKERS):
            classes.add("message-patient")
            reasons.append(
                {
                    "class": "message-patient",
                    "node": name,
                    "type": ntype,
                    "detail": "messaging node",
                }
            )

        if ntype in DB_TYPES or tl.endswith(".postgres") or tl.endswith(".supabase"):
            op = _db_operation(node)
            op_l = (op or "").lower()
            write = False
            detail = "db node"
            if op_l in DB_WRITE_OPS:
                write = True
                detail = f"operation={op}"
            elif op_l in {"executequery"} or (ntype.endswith("postgres") and op_l == "executequery"):
                write = _is_write_query(_query_text(node))
                detail = "executeQuery " + ("write" if write else "select")
            elif op is None:
                # n8n postgres/supabase default operation is insert
                write = True
                detail = "default write operation"
            elif op_l in DB_READ_OPS:
                write = False
            else:
                write = True
                detail = f"unknown operation={op} (default-deny write)"
            if write:
                classes.add("write-db")
                reasons.append(
                    {
                        "class": "write-db",
                        "node": name,
                        "type": ntype,
                        "detail": detail,
                    }
                )

        if ntype.endswith("httpRequest") or tl.endswith("httprequest"):
            method = _first_method(params)
            for url in _urls(params):
                if _is_messaging_url(url):
                    classes.add("message-patient")
                    reasons.append(
                        {
                            "class": "message-patient",
                            "node": name,
                            "type": ntype,
                            "detail": f"{method} messaging http",
                        }
                    )
                if _is_huli(url) and method in MUTATING_METHODS and not _is_token_endpoint(url, name):
                    classes.add("mutate-huli")
                    reasons.append(
                        {
                            "class": "mutate-huli",
                            "node": name,
                            "type": ntype,
                            "detail": f"{method} {_safe_url(url)}",
                        }
                    )

    if not classes:
        classes.add("read")

    ranked = sorted(classes, key=_severity)
    primary = ranked[-1]
    trig = triggers_of(data)
    settings = data.get("settings") if isinstance(data.get("settings"), dict) else {}
    return {
        "id": data.get("id"),
        "name": data.get("name"),
        "side_effect_class": primary,
        "classes": ranked,
        "availableInMCP": bool(settings.get("availableInMCP")),
        "timezone": settings.get("timezone"),
        "trigger": trig[0],
        "triggers": trig,
        "reasons": reasons,
    }
