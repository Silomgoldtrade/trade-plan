#!/usr/bin/env python3
"""Build the public site from the HTML files in uploads/.

Output (in _site/):
  index.html          landing page with links to the latest plan per pair
  xauusd/index.html   latest XAUUSD plan  (fixed link, auto-refreshes)
  btcusd/index.html   latest BTCUSD plan  (fixed link, auto-refreshes)
  archive/index.html  list of every plan ever uploaded
  archive/<pair>/...  every uploaded plan, as it was
  version.json        stamp per pair, polled by open pages to auto-update

Pair is detected from the file name: "xau" or "gold" -> XAUUSD, "btc" -> BTCUSD.
Newest = most recent git commit time of the file (falls back to file mtime).
Standard library only.
"""
from __future__ import annotations

import html
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
UPLOADS = ROOT / "uploads"
SITE = ROOT / "_site"
TZ = timezone(timedelta(hours=7), "ICT")  # Bangkok time

PAIRS = {
    "xauusd": {"label": "XAUUSD", "name": "Gold", "match": re.compile(r"xau|gold", re.I)},
    "btcusd": {"label": "BTCUSD", "name": "Bitcoin", "match": re.compile(r"btc|bitcoin", re.I)},
}
OTHER = "other"


def file_time(path: Path) -> int:
    """Unix time of the last commit touching the file, else its mtime."""
    try:
        out = subprocess.run(
            ["git", "log", "-1", "--format=%ct", "--", str(path)],
            cwd=ROOT, capture_output=True, text=True, check=True,
        ).stdout.strip()
        if out:
            return int(out)
    except (subprocess.CalledProcessError, FileNotFoundError, ValueError):
        pass
    return int(path.stat().st_mtime)


def pair_of(name: str) -> str:
    for key, p in PAIRS.items():
        if p["match"].search(name):
            return key
    return OTHER


def fmt(ts: int) -> str:
    return datetime.fromtimestamp(ts, TZ).strftime("%Y-%m-%d %H:%M ICT")


# --------------------------------------------------------------------------
# Injected into every published plan: view-only deterrents, no-index,
# an "updated" badge, and (on the fixed latest links) auto-refresh.
# --------------------------------------------------------------------------
HEAD_INJECT = """
<meta name="robots" content="noindex,nofollow,noarchive">
<meta http-equiv="Cache-Control" content="no-cache, no-store, must-revalidate">
<style id="tp-protect">
  html,body{-webkit-user-select:none!important;user-select:none!important;-webkit-touch-callout:none!important}
  img{-webkit-user-drag:none;pointer-events:none}
  @media print{body{display:none!important}}
  #tp-badge{position:fixed;right:10px;bottom:10px;z-index:2147483647;font:12px/1.4 system-ui,sans-serif;
    background:rgba(17,24,39,.85);color:#f9fafb;padding:4px 10px;border-radius:999px;pointer-events:none}
</style>
"""

BODY_INJECT = """
<div id="tp-badge">%(badge)s</div>
<script id="tp-script">
(function(){
  var block=function(e){e.preventDefault();return false;};
  document.addEventListener('contextmenu',block);
  document.addEventListener('dragstart',block);
  document.addEventListener('copy',block);
  document.addEventListener('keydown',function(e){
    var k=(e.key||'').toLowerCase();
    if((e.ctrlKey||e.metaKey)&&['s','p','u','c','a'].indexOf(k)>-1){block(e);}
    if(k==='f12'){block(e);}
  });
  var pair=%(pair)s, stamp=%(stamp)s, url=%(version_url)s;
  if(!pair||!url)return;
  function check(){
    fetch(url+'?t='+Date.now(),{cache:'no-store'}).then(function(r){return r.json();})
    .then(function(v){
      if(v[pair]&&v[pair].stamp&&v[pair].stamp!==stamp){
        location.replace(location.pathname+'?v='+v[pair].stamp);
      }
    }).catch(function(){});
  }
  setInterval(check,60000);
  document.addEventListener('visibilitychange',function(){if(!document.hidden)check();});
})();
</script>
"""


