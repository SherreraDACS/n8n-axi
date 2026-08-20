"""Refuse tokens on argv so they never land in shell history or the audit log."""

from __future__ import annotations

import re

from n8n_axi.errors import auth

TOKEN_FLAGS = {
    "--token",
    "--api-key",
    "--api_key",
    "--apikey",
    "--n8n-api-key",
    "--n8n_api_key",
    "--password",
    "--secret",
    "--access-token",
    "--authorization",
}

JWT_RE = re.compile(r"^eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.")
PREFIX_RE = re.compile(r"^(sbp_|sbn_|sk-live-|sk-test-|ghp_|github_pat_)")


def _flag_name(arg: str) -> str:
    if arg.startswith("--") and "=" in arg:
        return arg.split("=", 1)[0]
    return arg


def looks_like_token_value(value: str) -> bool:
    if not value or value.startswith("-"):
        return False
    if JWT_RE.search(value):
        return True
    if PREFIX_RE.search(value):
        return True
    return False


def refuse_token_argv(argv: list[str]) -> None:
    """Raise if argv contains a token flag or a token-shaped value."""
    for arg in argv:
        name = _flag_name(arg)
        if name in TOKEN_FLAGS:
            raise auth("tokens are not accepted on argv; use env vars outside the git worktree")
        if arg.startswith("--") and "=" in arg:
            _, value = arg.split("=", 1)
            if looks_like_token_value(value):
                raise auth("tokens are not accepted on argv; use env vars outside the git worktree")
            continue
        if looks_like_token_value(arg):
            raise auth("tokens are not accepted on argv; use env vars outside the git worktree")
