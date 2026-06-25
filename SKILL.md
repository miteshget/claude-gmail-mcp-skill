---
name: gmail-mcp
description: >
  Set up, configure, and use the Gmail MCP integration for Claude Code. Use this skill
  whenever the user wants to connect Gmail, read emails, search inbox, compose or send
  emails, list labels, or manage drafts through Claude. Also use it when the user asks
  "how do I connect Gmail?", "check my email", "read my inbox", "send an email to X",
  "set up Gmail MCP", or "why isn't Gmail working". Covers full setup from OAuth
  credentials through to live email queries.
---

# Gmail MCP Skill

This skill sets up and operates the official Google Gmail integration for Claude Code
via a local OAuth proxy to `gmail.googleapis.com`.

## Step 1 — Check if already configured

Before doing anything, check the current state:

```bash
cat ~/.claude.json | python3 -c "import json,sys; d=json.load(sys.stdin); print('gmail' in d.get('mcpServers',{}))"
cat ~/.gmail-mcp/credentials.json 2>/dev/null | python3 -c "import json,sys; d=json.load(sys.stdin); print('refresh_token' in d)" 2>/dev/null || echo "False"
```

- If both print `True` → skip to **Step 4 (Test connection)**
- If credentials missing → start at **Step 2**
- If MCP not in `.claude.json` → skip to **Step 3**

---

## Step 2 — OAuth setup (one-time)

The user needs a Google Cloud OAuth 2.0 **Desktop app** client.

### 2a. Create OAuth credentials
Direct the user to:
1. `console.cloud.google.com` → APIs & Services → Credentials
2. **+ Create Credentials** → OAuth client ID
3. Application type: **Desktop app**
4. Name: `Claude Code Gmail MCP`
5. Click **Create** → copy Client ID and Client Secret

### 2b. Enable Gmail API
- APIs & Services → Library → search `Gmail API` → Enable

### 2c. Run auth script
Create `~/.gmail-mcp/auth.py` if it doesn't exist, then run:

```bash
python3 ~/.gmail-mcp/auth.py
```

The script will:
- Prompt for Client ID and Secret via `getpass` (hidden input — safe to use)
- Open the browser for Google OAuth consent
- Save `~/.gmail-mcp/credentials.json` (chmod 600)

If `auth.py` doesn't exist, create it:

```python
#!/usr/bin/env python3
import json, getpass, webbrowser, urllib.request, urllib.parse
from http.server import HTTPServer, BaseHTTPRequestHandler
from pathlib import Path

CREDS_FILE   = Path.home() / ".gmail-mcp" / "credentials.json"
REDIRECT_URI = "http://localhost:9876"
SCOPES = "https://www.googleapis.com/auth/gmail.readonly https://www.googleapis.com/auth/gmail.compose https://www.googleapis.com/auth/gmail.send https://www.googleapis.com/auth/gmail.modify"

print("=== Gmail MCP — One-time OAuth Setup ===\n")
CLIENT_ID     = getpass.getpass("Paste your Client ID:     ")
CLIENT_SECRET = getpass.getpass("Paste your Client Secret: ")

auth_code = None

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        global auth_code
        from urllib.parse import urlparse, parse_qs
        auth_code = parse_qs(urlparse(self.path).query).get("code", [None])[0]
        self.send_response(200); self.send_header("Content-Type","text/html"); self.end_headers()
        self.wfile.write(b"<h2 style='font-family:sans-serif;color:#06c'>Gmail Authorized. Close this tab.</h2>")
    def log_message(self, *a): pass

url = (f"https://accounts.google.com/o/oauth2/v2/auth?client_id={urllib.parse.quote(CLIENT_ID)}"
       f"&redirect_uri={urllib.parse.quote(REDIRECT_URI)}&response_type=code"
       f"&scope={urllib.parse.quote(SCOPES)}&access_type=offline&prompt=consent")
print("\nOpening browser..."); webbrowser.open(url)
HTTPServer(("localhost", 9876), Handler).handle_request()

data = urllib.parse.urlencode({"code": auth_code,"client_id": CLIENT_ID,"client_secret": CLIENT_SECRET,
    "redirect_uri": REDIRECT_URI,"grant_type": "authorization_code"}).encode()
tokens = json.loads(urllib.request.urlopen(urllib.request.Request(
    "https://oauth2.googleapis.com/token", data=data,
    headers={"Content-Type":"application/x-www-form-urlencoded"})).read())

CREDS_FILE.parent.mkdir(exist_ok=True)
CREDS_FILE.write_text(json.dumps({"client_id":CLIENT_ID,"client_secret":CLIENT_SECRET,
    "refresh_token":tokens["refresh_token"]}, indent=2))
CREDS_FILE.chmod(0o600)
print(f"\n✔ Credentials saved to {CREDS_FILE}")
```

