#!/usr/bin/env python3
"""Verify the bot token works and send one test message to a channel.

Usage:
    python test_send.py <channel_id> [message]
"""

import os
import sys
from pathlib import Path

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

DISCORD_API = "https://discord.com/api/v10"


def main() -> int:
    token = os.environ.get("DISCORD_BOT_TOKEN", "").strip()
    if not token:
        print("DISCORD_BOT_TOKEN is not set.", file=sys.stderr)
        return 1
    if len(sys.argv) < 2:
        print("Usage: python test_send.py <channel_id> [message]", file=sys.stderr)
        return 1
    channel_id = sys.argv[1]
    content = sys.argv[2] if len(sys.argv) > 2 else "MCP self-test message."

    headers = {"Authorization": f"Bot {token}", "Content-Type": "application/json"}
    with httpx.Client(timeout=20) as client:
        me = client.get(f"{DISCORD_API}/users/@me", headers=headers)
        if me.status_code == 401:
            print("Bad token (401).", file=sys.stderr)
            return 1
        if me.status_code >= 400:
            print(f"Token check failed: {me.status_code} {me.text}", file=sys.stderr)
            return 1
        print(f"Token OK: {me.json().get('username')}")

        resp = client.post(
            f"{DISCORD_API}/channels/{channel_id}/messages",
            headers=headers,
            json={"content": content},
        )
        if resp.status_code == 403:
            print("Missing permissions (403).", file=sys.stderr)
            return 1
        if resp.status_code == 404:
            print("Unknown channel (404).", file=sys.stderr)
            return 1
        if resp.status_code >= 400:
            print(f"Send failed: {resp.status_code} {resp.text}", file=sys.stderr)
            return 1
        data = resp.json()
        print(f"Sent message id {data.get('id')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
