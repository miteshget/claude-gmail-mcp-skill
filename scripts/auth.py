#!/usr/bin/env python3
"""
One-time Gmail OAuth setup.
Run: python3 ~/.gmail-mcp/auth.py
Prompts for Client ID + Secret, opens browser, saves refresh token.
"""

import json, getpass, webbrowser, urllib.request, urllib.parse
from http.server import HTTPServer, BaseHTTPRequestHandler
from pathlib import Path

CREDS_FILE   = Path.home() / ".gmail-mcp" / "credentials.json"
REDIRECT_URI = "http://localhost:9876"
SCOPES       = " ".join([
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.compose",
    "https://www.googleapis.com/auth/gmail.send",
    "https://www.googleapis.com/auth/gmail.modify",
    "https://www.googleapis.com/auth/gmail.labels",
])

print("=== Gmail MCP — One-time OAuth Setup ===\n")
CLIENT_ID     = getpass.getpass("Paste your Client ID:     ")
CLIENT_SECRET = getpass.getpass("Paste your Client Secret: ")

auth_code = None

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        global auth_code
        from urllib.parse import urlparse, parse_qs
        auth_code = parse_qs(urlparse(self.path).query).get("code", [None])[0]
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        self.wfile.write(b"""
        <html><body style="font-family:sans-serif;text-align:center;padding:60px;background:#1b1d21;color:#e0e0e0">
        <h2 style="color:#06c">&#10003; Gmail Authorized</h2>
        <p>You can close this tab and return to the terminal.</p>
        </body></html>""")
    def log_message(self, *a): pass

auth_url = (
    "https://accounts.google.com/o/oauth2/v2/auth"
    f"?client_id={urllib.parse.quote(CLIENT_ID)}"
    f"&redirect_uri={urllib.parse.quote(REDIRECT_URI)}"
    f"&response_type=code"
    f"&scope={urllib.parse.quote(SCOPES)}"
    f"&access_type=offline"
    f"&prompt=consent"
)

print("\nOpening browser for authorization...")
webbrowser.open(auth_url)
print("Waiting for callback on http://localhost:9876 ...")

HTTPServer(("localhost", 9876), Handler).handle_request()

if not auth_code:
    print("ERROR: No authorization code received.")
    exit(1)

print("Exchanging code for tokens...")
data = urllib.parse.urlencode({
    "code":          auth_code,
    "client_id":     CLIENT_ID,
    "client_secret": CLIENT_SECRET,
    "redirect_uri":  REDIRECT_URI,
    "grant_type":    "authorization_code",
}).encode()

req = urllib.request.Request(
    "https://oauth2.googleapis.com/token",
    data=data,
    headers={"Content-Type": "application/x-www-form-urlencoded"},
)
tokens = json.loads(urllib.request.urlopen(req).read())

if "refresh_token" not in tokens:
    print("ERROR: No refresh token received. Try revoking access at myaccount.google.com/permissions and re-running.")
    exit(1)

creds = {
    "client_id":     CLIENT_ID,
    "client_secret": CLIENT_SECRET,
    "refresh_token": tokens["refresh_token"],
}
CREDS_FILE.write_text(json.dumps(creds, indent=2))
CREDS_FILE.chmod(0o600)

print(f"\n✔ Credentials saved to {CREDS_FILE}")
print("✔ Gmail MCP is ready. Restart Claude Code to activate.\n")