def protect(src: str, *, badge: str, pair: str | None, stamp: str | None,
            version_url: str | None) -> str:
    """Insert the protection/auto-update snippets into an HTML document."""
    head = HEAD_INJECT
    body = BODY_INJECT % {
        "badge": html.escape(badge),
        "pair": json.dumps(pair),
        "stamp": json.dumps(stamp),
        "version_url": json.dumps(version_url),
    }
    if re.search(r"<head[^>]*>", src, re.I):
        src = re.sub(r"(<head[^>]*>)", lambda m: m.group(1) + head, src, count=1, flags=re.I)
    else:
        src = head + src
    if re.search(r"</body\s*>", src, re.I):
        # insert before the LAST </body>
        idx = [m.start() for m in re.finditer(r"</body\s*>", src, re.I)][-1]
        src = src[:idx] + body + src[idx:]
    else:
        src = src + body
    return src


PAGE = """<!DOCTYPE html>
<html lang="en"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow">
<title>%(title)s</title>
<style>
  :root{color-scheme:light dark;--bg:#0b1220;--card:#111a2e;--fg:#e5e7eb;--mut:#94a3b8;--acc:#f5b301;--line:#1f2a44}
  *{box-sizing:border-box}
  body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif;
    -webkit-user-select:none;user-select:none}
  main{max-width:760px;margin:0 auto;padding:32px 20px 64px}
  h1{font-size:24px;margin:0 0 4px} h2{font-size:18px;margin:32px 0 12px}
  p.sub{color:var(--mut);margin:0 0 24px}
  .grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:16px}
  a.card{display:block;background:var(--card);border:1px solid var(--line);border-radius:14px;padding:20px;
    color:inherit;text-decoration:none}
  a.card:hover{border-color:var(--acc)}
  .pair{font-size:22px;font-weight:700;color:var(--acc)} .mut{color:var(--mut);font-size:14px}
  table{width:100%%;border-collapse:collapse;font-size:14px}
  td,th{padding:8px 6px;border-bottom:1px solid var(--line);text-align:left}
  th{color:var(--mut);font-weight:500} td a{color:var(--acc);text-decoration:none}
  footer{margin-top:40px;color:var(--mut);font-size:12px}
</style></head>
<body><main>%(body)s
<footer>Built %(built)s · For information only, not financial advice.</footer>
</main></body></html>
"""


def page(title: str, body: str, built: str) -> str:
    return PAGE % {"title": html.escape(title), "body": body, "built": built}


def placeholder(label: str) -> str:
    return (f"<!DOCTYPE html><html><head><meta charset='utf-8'>"
            f"<meta name='viewport' content='width=device-width,initial-scale=1'>"
            f"<title>{label} plan</title></head><body style='font-family:system-ui;padding:40px;"
            f"background:#0b1220;color:#e5e7eb'><h1>{label}</h1>"
            f"<p>No plan uploaded yet. This page updates by itself when one is.</p></body></html>")


