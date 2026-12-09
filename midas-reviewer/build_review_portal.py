"""Build the reviewer overview from an explicit version-pinned public manifest."""
import html
import json
from pathlib import Path
from urllib.parse import urlparse
ROOT=Path(__file__).resolve().parent

def esc(x):
    return html.escape(str(x),quote=True)

def link(url,label,cls=""):
    p=urlparse(url)
    if p.scheme!="https" or p.hostname not in ("github.com","michelerizzato81.github.io","x.com"):
        raise ValueError("Unexpected public review link")
    return f'<a href="{esc(url)}"'+(f' class="{cls}"' if cls else "")+f'>{esc(label)}</a>'

def render():
    m=json.loads((ROOT/"reviewer-manifest.json").read_text())
    assert m["schema"]=="midas.reviewer.navigation.v1"
    projects=m["projects"]
    assert [p["id"] for p in projects]==["observatory","treasury","receipt","range","pocket"]
    nav="".join(f'<a href="#{esc(p["id"])}">{esc(p["name"])}</a>' for p in projects)
    cards=[]
    for p in projects:
        source="https://github.com/michelerizzato81/"+p["repo"]
        report=source+"/blob/"+p["commit"]+"/"+p["report"]
        extras=" · ".join(link(u,t) for t,u in p["extras"])
        evidence=" · ".join([link(source+"/tree/"+p["commit"],"Pinned review source"),link(report,"Reproducible report"),link(p["recorded_url"],"Recorded earlier test")])
        cards.append(f"""
<section class="project" id="{esc(p["id"])}" aria-labelledby="{esc(p["id"])}-title">
  <div class="project-head"><p class="track">{esc(p["track"])}</p><h2 id="{esc(p["id"])}-title">{esc(p["name"])}</h2><p class="pitch">{esc(p["pitch"])}</p><p class="mode">{esc(p["mode"])}</p></div>
  <div class="actions">{link(p["demo"],p["demo_label"],"primary")} {link(p["video"],"Video · "+str(p["video_seconds"])+" s","video")}</div>
  <div class="task"><h3>Try this</h3><p>{esc(p["task"])}</p><h3>What to look for</h3><p>{esc(p["expected"])}</p></div>
  <p class="related">{extras}</p>
  <details><summary>Evidence, reproducibility &amp; limits</summary>
   <div class="detail-body"><p><strong>{esc(p["tests"])}</strong>. {esc(p["recorded"])}</p><p class="related">{evidence}</p><p class="scope">{esc(p["limit"])}</p><p><a href="evidence-20261209.html#archive-{esc(p["id"])}">All historical evidence and supplemental reports</a></p></div>
  </details>
</section>""")
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; connect-src 'none'; base-uri 'none'; form-action 'none'; object-src 'none'"><meta name="description" content="Five independent MIDAS Long Tail Hackathon entries with concise reviewer tasks, pinned source and separate recorded evidence."><title>MIDAS | Start your review</title>
<style>
*{{box-sizing:border-box}}html{{scroll-padding-top:18px}}body{{margin:0;background:#f4f7fa;color:#192b3e;font:16px/1.55 system-ui,-apple-system,sans-serif;overflow-wrap:anywhere}}main{{max-width:1120px;padding:32px 22px 48px;margin:auto}}h1{{font-size:clamp(2rem,5vw,3rem);line-height:1.13;letter-spacing:-.03em;margin:8px 0 12px}}h2{{font-size:1.35rem;line-height:1.2;margin:5px 0 10px}}h3{{font-size:.84rem;margin:10px 0 3px;color:#3c566d}}p{{margin:7px 0}}a{{color:#24558b;text-underline-offset:2px}}a:focus-visible,summary:focus-visible{{outline:3px solid #2e69a9;outline-offset:4px}}.eyebrow,.track{{font-size:.76rem;letter-spacing:.1em;text-transform:uppercase;font-weight:700;color:#486279}}header{{padding-bottom:18px;border-bottom:1px solid #cbd6e2}}.intro{{max-width:760px;font-size:1.05rem}}.scope-note{{font-size:.87rem;color:#425b72;margin-top:12px;max-width:930px}}.nav{{display:flex;flex-wrap:wrap;gap:8px 18px;margin:17px 0 22px;font-size:.9rem}}.nav a{{padding:4px 0;font-weight:600}}.grid{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px;align-items:start}}.project{{min-width:0;background:#fff;border:1px solid #d5dfe8;border-radius:12px;padding:20px;scroll-margin-top:12px}}.project:last-child{{grid-column:1/-1}}.track{{margin:0}}.pitch{{font-size:1rem;margin:7px 0}}.mode{{font-size:.8rem;color:#50657a;margin:8px 0 14px}}.actions{{display:flex;flex-wrap:wrap;gap:9px;align-items:center;margin:10px 0}}.primary{{background:#244f7b;color:#fff;text-decoration:none;padding:10px 13px;border-radius:7px;font-size:.88rem;font-weight:650}}.video{{padding:7px 0;font-size:.87rem}}.task{{border-top:1px solid #e1e7ee;margin-top:15px;padding-top:5px;font-size:.9rem}}.task p{{margin:4px 0 10px}}.related{{font-size:.84rem;line-height:1.8;margin:9px 0}}details{{border-top:1px solid #e1e7ee;margin-top:12px;padding-top:11px;font-size:.85rem}}summary{{cursor:pointer;font-weight:650;color:#234a6d}}.detail-body{{padding:8px 0 0}}.scope{{color:#4b6178}}.archive{{border-top:1px solid #cbd6e2;margin-top:25px;padding-top:18px;font-size:.9rem}}footer{{color:#4b6178;font-size:.83rem;margin-top:16px}}.skip{{position:absolute;left:8px;top:-100px;background:white;padding:10px}}.skip:focus{{top:8px}}@media(max-width:700px){{main{{padding:22px 13px 36px}}.grid{{grid-template-columns:1fr}}.project{{padding:16px}}.nav{{gap:4px 15px}}.project:last-child{{grid-column:auto}}}}
</style></head><body><a class="skip" href="#projects">Skip to project reviews</a><main><header><p class="eyebrow">Long Tail Hackathon / 9 December 2026</p><h1>MIDAS — start your review</h1><p class="intro">Five independent entries, five concrete reviewer tasks. Select your track, try the primary demonstration, and expand the evidence only when needed.</p><p class="scope-note"><strong>Evidence boundary.</strong> The four public browser applications demonstrate synthetic data without credentials. Recorded authorized provider tests are separate. Pocket Scan is a native Android APK; its browser page checks file integrity only. No prize, eligibility determination or live performance claim.</p></header>
<nav class="nav" aria-label="Choose a project">{nav}<a href="evidence-20261209.html">Full evidence index</a></nav>
<div class="grid" id="projects">{"".join(cards)}</div>
<section class="archive"><h2>Full evidence index</h2><p>All previously listed source pins, original videos, recorded tests, supplemental numerical audits and the historical Pocket Scan build remain available in the <a href="evidence-20261209.html">detailed evidence index</a>. Use the current 0.1.2 APK above for the mobile entry.</p></section>
<footer>Public links require Internet access; no provider credentials are needed to view the web demonstrations. CoinGecko market data in earlier authorized tests is indicative. No financial recommendation. This is supplementary reviewer navigation, not a new contest entry.</footer></main></body></html>
"""

if __name__=="__main__":
    (ROOT/"index.html").write_text(render(),encoding="utf-8")
