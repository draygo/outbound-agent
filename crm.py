#!/usr/bin/env python3
"""Tiny CRM. Commands:
  python3 crm.py log runs/<slug>/research.json runs/<slug>/email.md
  python3 crm.py list
  python3 crm.py serve        (http://localhost:8799)
Set HUBSPOT_TOKEN to also push the company and a note to HubSpot (untested against a live portal).
"""
import html, json, os, sqlite3, sys, time, urllib.parse, urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from checks import parse_email

DB = Path(os.environ.get("CRM_DB", Path(__file__).parent / "crm.db"))
STATUS = "First touch drafted"  # the agent drafts only; a human sends


def connect(path=None):
    con = sqlite3.connect(path or DB)
    con.row_factory = sqlite3.Row
    con.executescript("""
    CREATE TABLE IF NOT EXISTS accounts (
      slug TEXT PRIMARY KEY, company TEXT, domain TEXT, summary TEXT, stage TEXT,
      persona_title TEXT, persona_name TEXT, persona_source TEXT,
      status TEXT, updated TEXT);
    CREATE TABLE IF NOT EXISTS touches (
      id INTEGER PRIMARY KEY AUTOINCREMENT, slug TEXT, subject TEXT, body TEXT,
      hook_source TEXT, sources TEXT, status TEXT, created TEXT);
    """)
    return con


def _hs(method, path, body=None):
    """One HubSpot CRM v3 call. Tests replace this function."""
    req = urllib.request.Request(
        "https://api.hubapi.com" + path, method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Authorization": "Bearer " + os.environ["HUBSPOT_TOKEN"],
                 "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def push_hubspot(research, subject, body):
    found = _hs("POST", "/crm/v3/objects/companies/search", {"filterGroups": [{"filters": [
        {"propertyName": "domain", "operator": "EQ", "value": research["domain"]}]}]})
    props = {"name": research["company"], "domain": research["domain"]}
    if found.get("results"):
        cid = found["results"][0]["id"]
        _hs("PATCH", f"/crm/v3/objects/companies/{cid}", {"properties": props})
    else:
        cid = _hs("POST", "/crm/v3/objects/companies", {"properties": props})["id"]
    note = f"{STATUS} (not sent)\nSubject: {subject}\n\n{body}"
    _hs("POST", "/crm/v3/objects/notes", {
        "properties": {"hs_note_body": note, "hs_timestamp": int(time.time() * 1000)},
        "associations": [{"to": {"id": cid}, "types": [
            {"associationCategory": "HUBSPOT_DEFINED", "associationTypeId": 190}]}]})
    return cid


def log(research_path, email_path, con=None):
    research = json.loads(Path(research_path).read_text())
    subject, hook, body = parse_email(Path(email_path).read_text())
    con = con or connect()
    p = research.get("persona", {})
    now = time.strftime("%Y-%m-%d %H:%M")
    con.execute("""INSERT INTO accounts VALUES (?,?,?,?,?,?,?,?,?,?)
      ON CONFLICT(slug) DO UPDATE SET company=excluded.company, summary=excluded.summary,
      stage=excluded.stage, persona_title=excluded.persona_title,
      persona_name=excluded.persona_name, persona_source=excluded.persona_source,
      status=excluded.status, updated=excluded.updated""",
        (research["slug"], research["company"], research["domain"],
         research.get("what_they_do", ""), research.get("size_stage", ""),
         p.get("title", ""), p.get("name") or "", p.get("name_source_url") or "",
         STATUS, now))
    srcs = [f["source_url"] for f in research.get("facts", [])]
    con.execute("INSERT INTO touches (slug,subject,body,hook_source,sources,status,created) VALUES (?,?,?,?,?,?,?)",
                (research["slug"], subject, body, hook, json.dumps(srcs), STATUS, now))
    con.commit()
    if os.environ.get("HUBSPOT_TOKEN"):
        try:
            push_hubspot(research, subject, body)
        except Exception as e:  # a HubSpot problem must not lose the local log
            print("HubSpot push failed:", e, file=sys.stderr)
    return research["slug"]


def rows(con):
    return con.execute("""SELECT a.*, t.subject, t.body, t.hook_source, t.sources
      FROM accounts a LEFT JOIN touches t ON t.id = (SELECT MAX(id) FROM touches WHERE slug=a.slug)
      ORDER BY a.updated DESC""").fetchall()


def format_list(con):
    data = rows(con)
    if not data:
        return "No accounts yet."
    cols = [("Company", "company"), ("Persona", "persona_title"), ("Subject", "subject"),
            ("Status", "status"), ("Updated", "updated")]
    table = [[h for h, _ in cols]] + [[str(r[k] or "") for _, k in cols] for r in data]
    w = [max(len(row[i]) for row in table) for i in range(len(cols))]
    lines = ["  ".join(c.ljust(w[i]) for i, c in enumerate(row)).rstrip() for row in table]
    lines.insert(1, "  ".join("-" * x for x in w))
    return "\n".join(lines)


def safe_link(url, text=None):
    """Link only http(s) URLs with a host; show anything else as plain text."""
    url = url or ""
    parts = urllib.parse.urlsplit(url)
    label = html.escape(text if text is not None else url)
    if parts.scheme in ("http", "https") and parts.netloc:
        return f'<a href="{html.escape(url)}" rel="noopener noreferrer">{label}</a>'
    return label


def render_page(con):
    cards = []
    for r in rows(con):
        who = html.escape(r["persona_title"] or "")
        if r["persona_name"]:
            who = f'{html.escape(r["persona_name"])}, {who} ({safe_link(r["persona_source"], "source")})'
        links = "".join(f'<li>{safe_link(u)}</li>'
                        for u in json.loads(r["sources"] or "[]"))
        cards.append(f"""<section><h2>{html.escape(r['company'])} <small>{html.escape(r['domain'])}</small></h2>
<p><b>Status:</b> {html.escape(r['status'])} &middot; {html.escape(r['updated'])}</p>
<p>{html.escape(r['summary'] or '')}</p><p><b>Persona:</b> {who}</p>
<p><b>Subject:</b> {html.escape(r['subject'] or '')}</p>
<pre>{html.escape(r['body'] or '')}</pre><p><b>Sources</b></p><ul>{links}</ul></section>""")
    return ("<!doctype html><meta charset=utf-8><title>Outbound agent CRM</title>"
            "<style>body{font:15px/1.5 system-ui;max-width:760px;margin:2em auto;padding:0 1em}"
            "section{border:1px solid #ccc;border-radius:8px;padding:1em;margin:1em 0}"
            "pre{white-space:pre-wrap;background:#f6f6f6;padding:.8em}small{color:#666;font-weight:normal}</style>"
            "<h1>Accounts</h1>" + ("".join(cards) or "<p>No accounts yet.</p>"))


def serve(port=8799):
    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.headers.get("Host", "") not in (f"localhost:{port}", f"127.0.0.1:{port}"):
                self.send_error(403)
                return
            page = render_page(connect()).encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'")
            self.end_headers()
            self.wfile.write(page)
        def log_message(self, *a):
            pass
    print(f"http://localhost:{port}  (Ctrl-C to stop)")
    HTTPServer(("127.0.0.1", port), H).serve_forever()


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) == 3 and a[0] == "log":
        print("Logged", log(a[1], a[2]), "as:", STATUS)
    elif a == ["list"]:
        print(format_list(connect()))
    elif a == ["serve"]:
        serve()
    else:
        sys.exit(__doc__)
