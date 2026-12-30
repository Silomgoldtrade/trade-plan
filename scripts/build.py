#!/usr/bin/env python3
"""Build the public site from the HTML files in uploads/.

Output (in _site/), and nothing else, so visitors cannot browse other plans:
  xauusd/index.html   latest XAUUSD plan  (fixed link, auto-refreshes)
  btcusd/index.html   latest BTCUSD plan  (fixed link, auto-refreshes)
  privacy/index.html  privacy policy of the Facebook app (from static/)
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
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
UPLOADS = ROOT / "uploads"
STATIC = ROOT / "static"     # copied as is, e.g. static/privacy/ -> /privacy/
BANNERS = ROOT / "banners"   # affiliate banner images; one is picked at random per page view
AFF = "https://one.toexness.com/a/phlc3bp6"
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
  #tp-sup{position:fixed;left:12px;bottom:44px;z-index:2147483646;max-width:min(340px,calc(100vw - 24px));
    font:14px/1.45 system-ui,sans-serif;background:rgba(17,24,39,.94);color:#f9fafb;border:1px solid rgba(245,179,1,.5);
    border-radius:14px;padding:12px 36px 12px 14px;box-shadow:0 6px 24px rgba(0,0,0,.35);opacity:0;transform:translateY(12px);
    transition:opacity .4s,transform .4s;pointer-events:none}
  #tp-sup.on{opacity:1;transform:none;pointer-events:auto}
  #tp-sup a.go{display:inline-block;margin-top:8px;background:#f5b301;color:#111;font-weight:700;text-decoration:none;
    padding:8px 14px;border-radius:10px;min-height:40px}
  #tp-sup small{display:block;margin-top:6px;color:#94a3b8;font-size:11px}
  #tp-sup button{position:absolute;top:4px;right:4px;width:32px;height:32px;border:0;background:none;color:#94a3b8;font-size:18px;cursor:pointer}
  @media (prefers-reduced-motion:reduce){#tp-sup{transition:none}}
  .tp-ad{max-width:728px;margin:12px auto;padding:0 12px;text-align:center}
  .tp-ad a{display:block;border-radius:10px;overflow:hidden;line-height:0}
  .tp-ad img{width:100%;height:auto;display:block}
  .tp-msg{margin:0 0 8px;font:14px/1.5 system-ui,sans-serif;color:#94a3b8;text-align:center}
  .tp-ad small{display:block;margin-top:3px;font:11px/1.4 system-ui,sans-serif;color:#94a3b8;text-align:right}
</style>
"""

BODY_INJECT = """
<div id="tp-badge">%(badge)s</div>
<aside id="tp-sup" role="complementary" aria-label="สนับสนุนผู้จัดทำ" hidden>
  <button type="button" aria-label="ปิด">×</button>
  🙏 ถ้าแผนนี้มีประโยชน์ สนับสนุนผู้จัดทำได้ด้วยการเปิดบัญชี Exness ผ่านลิงก์นี้<br>
  <a class="go" href="https://one.toexness.com/a/phlc3bp6" target="_blank" rel="sponsored noopener">เปิดบัญชี Exness</a>
  <small>ลิงก์พันธมิตร (Affiliate) · การเทรดมีความเสี่ยงสูง</small>
</aside>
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
  (function(){
    var b=document.getElementById('tp-sup');if(!b||%(banners)s.length)return;
    var K='tp-sup-off',ls;try{ls=window.localStorage;}catch(e){}
    try{if(ls&&+ls.getItem(K)>Date.now())return;}catch(e){}
    b.hidden=false;var shown=false;
    function show(){if(shown)return;shown=true;b.classList.add('on');}
    setTimeout(show,45000);
    window.addEventListener('scroll',function(){
      var h=document.documentElement;if((h.scrollTop+innerHeight)/h.scrollHeight>0.6)show();
    },{passive:true});
    b.querySelector('button').addEventListener('click',function(){
      b.classList.remove('on');try{ls&&ls.setItem(K,String(Date.now()+7*864e5));}catch(e){}
    });
    b.querySelector('a.go').addEventListener('click',function(){
      try{ls&&ls.setItem(K,String(Date.now()+30*864e5));}catch(e){}
      if(window.goatcounter&&goatcounter.count)goatcounter.count({path:'click exness',title:'Exness affiliate',event:true});
    });
  })();
  (function(){
    var L=%(banners)s,base=%(bbase)s;if(!L.length)return;
    var i=Math.floor(Math.random()*L.length),j=L.length>1?(i+1+Math.floor(Math.random()*(L.length-1)))%%L.length:i;
    function slot(n,lazy){
      var d=document.createElement('div');d.className='tp-ad';
      var a=document.createElement('a');a.href=%(aff)s;a.target='_blank';a.rel='sponsored noopener';
      var im=document.createElement('img');im.src=base+L[n];im.alt='Exness';if(lazy)im.loading='lazy';
      var s=document.createElement('small');s.textContent='โฆษณา · ลิงก์พันธมิตร Exness';
      a.appendChild(im);d.appendChild(a);d.appendChild(s);return d;
    }
    document.body.insertBefore(slot(i,false),document.body.firstChild);
    var bt=document.getElementById('tp-badge'),bot=slot(j,true),m=document.createElement('p');
    m.className='tp-msg';m.textContent='🙏 ถ้าแผนนี้มีประโยชน์ สนับสนุนผู้จัดทำได้ด้วยการเปิดบัญชี Exness ผ่านแบนเนอร์นี้';
    bot.insertBefore(m,bot.firstChild);bot.style.marginBottom='56px';document.body.insertBefore(bot,bt);
  })();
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
            version_url: str | None, banners: list[str] | None = None, bbase: str = "../banners/") -> str:
    """Insert the protection/auto-update snippets into an HTML document."""
    head = HEAD_INJECT
    body = BODY_INJECT % {
        "badge": html.escape(badge),
        "pair": json.dumps(pair),
        "stamp": json.dumps(stamp),
        "version_url": json.dumps(version_url),
        "banners": json.dumps(banners or []),
        "bbase": json.dumps(bbase),
        "aff": json.dumps(AFF),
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
    if STATIC.is_dir():
        shutil.copytree(STATIC, SITE)
    SITE.mkdir(exist_ok=True)
    (SITE / ".nojekyll").write_text("")
    ads = []
    if BANNERS.is_dir():
        (SITE / "banners").mkdir()
        for b in sorted(BANNERS.iterdir()):
            if b.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".gif"):
                shutil.copy2(b, SITE / "banners" / b.name)
                ads.append(quote(b.name))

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
                                   pair=key, stamp=stamp, version_url="../version.json", banners=ads),
                           encoding="utf-8")
            version[key] = {"stamp": stamp, "updated": fmt(latest["ts"])}
        else:
            stamp = "none"
            out.write_text(protect(placeholder(meta["label"]), badge=f"{meta['label']} · waiting",
                                   pair=key, stamp=stamp, version_url="../version.json", banners=ads),
                           encoding="utf-8")
            version[key] = {"stamp": stamp}

    (SITE / "version.json").write_text(json.dumps(version, indent=2), encoding="utf-8")

    print(f"Published latest of {len(plans)} plan(s) into {SITE.relative_to(ROOT)}/")
    for key in PAIRS:
        print(f"  {key}: {version[key].get('updated', '(none)')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
