# Gmail MCP Skill for Claude Code

A Claude Code skill that sets up and operates the official Google Gmail integration via a local OAuth proxy.

## What it does

- Detects if Gmail MCP is already configured and skips setup if so
- Walks through full OAuth 2.0 setup (GCP → Desktop app → token)
- Installs a local proxy that bridges Claude Code to `gmail.googleapis.com`
- Enables reading, searching, composing, and sending emails from within Claude Code

## Install

```bash
claude plugin install github:mitsharm/claude-gmail-mcp-skill
```

Or manually copy `SKILL.md` to `~/.claude/skills/gmail-mcp/SKILL.md`.

## Quick start

Once installed, just say:
- *"Connect Gmail to Claude Code"*
- *"Check my email"*
- *"Search my inbox for unread emails"*
- *"Send an email to X"*

Claude will follow the skill to walk you through setup or read your emails directly.

## Setup overview

1. Create a **Desktop app** OAuth client in [GCP Console](https://console.cloud.google.com) → APIs & Services → Credentials
2. Enable the **Gmail API**
3. Run `python3 scripts/auth.py` — prompts for credentials via hidden input, opens browser OAuth flow
4. Add gmail to `~/.claude.json` (skill handles this automatically)
5. Restart Claude Code

## Files

| File | Purpose |
|---|---|
| `SKILL.md` | The Claude Code skill — install this |
| `scripts/auth.py` | One-time OAuth setup (run once per machine) |
| `scripts/proxy.py` | Local MCP proxy — bridges Claude to Gmail REST API |

## Security

- Credentials stored in `~/.gmail-mcp/credentials.json` (chmod 600)
- OAuth Client ID/Secret entered via `getpass` — never appears in terminal history or chat logs
- Proxy runs entirely locally — no data sent anywhere except Google's APIs
- `credentials.json` is gitignored — never committed

## Tools available

| Tool | What it does |
|---|---|
| `search_threads` | Search inbox with Gmail query syntax |
| `get_thread` | Read full email thread with decoded body |
| `create_draft` | Compose a draft email |
| `list_drafts` | List saved drafts |
| `list_labels` | List all Gmail labels |
