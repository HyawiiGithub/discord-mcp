"""Remote-mode client: talk to the shared relay instead of Discord."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx

CONFIG_PATH = Path(os.getenv("DISCORD_MCP_CONFIG", str(Path.home() / ".config" / "discord-mcp" / "config.json")))


def load_config() -> dict:
    if not CONFIG_PATH.exists():
        return {}
    try:
        return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_config(data: dict) -> None:
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    CONFIG_PATH.write_text(json.dumps(data, indent=2), encoding="utf-8")
    try:
        CONFIG_PATH.chmod(0o600)
    except OSError:
        pass


def _base_url() -> str:
    cfg = load_config()
    return (os.getenv("DISCORD_MCP_RELAY_URL") or cfg.get("relay_url") or "http://localhost:8000").rstrip("/")


def _token() -> str:
    cfg = load_config()
    tok = cfg.get("token")
    if not tok:
        raise RuntimeError("Not linked. Run `discord-mcp link` first.")
    return tok


def _headers() -> dict:
    return {"Authorization": f"Bearer {_token()}", "Content-Type": "application/json"}


def _raise(resp):
    if resp.status_code >= 400:
        raise RuntimeError(f"relay error {resp.status_code}: {resp.text}")


def list_guilds() -> List[dict]:
    with httpx.Client(timeout=20) as c:
        r = c.get(f"{_base_url()}/guilds", headers=_headers())
    _raise(r)
    return r.json()


def list_channels(guild_id=None) -> List[dict]:
    url = f"{_base_url()}/channels"
    params = {"guild_id": guild_id} if guild_id else {}
    with httpx.Client(timeout=20) as c:
        r = c.get(url, headers=_headers(), params=params)
    _raise(r)
    return r.json()


def send_message(channel_id: str, content: str) -> dict:
    with httpx.Client(timeout=20) as c:
        r = c.post(f"{_base_url()}/channels/{channel_id}/messages", headers=_headers(), json={"content": content})
    _raise(r)
    return r.json()


def read_messages(channel_id: str, after_message_id=None, limit: int = 20) -> List[dict]:
    params = {"limit": limit}
    if after_message_id:
        params["after"] = after_message_id
    with httpx.Client(timeout=20) as c:
        r = c.get(f"{_base_url()}/channels/{channel_id}/messages", headers=_headers(), params=params)
    _raise(r)
    return r.json()


def wait_for_messages(channel_id: str, after_message_id=None, timeout_seconds: int = 25) -> List[dict]:
    params = {"timeout_seconds": timeout_seconds}
    if after_message_id:
        params["after"] = after_message_id
    with httpx.Client(timeout=timeout_seconds + 5) as c:
        r = c.get(f"{_base_url()}/wait", headers=_headers(), params={"channel_id": channel_id, **params})
    _raise(r)
    return r.json()


def reply_to_message(message_id: str, content: str, channel_id: Optional[str] = None) -> dict:
    body = {"content": content}
    if channel_id:
        body["channel_id"] = channel_id
    with httpx.Client(timeout=20) as c:
        r = c.post(f"{_base_url()}/messages/{message_id}/reply", headers=_headers(), json=body)
    _raise(r)
    return r.json()


def react(message_id: str, emoji: str, channel_id: Optional[str] = None) -> dict:
    if not channel_id:
        raise ValueError("channel_id is required in remote mode.")
    from urllib.parse import quote
    enc = emoji
    if ":" not in emoji or not emoji.split(":")[-1].isdigit():
        enc = quote(emoji, safe="")
    with httpx.Client(timeout=20) as c:
        r = c.put(f"{_base_url()}/messages/{message_id}/reactions/{enc}", headers=_headers(), params={"channel_id": channel_id})
    _raise(r)
    return r.json()
