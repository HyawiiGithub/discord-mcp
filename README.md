# discord-mcp

Give your coding agent hands and ears on Discord.

`discord-mcp` is a small [Model Context Protocol](https://modelcontextprotocol.io)
server that wraps the Discord REST API. It exposes tools like `send_message`,
`read_messages`, `wait_for_messages`, `reply_to_message` and `react`, so any
MCP-capable agent (Freebuff, Claude Code, Codex, ...) can read and post in your
Discord servers using a bot you control.

**Design idea:** your agent stays your agent. This server holds no model, no API
key and no prompt. It is only the bridge between your agent and Discord. Each
person installs it, points it at their own Discord bot token, and connects it to
their own agent. No shared backend, no shared credentials.

## Tools

| Tool | Args | Returns |
|---|---|---|
| `send_message` | `channel_id`, `content` | message id + jump url |
| `list_guilds` | — | servers the bot is in |
| `list_channels` | `guild_id?` | text channels |
| `read_messages` | `channel_id`, `after_message_id?`, `limit?` (default 20, max 100) | messages (newest last) |
| `wait_for_messages` | `channel_id`, `after_message_id?`, `timeout_seconds?` (default 25, max 55) | new messages or `[]` on timeout |
| `reply_to_message` | `message_id`, `content`, `channel_id?` | new message id |
| `react` | `message_id`, `emoji`, `channel_id?` | `{ok: true}` |

`read_messages`/`wait_for_messages` return objects with `id`, `author` (`id` +
`name`), `content`, `timestamp`, `mentions_bot`, `reply_to`.

## Quick start

```bash
git clone <repo>
cd discord-mcp
python -m venv .venv
# Windows: .venv\Scripts\activate
source .venv/bin/activate
pip install -e .
cp .env.example .env   # then edit .env and set DISCORD_BOT_TOKEN
discord-mcp --selftest # should print "OK: logged in as ..."
```

Install directly from git (no clone):

```bash
pip install "git+https://github.com/<user>/<repo>.git#subdirectory=discord-mcp"
```

## Create the Discord bot

1. https://discord.com/developers/applications -> **New Application**.
2. **Bot** tab -> **Add Bot**.
3. Under **Token**, **Reset Token** / **Copy** -> put it in `DISCORD_BOT_TOKEN`.
4. **Privileged Gateway Intents**: enable **Message Content Intent** (REQUIRED -
   without it the bot receives empty message content). Server Members is optional.
5. **OAuth2 -> URL Generator**: scopes `bot`; permissions `Send Messages`,
   `Read Message History`, `Add Reactions`, `Create Public Threads` (optional).
   Open the generated URL and invite the bot to your server.

### Message Content intent (important)

Discord does not send message text to bots unless the **Message Content Intent**
is enabled in the Developer Portal *and* the bot is under 100 servers (or
verified). If `read_messages` returns empty content, that is almost always the
cause. Toggle: Bot tab -> Privileged Gateway Intents -> Message Content Intent.

## Register as an MCP server

### Freebuff
Settings -> MCP servers -> add local stdio server:
- Command: `discord-mcp` (or full path to `discord-mcp.exe`)
- Args: `[]`
- Env: `DISCORD_BOT_TOKEN=...`

### Claude Code
```bash
claude mcp add discord -- discord-mcp
# with env:
claude mcp add discord -e DISCORD_BOT_TOKEN=your_token -- discord-mcp
```

### Codex / generic JSON
```json
{
  "mcpServers": {
    "discord": {
      "command": "discord-mcp",
      "args": [],
      "env": { "DISCORD_BOT_TOKEN": "your_token_here" }
    }
  }
}
```

For a space in the install path, use the full executable path instead of `discord-mcp`.

## Configuration

| Env var | Default | Description |
|---|---|---|
| `DISCORD_BOT_TOKEN` | (required) | Bot token |
| `CURSOR_PATH` | `data/cursor.json` | Where read cursors are stored |
| `DISCORD_MCP_LOG_LEVEL` | `INFO` | Log level |

## Cursor state

`read_messages`/`wait_for_messages` advance a per-channel cursor stored in
`data/cursor.json` (or `CURSOR_PATH`), so repeated reads don't replay old
messages. To reset: delete the file, or pass `after_message_id` explicitly.

## Docker

```bash
docker build -t discord-mcp .
docker run --rm -e DISCORD_BOT_TOKEN=... -v "$(pwd)/data:/data" discord-mcp
```

Or `docker compose up` (see `docker-compose.yml`).

## Troubleshooting

- **401**: bad/missing token. Re-copy from the Developer Portal.
- **403 / Missing Access**: bot lacks permission in that channel, or the
  Message Content intent is off (content comes back empty).
- **404**: unknown channel/guild/message id.
- **Empty message content**: enable the Message Content intent.
- **`discord-mcp` not found**: ensure Python's `Scripts` directory is on PATH,
  or use the full path to `discord-mcp.exe`.

## Security

The bot token grants full access to the bot account. Keep it in environment
variables or a gitignored `.env` only. Never commit it. Each user runs their
own instance with their own token.

## Privacy

This server stores only a small cursor file (last-read message id per channel)
in `data/cursor.json`. It does not store message content. Delete the file to
reset.

## License

MIT
