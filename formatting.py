"""Serialise Discord messages into a stable, agent-friendly shape."""
from __future__ import annotations

from typing import Any, Dict, List
from urllib.parse import quote


def format_message(msg: Dict[str, Any], bot_id: str | None = None) -> Dict[str, Any]:
    author = msg.get("author") or {}
    mentions = msg.get("mentions") or []
    mention_ids = {m.get("id") for m in mentions if isinstance(m, dict)}
    mentions_bot = bool(bot_id and bot_id in mention_ids)
    ref = msg.get("message_reference") or {}
    return {
        "id": msg.get("id"),
        "author": {
            "id": author.get("id"),
            "name": author.get("global_name") or author.get("username"),
        },
        "content": msg.get("content", ""),
        "timestamp": msg.get("timestamp"),
        "mentions_bot": mentions_bot,
        "reply_to": ref.get("message_id"),
    }


def format_messages(msgs: List[Dict[str, Any]], bot_id: str | None = None) -> List[Dict[str, Any]]:
    out = [format_message(m, bot_id) for m in msgs]
    # Discord returns newest-first; present newest-last.
    out.reverse()
    return out


def clamp_limit(value: int | None, default: int = 20, maximum: int = 100) -> int:
    try:
        n = int(value) if value is not None else default
    except (TypeError, ValueError):
        n = default
    return max(1, min(n, maximum))


def clamp_timeout(value: int | None, default: int = 25, maximum: int = 55) -> int:
    try:
        n = int(value) if value is not None else default
    except (TypeError, ValueError):
        n = default
    return max(1, min(n, maximum))


def encode_emoji(emoji: str) -> str:
    # Custom emoji come as name:id (one colon, numeric id) and must not be quoted.
    if ":" in emoji:
        name, _, eid = emoji.partition(":")
        if name and eid.isdigit():
            return emoji
    return quote(emoji, safe="")
