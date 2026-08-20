"""n8n-axi CLI. v1 is git-only: inventory, show, classify, redact, audit."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Optional

from n8n_axi import CONFIG_VERSION, __version__
from n8n_axi.argv_guard import refuse_token_argv
from n8n_axi.audit import append_entry, audit_path, config_path, read_entries
from n8n_axi.classify import classify_workflow
from n8n_axi.envelope import build, emit
from n8n_axi.errors import (
    AxiError,
    EXIT_OK,
    EXIT_USAGE,
    forbidden_plane,
    live_disabled,
    not_found,
    redaction_failed,
    usage,
)
from n8n_axi.git_source import find_workflow, layer_of, load_workflows
from n8n_axi.redact import check_document, redact_document

ALLOWED_COMMANDS = ("version", "inventory", "show", "classify", "redact", "audit")
FORBIDDEN_COMMANDS = {
    "run",
    "activate",
    "deactivate",
    "update",
    "deploy",
    "rollback",
    "credentials",
    "credential",
    "executions",
    "execution",
    "exec",
    "publish",
    "test",
    "retry",
    "import",
    "export",
}
LIVE_ONLY_COMMANDS = {"diff"}
ALLOWED_SOURCE = {"git"}
ALLOWED_ENV = {"git"}

USAGE = (
    "n8n-axi <command> [args]\n"
    "\n"
    "Commands:\n"
    "  version\n"
    "  inventory [--source git] [--env git]\n"
    "  show <id-or-name> [--source git]\n"
    "  classify <id-or-name>\n"
    "  redact --check [path]\n"
    "  audit --show\n"
    "\n"
    "v1 is git-only. No live n8n, no activate, no run, no deploy."
)


def _take_flag(args: list[str], names: set[str]) -> tuple[Optional[str], list[str]]:
    remaining: list[str] = []
    value: Optional[str] = None
    i = 0
    while i < len(args):
        arg = args[i]
        name = arg.split("=", 1)[0]
        if name in names:
            if "=" in arg:
                value = arg.split("=", 1)[1]
            elif i + 1 < len(args) and not args[i + 1].startswith("-"):
                value = args[i + 1]
                i += 1
            else:
                value = ""
        else:
            remaining.append(arg)
        i += 1
    return value, remaining


def _take_switch(args: list[str], names: set[str]) -> tuple[bool, list[str]]:
    remaining: list[str] = []
    found = False
    for arg in args:
        if arg in names:
            found = True
        else:
            remaining.append(arg)
    return found, remaining


def _reject_source_env(source: Optional[str], env: Optional[str]) -> tuple[str, str]:
    source = "git" if source is None else source.strip()
    env = "git" if env is None else env.strip()
    if source == "live":
        raise live_disabled("v1 is git-only; --source live is disabled")
    if source not in ALLOWED_SOURCE:
        raise live_disabled(f"v1 is git-only; --source {source} is disabled")
    if env == "prod":
        raise forbidden_plane("prod env is forbidden in v1")
    if env not in ALLOWED_ENV:
        raise forbidden_plane(f"env {env} is forbidden in v1; only git is allowed")
    return source, env


def _scan_source_env(argv: list[str]) -> tuple[str, str]:
    source: Optional[str] = None
    env: Optional[str] = None
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg.startswith("--source="):
            source = arg.split("=", 1)[1]
        elif arg == "--source" and i + 1 < len(argv) and not argv[i + 1].startswith("-"):
            source = argv[i + 1]
            i += 1
        elif arg.startswith("--env="):
            env = arg.split("=", 1)[1]
        elif arg == "--env" and i + 1 < len(argv) and not argv[i + 1].startswith("-"):
            env = argv[i + 1]
            i += 1
        i += 1
    return _reject_source_env(source, env)


def _parse_source_env(args: list[str]) -> tuple[str, str, list[str]]:
    source, rest = _take_flag(args, {"--source"})
    env, rest = _take_flag(rest, {"--env"})
    source_v, env_v = _reject_source_env(source, env)
    return source_v, env_v, rest


def _inventory_row(record: Any) -> dict[str, Any]:
    classification = classify_workflow(record.data)
    settings = record.data.get("settings") if isinstance(record.data.get("settings"), dict) else {}
    return {
        "id": record.workflow_id,
        "name": record.name,
        "path": record.relpath,
        "layer": layer_of(record.relpath),
        "active": bool(record.data.get("active")),
        "availableInMCP": bool(settings.get("availableInMCP")),
        "timezone": settings.get("timezone"),
        "trigger": classification["trigger"],
        "side_effect_class": classification["side_effect_class"],
        "classes": classification["classes"],
    }


def cmd_version(_args: list[str]) -> tuple[dict[str, Any], list[str], list[str], bool]:
    return (
        {
            "name": "n8n-axi",
            "version": __version__,
            "config_version": CONFIG_VERSION,
            "source": "git-only",
            "live": False,
            "config_path": str(config_path()),
            "audit_path": str(audit_path()),
        },
        [],
        [],
        False,
    )


def cmd_inventory(args: list[str]) -> tuple[dict[str, Any], list[str], list[str], bool]:
    _source, _env, rest = _parse_source_env(args)
    if rest:
        raise usage(f"unexpected arguments: {' '.join(rest)}")
    root, records = load_workflows()
    warnings: list[str] = []
    seen: dict[str, list[str]] = {}
    workflows = []
    for record in records:
        row = _inventory_row(record)
        workflows.append(row)
        if record.workflow_id:
            seen.setdefault(record.workflow_id, []).append(record.relpath)
        else:
            warnings.append(f"missing-id: {record.relpath} ({record.name})")
    for wid, paths in sorted(seen.items()):
        if len(paths) > 1:
            warnings.append(f"duplicate-id: {wid} at {', '.join(paths)}")
    ids = [row["id"] for row in workflows if row["id"]]
    return (
        {
            "source": "git",
            "root": str(root),
            "count": len(workflows),
            "workflows": workflows,
        },
        warnings,
        ids,
        False,
    )


def _resolve(id_or_name: str) -> tuple[list[Any], list[str]]:
    _root, records = load_workflows()
    matches, warnings = find_workflow(records, id_or_name)
    if not matches:
        raise not_found(f"workflow not found: {id_or_name}")
    return matches, warnings


def cmd_show(args: list[str]) -> tuple[dict[str, Any], list[str], list[str], bool]:
    _source, _env, rest = _parse_source_env(args)
    if not rest:
        raise usage("show requires <id-or-name>")
    if len(rest) > 1:
        raise usage("show accepts a single <id-or-name>")
    matches, warnings = _resolve(rest[0])
    items = []
    ids: list[str] = []
    redaction = False
    for record in matches:
        cleaned, hit = redact_document(record.data)
        redaction = redaction or hit
        classification = classify_workflow(record.data)
        items.append(
            {
                "id": record.workflow_id,
                "name": record.name,
                "path": record.relpath,
                "layer": layer_of(record.relpath),
                "active": bool(record.data.get("active")),
                "classification": classification,
                "workflow": cleaned,
                "redacted": True,
            }
        )
        if record.workflow_id:
            ids.append(record.workflow_id)
    result: dict[str, Any] = items[0] if len(items) == 1 else {"matches": items}
    return result, warnings, ids, redaction


def cmd_classify(args: list[str]) -> tuple[dict[str, Any], list[str], list[str], bool]:
    _source, _env, rest = _parse_source_env(args)
    if not rest:
        raise usage("classify requires <id-or-name>")
    if len(rest) > 1:
        raise usage("classify accepts a single <id-or-name>")
    matches, warnings = _resolve(rest[0])
    items = []
    ids: list[str] = []
    for record in matches:
        classification = classify_workflow(record.data)
        classification["path"] = record.relpath
        classification["id"] = record.workflow_id
        classification["name"] = record.name
        items.append(classification)
        if record.workflow_id:
            ids.append(record.workflow_id)
    result: dict[str, Any] = items[0] if len(items) == 1 else {"matches": items}
    return result, warnings, ids, False


def _check_path(path: Path) -> tuple[list[dict[str, Any]], int]:
    hits: list[dict[str, Any]] = []
    checked = 0
    if path.is_dir():
        files = sorted(p for p in path.rglob("*.json") if p.is_file())
    else:
        files = [path]
    for file_path in files:
        try:
            data = json.loads(file_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(data, dict) or "nodes" not in data:
            continue
        checked += 1
        try:
            rel = str(file_path)
        except ValueError:
            rel = str(file_path)
        hits.extend(check_document(data, rel))
    return hits, checked


def cmd_redact(args: list[str]) -> tuple[dict[str, Any], list[str], list[str], bool]:
    check, rest = _take_switch(args, {"--check"})
    if not check:
        raise usage("redact requires --check [path]")
    _source, _env, rest = _parse_source_env(rest)
    if len(rest) > 1:
        raise usage("redact --check accepts at most one path")
    if rest:
        target = Path(rest[0]).expanduser()
        if not target.exists():
            raise not_found(f"path not found: {target}")
    else:
        from n8n_axi.git_source import workflows_root

        target = workflows_root()
    hits, checked = _check_path(target)
    result = {"checked": checked, "hits": hits, "path": str(target)}
    if hits:
        raise redaction_failed(
            f"redaction heuristics hit {len(hits)} finding(s)",
            result=result,
        )
    return result, [], [], False


def cmd_audit(args: list[str]) -> tuple[dict[str, Any], list[str], list[str], bool]:
    show, rest = _take_switch(args, {"--show"})
    _source, _env, rest = _parse_source_env(rest)
    if not show or rest:
        raise usage("audit requires --show")
    path, entries = read_entries()
    return (
        {
            "path": str(path),
            "count": len(entries),
            "entries": entries,
        },
        [],
        [],
        False,
    )


HANDLERS = {
    "version": cmd_version,
    "inventory": cmd_inventory,
    "show": cmd_show,
    "classify": cmd_classify,
    "redact": cmd_redact,
    "audit": cmd_audit,
}


def _command_and_args(argv: list[str]) -> tuple[str, list[str]]:
    if not argv or argv[0] in {"-h", "--help", "help"}:
        raise usage(USAGE)
    if argv[0] in {"-V", "--version"}:
        return "version", argv[1:]
    command = argv[0]
    rest = argv[1:]
    if command in FORBIDDEN_COMMANDS:
        raise forbidden_plane(
            f"command {command} is execution/management plane and is forbidden in v1"
        )
    if command in LIVE_ONLY_COMMANDS:
        raise live_disabled(f"command {command} requires live n8n and is disabled in v1")
    if command not in ALLOWED_COMMANDS:
        raise usage(f"unknown command: {command}\n\n{USAGE}")
    return command, rest


def dispatch(argv: list[str]) -> tuple[dict[str, Any], int]:
    env = "git"
    command = argv[0] if argv else ""
    result: Any = {}
    warnings: list[str] = []
    workflow_ids: list[str] = []
    redaction = False
    ok = False
    error = None
    exit_code = EXIT_USAGE
    try:
        refuse_token_argv(argv)
        command, rest = _command_and_args(argv)
        _, env = _scan_source_env(rest)
        handler = HANDLERS[command]
        result, warnings, workflow_ids, redaction = handler(rest)
        ok = True
        exit_code = EXIT_OK
        error = None
    except AxiError as exc:
        command = command or (argv[0] if argv else "")
        result = exc.result if exc.result is not None else {}
        warnings = list(exc.warnings)
        error = exc.as_error()
        exit_code = exc.exit_code
        ok = False
        if exc.code in {"live-disabled", "forbidden-plane"}:
            redaction = False

    audit_warning = append_entry(
        argv=argv,
        env=env,
        command=command or "",
        workflow_ids=workflow_ids,
        result=result,
        redaction=redaction,
        ok=ok,
        exit_code=exit_code,
    )
    if audit_warning:
        warnings.append(audit_warning)

    payload = build(
        ok=ok,
        command=command or "",
        env=env,
        result=result,
        warnings=warnings,
        error=error,
    )
    return payload, exit_code


def main(argv: Optional[list[str]] = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    payload, exit_code = dispatch(args)
    emit(payload)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
