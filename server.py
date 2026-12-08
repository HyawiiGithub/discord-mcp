#!/usr/bin/env python3
"""MCP server that gives an AI agent hands and ears on Discord.

Talks to the Discord REST API directly (no gateway, no discord.py). The agent
is the brain; this server only relays messages, channels, guilds and reactions.
Bot token is read from DISCORD_BOT_TOKEN.
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

# Optional: load discord-mcp/.env if present (does not override real env vars).
_env_file = Path(__file__).resolve().parent / ".env"
if _env_file.exists():
    for _line in _env_file.read_text(encoding="utf-8").splitlines():
        _line = _line.strip()
        if not _line or _line.startswith("#") or "=" not in _line:
            continue
        _key, _, _val = _line.partition("=")
        _key = _key.strip()
        _val = _val.strip().strip('"').strip("'")
        if _key and _key not in os.environ:
            os.environ[_key] = _val

import httpx
from mcp.server.mcpserver import MCPServer

from cursor import CursorStore
from formatting import (
    clamp_limit,
    clamp_timeout,
    encode_emoji,
    format_message,
    format_messages,
)


def _is_remote() -> bool:
    return os.getenv("DISCORD_MCP_MODE", "local").strip().lower() == "remote"

DISCORD_API = "https://discord.com/api/v10"
TOKEN = os.environ.get("DISCORD_BOT_TOKEN", "").strip()

mcp = MCPServer("discord-mcp")

_cursor = CursorStore()
_bot_id: Optional[str] = None
_message_channels: dict = {}


def _headers() -> dict:
    if not TOKEN:
        raise RuntimeError(
            "DISCORD_BOT_TOKEN is not set. Export it in your environment before "
            "starting the server (see README.md)."
        )
    return {"Authorization": f"Bot {TOKEN}", "Content-Type": "application/json"}


def _explain(resp: httpx.Response, action: str) -> str:
    code = resp.status_code
    if code == 401:
        return "Bad or missing bot token (401). Check DISCORD_BOT_TOKEN."
    if code == 403:
        return (
            f"Missing permissions for {action} (403). Make sure the bot has the "
            "required permission in that channel/server. If messages come back "
            "empty, enable the Message Content intent in the Developer Portal."
        )
    if code == 404:
        return f"Unknown channel/guild/message (404) for {action}."
    try:
        detail = resp.json()
    except Exception:
        detail = resp.text
    return f"Discord API error {code} for {action}: {detail}"


def _bot_user_id() -> Optional[str]:
    global _bot_id
    if _bot_id:
        return _bot_id
    try:
        with httpx.Client(timeout=20) as client:
            resp = client.get(f"{DISCORD_API}/users/@me", headers=_headers())
        if resp.status_code < 400:
            _bot_id = resp.json().get("id")
    except Exception:
        _bot_id = None
    return _bot_id


def _fetch_messages(
    channel_id: str, after: Optional[str], limit: int
) -> List[Dict[str, Any]]:
    params: Dict[str, Any] = {"limit": limit}
    if after:
        params["after"] = after
    with httpx.Client(timeout=20) as client:
        resp = client.get(
            f"{DISCORD_API}/channels/{channel_id}/messages",
            headers=_headers(),
            params=params,
        )
        if resp.status_code >= 400:
            raise RuntimeError(_explain(resp, "read_messages"))
        return resp.json()


@mcp.tool()
def send_message(channel_id: str, content: str) -> dict:
    """Post a message to a Discord channel. Returns the message id and jump link."""
    if _is_remote():
        import remote
        return remote.send_message(channel_id, content)
    if not isinstance(content, str) or len(content) == 0:
        raise ValueError("content must be a non-empty string.")
    if len(content) > 2000:
        raise ValueError(
            f"Message is {len(content)} characters; Discord's limit is 2000."
        )
    if not channel_id:
        raise ValueError("channel_id is required.")

    with httpx.Client(timeout=20) as client:
        resp = client.post(
            f"{DISCORD_API}/channels/{channel_id}/messages",
            headers=_headers(),
            json={"content": content},
        )
        if resp.status_code >= 400:
            raise RuntimeError(_explain(resp, "send_message"))
        data = resp.json()

        guild_id = None
        try:
            ch = client.get(
                f"{DISCORD_API}/channels/{channel_id}", headers=_headers()
            )
            if ch.status_code < 400:
                guild_id = ch.json().get("guild_id")
        except Exception:
            guild_id = None

    msg_id = data.get("id")
    if msg_id:
        _cursor.set(channel_id, msg_id)
        _message_channels[msg_id] = channel_id
    if guild_id:
        jump = f"https://discord.com/channels/{guild_id}/{channel_id}/{msg_id}"
    else:
        jump = f"https://discord.com/channels/@me/{channel_id}/{msg_id}"
    return {"message_id": msg_id, "jump_url": jump, "channel_id": channel_id}


@mcp.tool()
def list_channels(guild_id: str | None = None) -> list:
    """List text channels the bot can see. Pass guild_id to scope to one server."""
    if _is_remote():
        import remote
        return remote.list_channels(guild_id)
    result = []
    with httpx.Client(timeout=30) as client:
        headers = _headers()

        if guild_id:
            guilds = [{"id": guild_id, "name": guild_id}]
        else:
            resp = client.get(f"{DISCORD_API}/users/@me/guilds", headers=headers)
            if resp.status_code >= 400:
                raise RuntimeError(_explain(resp, "list_guilds"))
            guilds = resp.json()

        TEXT_TYPES = {0, 5, 10, 11, 12}  # text, announcement, threads
        for g in guilds:
            gid = g["id"]
            r = client.get(f"{DISCORD_API}/guilds/{gid}/channels", headers=headers)
            if r.status_code >= 400:
                continue
            for c in r.json():
                if c.get("type") in TEXT_TYPES:
                    result.append(
                        {
                            "id": c["id"],
                            "name": c.get("name"),
                            "type": c.get("type"),
                            "guild_id": gid,
                        }
                    )
    return result


@mcp.tool()
def list_guilds() -> list:
    """List servers (guilds) the bot is in."""
    if _is_remote():
        import remote
        return remote.list_guilds()
    with httpx.Client(timeout=20) as client:
        resp = client.get(f"{DISCORD_API}/users/@me/guilds", headers=_headers())
        if resp.status_code >= 400:
            raise RuntimeError(_explain(resp, "list_guilds"))
        return [{"id": g["id"], "name": g["name"]} for g in resp.json()]


@mcp.tool()
def read_messages(
    channel_id: str,
    after_message_id: Optional[str] = None,
    limit: int = 20,
) -> list:
    """Read recent messages from a channel (newest last).

    Uses the stored per-channel cursor when after_message_id is omitted, so
    repeated calls don't replay old messages. Pass after_message_id to override.
    Returns id, author (id + name), content, timestamp, mentions_bot, reply_to.
    """
    if _is_remote():
        import remote
        return remote.read_messages(channel_id, after_message_id, limit)
    if not channel_id:
        raise ValueError("channel_id is required.")
    limit = clamp_limit(limit)
    after = after_message_id or _cursor.get(channel_id)
    raw = _fetch_messages(channel_id, after, limit)
    bot_id = _bot_user_id()
    out = format_messages(raw, bot_id)
    if out:
        _cursor.set(channel_id, out[-1]["id"])
        for m in out:
            if m.get("id"):
                _message_channels[m["id"]] = channel_id
    return out


@mcp.tool()
def wait_for_messages(
    channel_id: str,
    after_message_id: Optional[str] = None,
    timeout_seconds: int = 25,
) -> list:
    """Long-poll a channel until new messages arrive or the timeout elapses.

    Returns new messages (newest last) or an empty list on timeout. Never waits
    longer than timeout_seconds (clamped to 1..55).
    """
    if _is_remote():
        import remote
        return remote.wait_for_messages(channel_id, after_message_id, timeout_seconds)
    if not channel_id:
        raise ValueError("channel_id is required.")
    timeout = clamp_timeout(timeout_seconds)
    after = after_message_id or _cursor.get(channel_id)
    deadline = time.monotonic() + timeout
    poll_interval = 1.5

    while time.monotonic() < deadline:
        try:
            raw = _fetch_messages(channel_id, after, 50)
        except RuntimeError:
            raise
        if raw:
            bot_id = _bot_user_id()
            out = format_messages(raw, bot_id)
            if out:
                _cursor.set(channel_id, out[-1]["id"])
                for m in out:
                    if m.get("id"):
                        _message_channels[m["id"]] = channel_id
            return out
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        time.sleep(min(poll_interval, remaining))

    return []


@mcp.tool()
def reply_to_message(
    message_id: str,
    content: str,
    channel_id: Optional[str] = None,
) -> dict:
    """Reply in-thread to a message. Returns the new message id and jump link.

    channel_id is optional if the message was seen by read_messages/wait_for_messages
    in this process; otherwise pass it explicitly.
    """
    if _is_remote():
        import remote
        return remote.reply_to_message(message_id, content, channel_id)
    if not message_id:
        raise ValueError("message_id is required.")
    if not isinstance(content, str) or not content:
        raise ValueError("content must be a non-empty string.")
    if len(content) > 2000:
        raise ValueError(f"Message is {len(content)} chars; limit is 2000.")

    ch = channel_id or _message_channels.get(message_id)
    if not ch:
        raise ValueError(
            "channel_id is required to reply (pass it explicitly, or read the "
            "message first in this process)."
        )

    with httpx.Client(timeout=20) as client:
        resp = client.post(
            f"{DISCORD_API}/channels/{ch}/messages",
            headers=_headers(),
            json={
                "content": content,
                "message_reference": {
                    "message_id": message_id,
                    "channel_id": ch,
                    "fail_if_not_exists": False,
                },
            },
        )
        if resp.status_code >= 400:
            raise RuntimeError(_explain(resp, "reply_to_message"))
        data = resp.json()

    msg_id = data.get("id")
    if msg_id:
        _cursor.set(ch, msg_id)
    return {"message_id": msg_id, "channel_id": ch}


@mcp.tool()
def react(message_id: str, emoji: str, channel_id: Optional[str] = None) -> dict:
    """Add a reaction to a message. emoji may be a unicode emoji or name:id."""
    if _is_remote():
        import remote
        return remote.react(message_id, emoji, channel_id)
    if not message_id:
        raise ValueError("message_id is required.")
    if not emoji:
        raise ValueError("emoji is required.")
    channel_id = channel_id or _message_channels.get(message_id)
    if not channel_id:
        raise ValueError("channel_id is required to react (pass it explicitly).")

    enc = encode_emoji(emoji)
    with httpx.Client(timeout=20) as client:
        resp = client.put(
            f"{DISCORD_API}/channels/{channel_id}/messages/{message_id}/reactions/{enc}/@me",
            headers=_headers(),
        )
        if resp.status_code >= 400:
            raise RuntimeError(_explain(resp, "react"))
    return {"ok": True, "message_id": message_id, "emoji": emoji}


def selftest() -> int:
    """Verify the token works by calling /users/@me."""
    if not TOKEN:
        print("DISCORD_BOT_TOKEN is not set.", file=sys.stderr)
        return 1
    try:
        with httpx.Client(timeout=20) as client:
            resp = client.get(f"{DISCORD_API}/users/@me", headers=_headers())
        if resp.status_code == 401:
            print("Bad token (401).", file=sys.stderr)
            return 1
        if resp.status_code >= 400:
            print(_explain(resp, "selftest"), file=sys.stderr)
            return 1
        data = resp.json()
        print(f"OK: logged in as {data.get('username')}#{data.get('discriminator')} (id {data.get('id')})")
        return 0
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1


def _do_link() -> int:
    import remote
    import time

    relay_url = os.getenv("DISCORD_MCP_RELAY_URL")
    # allow --relay-url
    if "--relay-url" in sys.argv:
        i = sys.argv.index("--relay-url")
        if i + 1 < len(sys.argv):
            relay_url = sys.argv[i + 1]
    if not relay_url:
        relay_url = "http://localhost:8000"
    remote.CONFIG_PATH  # ensure path
    # temporarily override base url via env
    os.environ["DISCORD_MCP_RELAY_URL"] = relay_url

    with __import__("httpx").Client(timeout=20) as c:
        r = c.post(f"{relay_url.rstrip('/')}/link/start")
        if r.status_code >= 400:
            print(f"link/start failed: {r.status_code} {r.text}", file=sys.stderr)
            return 1
        data = r.json()
    code = data["code"]
    secret = data["device_secret"]
    cfg = remote.load_config()
    cfg["relay_url"] = relay_url
    cfg["device_secret"] = secret
    cfg["pending_code"] = code
    remote.save_config(cfg)

    print(f"\nYour link code: {code}\n")
    print("In Discord, DM the bot or run in a server where the bot is present:")
    print(f"  /link {code}\n")
    print("Waiting for you to claim it (up to 5 minutes)...")

    deadline = time.time() + 300
    while time.time() < deadline:
        time.sleep(2)
        try:
            with __import__("httpx").Client(timeout=20) as c:
                r = c.post(
                    f"{relay_url.rstrip('/')}/link/claim",
                    json={"device_secret": secret},
                )
        except Exception as e:
            print(f"poll error: {e}", file=sys.stderr)
            continue
        if r.status_code == 202:
            continue
        if r.status_code >= 400:
            print(f"claim failed: {r.status_code} {r.text}", file=sys.stderr)
            return 1
        tok = r.json().get("token")
        if tok:
            cfg = remote.load_config()
            cfg["token"] = tok
            cfg.pop("device_secret", None)
            cfg.pop("pending_code", None)
            remote.save_config(cfg)
            print("\nLinked successfully. Token saved.")
            return 0
    print("Timed out waiting for claim.", file=sys.stderr)
    return 1


def main() -> None:
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    if sys.argv[1:2] == ["link"]:
        sys.exit(_do_link())

    import argparse

    parser = argparse.ArgumentParser(description="Discord MCP server")
    parser.add_argument(
        "--transport",
        choices=["stdio", "http"],
        default="stdio",
        help="Transport to use (default: stdio).",
    )
    parser.add_argument("--host", default="127.0.0.1", help="HTTP bind host.")
    parser.add_argument("--port", type=int, default=8000, help="HTTP bind port.")
    parser.add_argument(
        "--cursor-path",
        default=None,
        help="Path to cursor state file (default: data/cursor.json or CURSOR_PATH env).",
    )
    args = parser.parse_args()

    global _cursor
    if args.cursor_path:
        _cursor = CursorStore(args.cursor_path)

    if args.transport == "http":
        import anyio

        async def _run_http():
            await mcp.run_streamable_http_async(host=args.host, port=args.port)

        anyio.run(_run_http)
    else:
        mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
