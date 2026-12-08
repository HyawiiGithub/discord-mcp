from formatting import (
    clamp_limit,
    clamp_timeout,
    encode_emoji,
    format_message,
    format_messages,
)


def test_format_message_basic():
    msg = {
        "id": "1",
        "author": {"id": "u1", "username": "alice", "global_name": "Alice"},
        "content": "hi",
        "timestamp": "2026-01-01T00:00:00Z",
        "mentions": [{"id": "bot1"}],
        "message_reference": {"message_id": "0"},
    }
    out = format_message(msg, bot_id="bot1")
    assert out["id"] == "1"
    assert out["author"]["name"] == "Alice"
    assert out["mentions_bot"] is True
    assert out["reply_to"] == "0"


def test_format_messages_newest_last():
    msgs = [
        {"id": "2", "author": {"id": "u", "username": "u"}, "content": "second", "timestamp": "t2", "mentions": []},
        {"id": "1", "author": {"id": "u", "username": "u"}, "content": "first", "timestamp": "t1", "mentions": []},
    ]
    out = format_messages(msgs, bot_id="b")
    assert [m["id"] for m in out] == ["1", "2"]


def test_clamp_limit():
    assert clamp_limit(None) == 20
    assert clamp_limit(5) == 5
    assert clamp_limit(0) == 1
    assert clamp_limit(1000) == 100
    assert clamp_limit("abc") == 20


def test_clamp_timeout():
    assert clamp_timeout(None) == 25
    assert clamp_timeout(10) == 10
    assert clamp_timeout(0) == 1
    assert clamp_timeout(100) == 55
    assert clamp_timeout("x") == 25


def test_encode_emoji():
    assert encode_emoji("👍") != ""
    assert encode_emoji("custom:123") == "custom:123"
