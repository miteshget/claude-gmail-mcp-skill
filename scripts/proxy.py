#!/usr/bin/env python3
"""
Gmail MCP proxy — uses the standard Gmail REST API (gmail.googleapis.com)
which is already enabled. Implements MCP tools: search_threads, get_thread,
create_draft, list_labels, list_drafts.
"""

import json, sys, urllib.request, urllib.parse
from pathlib import Path

CREDS_FILE = Path.home() / ".gmail-mcp" / "credentials.json"
BASE       = "https://gmail.googleapis.com/gmail/v1/users/me"

TOOLS = [
    {"name": "search_threads",  "description": "Search Gmail threads.", "inputSchema": {"type":"object","properties":{"query":{"type":"string"},"maxResults":{"type":"integer","default":10}},"required":["query"]}},
    {"name": "get_thread",      "description": "Get a specific thread by ID.", "inputSchema": {"type":"object","properties":{"threadId":{"type":"string","description":"Thread ID"}},"required":["threadId"]}},
    {"name": "list_drafts",     "description": "List draft emails.", "inputSchema": {"type":"object","properties":{"maxResults":{"type":"integer","default":10}}}},
    {"name": "list_labels",     "description": "List all Gmail labels.", "inputSchema": {"type":"object","properties":{}}},
    {"name": "create_draft",    "description": "Create a draft email.", "inputSchema": {"type":"object","properties":{"to":{"type":"array","items":{"type":"string"}},"subject":{"type":"string"},"body":{"type":"string"}},"required":["to","subject","body"]}},
]


def get_access_token(creds):
    data = urllib.parse.urlencode({
        "client_id":     creds["client_id"],
        "client_secret": creds["client_secret"],
        "refresh_token": creds["refresh_token"],
        "grant_type":    "refresh_token",
    }).encode()
    req = urllib.request.Request(
        "https://oauth2.googleapis.com/token", data=data,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    resp = json.loads(urllib.request.urlopen(req).read())
    if "access_token" not in resp:
        sys.stderr.write(f"Token error: {resp}\n"); sys.exit(1)
    return resp["access_token"]


def api_get(token, path, params=None):
    url = f"{BASE}/{path}"
    if params:
        url += "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
    with urllib.request.urlopen(req) as r:
        return json.loads(r.read())


def api_post(token, path, body):
    data = json.dumps(body).encode()
    req = urllib.request.Request(
        f"{BASE}/{path}", data=data,
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req) as r:
        return json.loads(r.read())


def fmt_thread(t, token, full=False):
    tid = t.get("id", "")
    if full:
        data = api_get(token, f"threads/{tid}", {"format": "metadata", "metadataHeaders": ["Subject","From","To","Date"]})
        msgs = data.get("messages", [])
        headers = {h["name"]: h["value"] for m in msgs for h in m.get("payload",{}).get("headers",[])}
        snippet = msgs[-1].get("snippet","") if msgs else ""
        return f"Thread: {tid}\nSubject: {headers.get('Subject','(no subject)')}\nFrom: {headers.get('From','')}\nDate: {headers.get('Date','')}\nSnippet: {snippet}\n"
    return f"Thread ID: {tid} | Snippet: {t.get('snippet','')[:100]}"


def call_tool(token, name, args):
    try:
        if name == "search_threads":
            r = api_get(token, "threads", {"q": args.get("query",""), "maxResults": args.get("maxResults", 10)})
            threads = r.get("threads", [])
            if not threads:
                return "No threads found."
            lines = [f"Found {r.get('resultSizeEstimate', len(threads))} threads:\n"]
            for t in threads:
                lines.append(fmt_thread(t, token, full=True))
            return "\n".join(lines)

        elif name == "get_thread":
            tid = args["threadId"]
            data = api_get(token, f"threads/{tid}", {"format": "full"})
            msgs = data.get("messages", [])
            out = []
            for m in msgs:
                hdrs = {h["name"]: h["value"] for h in m.get("payload",{}).get("headers",[])}
                body = ""
                parts = m.get("payload",{}).get("parts",[])
                if parts:
                    for p in parts:
                        if p.get("mimeType") == "text/plain":
                            import base64
                            body = base64.urlsafe_b64decode(p["body"].get("data","")).decode(errors="replace")[:1000]
                            break
                else:
                    import base64
                    raw = m.get("payload",{}).get("body",{}).get("data","")
                    if raw:
                        body = base64.urlsafe_b64decode(raw).decode(errors="replace")[:1000]
                out.append(f"From: {hdrs.get('From','')}\nDate: {hdrs.get('Date','')}\nSubject: {hdrs.get('Subject','')}\n\n{body}\n{'─'*50}")
            return "\n".join(out)

        elif name == "list_drafts":
            r = api_get(token, "drafts", {"maxResults": args.get("maxResults", 10)})
            drafts = r.get("drafts", [])
            if not drafts:
                return "No drafts found."
            return f"Found {len(drafts)} draft(s):\n" + "\n".join(f"  Draft ID: {d['id']}" for d in drafts)

        elif name == "list_labels":
            r = api_get(token, "labels")
            labels = r.get("labels", [])
            return "Labels:\n" + "\n".join(f"  [{l['type']}] {l['name']}" for l in labels)

        elif name == "create_draft":
            import base64, email.mime.text
            msg = email.mime.text.MIMEText(args["body"])
            msg["To"]      = ", ".join(args["to"])
            msg["Subject"] = args["subject"]
            raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
            r = api_post(token, "drafts", {"message": {"raw": raw}})
            return f"Draft created: {r.get('id')}"

        else:
            return f"Unknown tool: {name}"
    except Exception as e:
        return f"Error: {e}"


def main():
    if not CREDS_FILE.exists():
        sys.stderr.write("Run auth first → python3 ~/.gmail-mcp/auth.py\n"); sys.exit(1)

    creds = json.loads(CREDS_FILE.read_text())
    token = get_access_token(creds)
    sys.stderr.write("Gmail MCP: connected\n")

    for line in sys.stdin:
        line = line.strip()
        if not line: continue
        try:
            msg = json.loads(line)
        except: continue

        method = msg.get("method", "")
        mid    = msg.get("id")

        if method == "initialize":
            resp = {"jsonrpc":"2.0","id":mid,"result":{"protocolVersion":"2024-11-05","capabilities":{"tools":{"listChanged":False}},"serverInfo":{"name":"gmail-proxy","version":"1.0"}}}
        elif method == "notifications/initialized":
            continue
        elif method == "tools/list":
            resp = {"jsonrpc":"2.0","id":mid,"result":{"tools": TOOLS}}
        elif method == "tools/call":
            params = msg.get("params", {})
            result = call_tool(token, params.get("name",""), params.get("arguments",{}))
            resp = {"jsonrpc":"2.0","id":mid,"result":{"content":[{"type":"text","text":result}]}}
        else:
            if mid is None: continue
            resp = {"jsonrpc":"2.0","id":mid,"error":{"code":-32601,"message":f"Method not found: {method}"}}

        sys.stdout.write(json.dumps(resp) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