def main() -> int:
    if SITE.exists():
        shutil.rmtree(SITE)
    SITE.mkdir()
    (SITE / ".nojekyll").write_text("")

    files = sorted(p for p in UPLOADS.rglob("*") if p.is_file() and p.suffix.lower() in (".html", ".htm"))
    plans = []
    for f in files:
        ts = file_time(f)
        plans.append({"path": f, "name": f.name, "pair": pair_of(f.name), "ts": ts})
    # newest first; tie-break on file name so the order is stable
    plans.sort(key=lambda p: (p["ts"], p["name"]), reverse=True)

    now = int(datetime.now(TZ).timestamp())
    built = fmt(now)
    version: dict[str, dict] = {"built": built}

    # ---- archive copies (no auto-refresh) ----
    for p in plans:
        dest = SITE / "archive" / p["pair"] / p["name"]
        dest.parent.mkdir(parents=True, exist_ok=True)
        src = p["path"].read_text(encoding="utf-8", errors="replace")
        dest.write_text(protect(src, badge=f"{p['name']} · {fmt(p['ts'])}",
                                pair=None, stamp=None, version_url=None), encoding="utf-8")
        p["href"] = f"archive/{p['pair']}/{quote(p['name'])}"

    # ---- fixed latest links ----
    cards = []
    for key, meta in PAIRS.items():
        latest = next((p for p in plans if p["pair"] == key), None)
        out = SITE / key / "index.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        if latest:
            stamp = f"{latest['ts']}-{latest['name']}"
            src = latest["path"].read_text(encoding="utf-8", errors="replace")
            out.write_text(protect(src, badge=f"{meta['label']} · updated {fmt(latest['ts'])}",
                                   pair=key, stamp=stamp, version_url="../version.json"),
                           encoding="utf-8")
            version[key] = {"stamp": stamp, "file": latest["name"], "updated": fmt(latest["ts"])}
            when = f"Updated {fmt(latest['ts'])}"
        else:
            stamp = "none"
            out.write_text(protect(placeholder(meta["label"]), badge=f"{meta['label']} · waiting",
                                   pair=key, stamp=stamp, version_url="../version.json"),
                           encoding="utf-8")
            version[key] = {"stamp": stamp}
            when = "No plan yet"
        cards.append(f'<a class="card" href="{key}/"><div class="pair">{meta["label"]}</div>'
                     f'<div>{meta["name"]} · latest plan</div><div class="mut">{html.escape(when)}</div></a>')

    (SITE / "version.json").write_text(json.dumps(version, indent=2), encoding="utf-8")

    # ---- landing page ----
    recent = "".join(
        f'<tr><td>{html.escape(fmt(p["ts"]))}</td><td>{PAIRS.get(p["pair"], {}).get("label", "Other")}</td>'
        f'<td><a href="{p["href"]}">{html.escape(p["name"])}</a></td></tr>'
        for p in plans[:10]
    ) or '<tr><td colspan="3" class="mut">Nothing uploaded yet.</td></tr>'
    landing = (
        '<h1>Trading Plan</h1><p class="sub">XAUUSD &amp; BTCUSD · links below always show the latest plan</p>'
        f'<div class="grid">{"".join(cards)}</div>'
        '<h2>Recent plans</h2><table><tr><th>Time</th><th>Pair</th><th>File</th></tr>'
        f'{recent}</table><p><a class="mut" href="archive/">Full archive →</a></p>'
    )
    (SITE / "index.html").write_text(page("Trading Plan", landing, built), encoding="utf-8")

    # ---- archive page ----
    rows = "".join(
        f'<tr><td>{html.escape(fmt(p["ts"]))}</td><td>{PAIRS.get(p["pair"], {}).get("label", "Other")}</td>'
        f'<td><a href="{quote(p["pair"])}/{quote(p["name"])}">{html.escape(p["name"])}</a></td></tr>'
        for p in plans
    ) or '<tr><td colspan="3" class="mut">Nothing uploaded yet.</td></tr>'
    archive = ('<h1>Archive</h1><p class="sub"><a class="mut" href="../">← Back</a></p>'
               f'<table><tr><th>Time</th><th>Pair</th><th>File</th></tr>{rows}</table>')
    (SITE / "archive" / "index.html").parent.mkdir(parents=True, exist_ok=True)
    (SITE / "archive" / "index.html").write_text(page("Archive · Trading Plan", archive, built), encoding="utf-8")

    print(f"Built {len(plans)} plan(s) into {SITE.relative_to(ROOT)}/")
    for key in PAIRS:
        print(f"  {key}: {version[key].get('file', '(none)')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
