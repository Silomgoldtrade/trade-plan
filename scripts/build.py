#!/usr/bin/env python3
"""Build the public site from the HTML files in uploads/.

Output (in _site/), and nothing else, so visitors cannot browse other plans:
  xauusd/index.html   latest XAUUSD plan  (fixed link, auto-refreshes)
  btcusd/index.html   latest BTCUSD plan  (fixed link, auto-refreshes)
  version.json        stamp per pair, polled by open pages to auto-update
There is deliberately no home page or archive: any other URL is a 404.

Pair is detected from the file name: "xau" or "gold" -> XAUUSD, "btc" -> BTCUSD.
Newest = most recent git commit time of the file (falls back to file mtime).
Standard library only.
"""
from __future__ import annotations

import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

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
<script>window.goatcounter={path:function(){return location.pathname},no_onload:/[?&]v=/.test(location.search)};</script>
<script data-goatcounter="https://silomgoldtrade.goatcounter.com/count" async src="https://gc.zgo.at/count.js"></script>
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
  document.addEventListener('click',function(e){
    var t=e.target.closest&&e.target.closest('summary,nav a,a[href]');
    if(!t||!window.goatcounter||!goatcounter.count)return;
    var d=t.closest('details'),id=t.tagName==='SUMMARY'&&d?d.id:(t.getAttribute('href')||'');
    goatcounter.count({path:'click '+location.pathname+' '+id,title:(t.textContent||'').trim().slice(0,60),event:true});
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

    # ---- fixed latest links ----
    for key, meta in PAIRS.items():
        latest = next((p for p in plans if p["pair"] == key), None)
        out = SITE / key / "index.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        if latest:
            stamp = f"{latest['ts']}-{hashlib.sha1(latest['name'].encode()).hexdigest()[:8]}"
            src = latest["path"].read_text(encoding="utf-8", errors="replace")
            out.write_text(protect(src, badge=f"{meta['label']} · updated {fmt(latest['ts'])}",
                                   pair=key, stamp=stamp, version_url="../version.json"),
                           encoding="utf-8")
            version[key] = {"stamp": stamp, "updated": fmt(latest["ts"])}
        else:
            stamp = "none"
            out.write_text(protect(placeholder(meta["label"]), badge=f"{meta['label']} · waiting",
                                   pair=key, stamp=stamp, version_url="../version.json"),
                           encoding="utf-8")
            version[key] = {"stamp": stamp}

    (SITE / "version.json").write_text(json.dumps(version, indent=2), encoding="utf-8")

    print(f"Published latest of {len(plans)} plan(s) into {SITE.relative_to(ROOT)}/")
    for key in PAIRS:
        print(f"  {key}: {version[key].get('updated', '(none)')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
