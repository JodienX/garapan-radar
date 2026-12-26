#!/usr/bin/env python3
"""Garapan Radar Agent - a personal agent running on a Fly.io Sprite.

It scores crypto / testnet / bounty opportunities for a phone-only,
zero-capital operator: verdict GARAP (do it), PANTAU (watch) or LEWATI
(skip), with reasons, deadline pressure and a persistent decision memory.

Sprites connector: GitHub. When the GitHub connector is granted to this
Sprite, the agent discovers it through the connector gateway metadata
file written by sprite-env (connectors.json next to this file, refreshed
by deploy) and uses the gateway_base_url to search GitHub for the
project behind an opportunity (repo activity, stars, last push) as a
legitimacy signal. The credential never reaches this Sprite. Without
the connector the agent still scores from the submitted facts and says
so honestly in the UI.
"""
import json, os, re, urllib.request, urllib.parse
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BASE = os.path.dirname(os.path.abspath(__file__))
MEMORY = os.path.join(BASE, "memory.json")
CONNECTORS = os.path.join(BASE, "connectors.json")
PORT = int(os.environ.get("PORT", "8080"))

def load(path, default):
    try:
        with open(path) as f: return json.load(f)
    except Exception:
        return default

def save(path, data):
    with open(path, "w") as f: json.dump(data, f, indent=2)

def github_connector():
    """Return (gateway_base_url, status_text) for the GitHub connector."""
    data = load(CONNECTORS, {})
    for c in data.get("connections", []):
        if c.get("provider") == "github":
            return c.get("gateway_base_url"), "connected"
    return None, "not connected yet (setup by owner required)"

def github_signal(name):
    """Use the Sprites GitHub connector gateway to check project activity."""
    base, status = github_connector()
    if not base:
        return {"connector": "github", "status": status, "signal": None}
    q = urllib.parse.quote(name)
    url = base.rstrip("/") + f"/search/repositories?q={q}&sort=updated&per_page=1"
    try:
        req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json",
                                                    "User-Agent": "garapan-radar-agent"})
        with urllib.request.urlopen(req, timeout=10) as r:
            items = json.load(r).get("items", [])
        if not items:
            return {"connector": "github", "status": "connected", "signal": "no repo found"}
        repo = items[0]
        return {"connector": "github", "status": "connected",
                "signal": {"repo": repo["full_name"], "stars": repo["stargazers_count"],
                           "pushed_at": repo["pushed_at"], "url": repo["html_url"]}}
    except Exception as e:
        return {"connector": "github", "status": f"gateway error: {e}", "signal": None}

def score(opp):
    """Score 0-100 for a phone-only, zero-capital operator."""
    s, reasons = 50, []
    cost = float(opp.get("cost_usd") or 0)
    if cost == 0: s += 20; reasons.append("zero capital")
    elif cost <= 5: s += 5; reasons.append(f"small cost ${cost:g}")
    else: s -= 25; reasons.append(f"needs ${cost:g} capital")
    if opp.get("phone_ok"): s += 15; reasons.append("doable from a phone")
    else: s -= 20; reasons.append("needs a desktop")
    if opp.get("kyc"): s -= 10; reasons.append("KYC required")
    if opp.get("official"): s += 10; reasons.append("official source")
    else: s -= 15; reasons.append("no official source, scam risk")
    dl = opp.get("deadline")
    if dl:
        try:
            days = (datetime.fromisoformat(dl.replace("Z", "+00:00")) - datetime.now(timezone.utc)).days
            if days < 0: s -= 40; reasons.append("deadline already passed")
            elif days <= 2: s -= 5; reasons.append(f"only {days} day(s) left")
            else: reasons.append(f"{days} days left")
        except Exception:
            pass
    gh = github_signal(opp.get("name", ""))
    sig = gh.get("signal")
    if isinstance(sig, dict):
        if sig["stars"] >= 100: s += 5; reasons.append(f"GitHub {sig['repo']} {sig['stars']} stars")
        else: reasons.append(f"GitHub {sig['repo']} {sig['stars']} stars, small")
    s = max(0, min(100, s))
    verdict = "GARAP" if s >= 70 else ("PANTAU" if s >= 45 else "LEWATI")
    return {"score": s, "verdict": verdict, "reasons": reasons, "github": gh}

PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Garapan Radar Agent</title>
<style>body{font-family:system-ui;background:#0b1020;color:#e8ecf8;margin:0;padding:24px;max-width:760px;margin:auto}
h1{font-size:28px} .card{background:#151b33;border-radius:14px;padding:18px;margin:14px 0}
label{display:block;margin:10px 0 4px;font-size:14px;color:#aab4d4}
input,select{width:100%;padding:10px;border-radius:8px;border:1px solid #2a3357;background:#0b1020;color:#fff;box-sizing:border-box}
button{background:#f59e0b;border:0;padding:12px 20px;border-radius:10px;font-weight:700;cursor:pointer;margin-top:14px}
.verdict{font-size:22px;font-weight:800}.GARAP{color:#34d399}.PANTAU{color:#fbbf24}.LEWATI{color:#f87171}
small{color:#8b96bd} li{margin:4px 0}</style></head><body>
<h1>🛰️ Garapan Radar Agent</h1>
<p>A personal agent on a <b>Fly.io Sprite</b> that triages crypto, testnet and bounty
opportunities for a phone-only, zero-capital operator: <b>GARAP</b> (do it),
<b>PANTAU</b> (watch) or <b>LEWATI</b> (skip), with reasons and a decision memory.
Project legitimacy is checked through the <b>Sprites GitHub connector</b> when connected.</p>
<p><small>GitHub connector: __CONNECTOR_STATUS__</small></p>
<div class="card"><form method="post" action="/evaluate">
<label>Opportunity name</label><input name="name" required placeholder="e.g. Example Testnet Quest">
<label>Cost to join (USD)</label><input name="cost_usd" type="number" step="0.01" value="0">
<label>Deadline (ISO, optional)</label><input name="deadline" placeholder="2027-01-02T14:59:00+07:00">
<label><input type="checkbox" name="phone_ok" checked style="width:auto"> Doable from a phone</label>
<label><input type="checkbox" name="official" checked style="width:auto"> Official source verified</label>
<label><input type="checkbox" name="kyc" style="width:auto"> KYC required</label>
<button>Evaluate</button></form></div>
__RESULT__
<div class="card"><h3>Decision memory</h3><ul>__MEMORY__</ul></div>
<p><small>Built for Fly.io Hack-mas. No wallet, no secrets, no personal data.</small></p>
</body></html>"""

class Handler(BaseHTTPRequestHandler):
    def render(self, result_html=""):
        _, status = github_connector()
        mem = load(MEMORY, [])
        items = "".join(f"<li><b class='{m['verdict']}'>{m['verdict']}</b> {m['name']} "
                        f"({m['score']}/100) <small>{m['at']}</small></li>" for m in reversed(mem[-10:])) or "<li>No decisions yet.</li>"
        html = PAGE.replace("__CONNECTOR_STATUS__", status).replace("__RESULT__", result_html).replace("__MEMORY__", items)
        body = html.encode()
        self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)

    def do_GET(self):
        if self.path == "/health":
            body = json.dumps({"ok": True, "agent": "garapan-radar",
                               "github_connector": github_connector()[1]}).encode()
            self.send_response(200); self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
        else:
            self.render()

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        form = urllib.parse.parse_qs(self.rfile.read(length).decode())
        get = lambda k: form.get(k, [""])[0]
        opp = {"name": get("name")[:120], "cost_usd": get("cost_usd") or 0,
               "deadline": get("deadline"), "phone_ok": "phone_ok" in form,
               "official": "official" in form, "kyc": "kyc" in form}
        r = score(opp)
        mem = load(MEMORY, [])
        mem.append({"name": opp["name"], "score": r["score"], "verdict": r["verdict"],
                    "at": datetime.now(timezone.utc).isoformat(timespec="seconds")})
        save(MEMORY, mem[-200:])
        gh = r["github"]
        gh_html = f"<p><small>GitHub connector: {gh['status']}"
        if isinstance(gh.get("signal"), dict):
            s = gh["signal"]; gh_html += f" · {s['repo']} · {s['stars']} stars · last push {s['pushed_at']}"
        gh_html += "</small></p>"
        result = (f"<div class='card'><div class='verdict {r['verdict']}'>{r['verdict']} · {r['score']}/100</div>"
                  f"<p>{opp['name']}</p><ul>" + "".join(f"<li>{x}</li>" for x in r["reasons"]) + "</ul>" + gh_html + "</div>")
        self.render(result)

    def log_message(self, *a): pass

if __name__ == "__main__":
    print(f"garapan-radar listening on {PORT}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