---

## Step 3 — Install the proxy and configure MCP

### 3a. Create the proxy script

Save to `~/.gmail-mcp/proxy.py`. This script:
- Reads `~/.gmail-mcp/credentials.json`
- Auto-refreshes the OAuth access token at each session start
- Bridges Claude Code's stdio MCP protocol to the Gmail REST API
- Implements 5 tools: `search_threads`, `get_thread`, `list_drafts`, `list_labels`, `create_draft`

The proxy uses `gmail.googleapis.com/gmail/v1/users/me` (standard Gmail API — no special MCP API needed).

Key tools implemented:
- **search_threads(query, maxResults)** — search inbox with Gmail query syntax
- **get_thread(threadId)** — read full thread with decoded body
- **create_draft(to, subject, body)** — compose a draft
- **list_drafts(maxResults)** — list saved drafts
- **list_labels()** — list all Gmail labels

### 3b. Add to `~/.claude.json`

```python
import json
from pathlib import Path
f = Path.home() / ".claude.json"
d = json.loads(f.read_text())
d.setdefault("mcpServers", {})["gmail"] = {
    "type": "stdio",
    "command": "python3",
    "args": [str(Path.home() / ".gmail-mcp" / "proxy.py")]
}
f.write_text(json.dumps(d, indent=2))
```

**Restart Claude Code** for the MCP to load.

---

## Step 4 — Test connection

```bash
claude mcp list 2>&1 | grep gmail
```

Expected: `gmail: python3 /Users/<you>/.gmail-mcp/proxy.py - ✔ Connected`

If `✘ Failed` — run the proxy directly to see the error:
```bash
echo '{"jsonrpc":"2.0","method":"initialize","params":{"protocolVersion":"2024-11-05","capabilities":{},"clientInfo":{"name":"t","version":"1"}},"id":1}' | python3 ~/.gmail-mcp/proxy.py 2>&1 | head -5
```

---

## Step 5 — Using Gmail

Once connected, use MCP tools directly:

| What you want | Tool to call |
|---|---|
| Search inbox | `mcp__gmail__search_threads(query="is:unread", pageSize=10)` |
| Read a thread | `mcp__gmail__get_thread(threadId="...")` |
| Today's emails | `mcp__gmail__search_threads(query="newer_than:1d")` |
| Draft an email | `mcp__gmail__create_draft(to=["x@y.com"], subject="...", body="...")` |
| List labels | `mcp__gmail__list_labels()` |

**Sending emails** — the proxy supports drafts but not direct send. To send:

```python
import json, urllib.request, urllib.parse, base64, email.mime.text
from pathlib import Path

creds = json.loads((Path.home()/".gmail-mcp/credentials.json").read_text())
data = urllib.parse.urlencode({"client_id":creds["client_id"],"client_secret":creds["client_secret"],
    "refresh_token":creds["refresh_token"],"grant_type":"refresh_token"}).encode()
token = json.loads(urllib.request.urlopen(urllib.request.Request(
    "https://oauth2.googleapis.com/token",data=data,
    headers={"Content-Type":"application/x-www-form-urlencoded"})).read())["access_token"]

msg = email.mime.text.MIMEText(BODY)
msg["To"] = TO_EMAIL; msg["Subject"] = SUBJECT
raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
urllib.request.urlopen(urllib.request.Request(
    "https://gmail.googleapis.com/gmail/v1/users/me/messages/send",
    data=json.dumps({"raw":raw}).encode(),
    headers={"Authorization":f"Bearer {token}","Content-Type":"application/json"}))
```

---

## Troubleshooting

| Error | Fix |
|---|---|
| `credentials.json not found` | Run `python3 ~/.gmail-mcp/auth.py` |
| `invalid_grant` | Refresh token expired — re-run auth.py |
| `403 gmailmcp.googleapis.com disabled` | Use standard `gmail.googleapis.com` (already handled by proxy) |
| `Missing permission serviceusage.services.enable` | Org-managed project — use standard Gmail API (proxy already handles this) |
| `✘ Failed to connect` | Check proxy: `python3 ~/.gmail-mcp/proxy.py` in terminal |
| Tool permission prompts in Claude Code | Click **Allow always** — one-time action |

## Notes

- Credentials are stored in `~/.gmail-mcp/credentials.json` (chmod 600) — never commit to git
- Access tokens auto-refresh every session via the stored refresh token
- The proxy runs locally — no data leaves your machine except to Google's APIs
- Token rotated? Re-run `auth.py` — it saves a new refresh token
