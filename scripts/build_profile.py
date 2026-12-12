#!/usr/bin/env python3
"""Build Hasnaat's profile art from live GitHub data.

Everything here is hand-drawn SVG: the aurora hero, the terminal "neofetch"
card, the link pills, and the frame around Platane/snk's contribution snake.
Run with a token in GITHUB_TOKEN (or the gh CLI logged in):

    python3 scripts/build_profile.py
    python3 scripts/build_profile.py --offline          # reuse .cache/profile.json
    python3 scripts/build_profile.py --snake raw.svg    # frame a fresh snake
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import os
import pathlib
import random
import re
import subprocess
import sys
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
CACHE = ROOT / ".cache" / "profile.json"
USER = "Hasnaathussain"

# ── the aurora palette ────────────────────────────────────────────────────────
BG = "#070811"
BG2 = "#0a0c18"
PANEL = "#0b0e1b"
LINE = "#1c2239"
LINE2 = "#2a3350"
INK = "#f2efff"
INK2 = "#b9bed4"
MUTED = "#6d7694"
DIM = "#48516c"
VIOLET = "#b79cff"
CYAN = "#7fe3ff"
ROSE = "#ff9ec9"
MINT = "#8ef0c8"
GOLD = "#ffd18a"

SANS = ("'Segoe UI',-apple-system,BlinkMacSystemFont,'Helvetica Neue',Arial,"
        "sans-serif")
MONO = ("ui-monospace,SFMono-Regular,'SF Mono',Menlo,Consolas,"
        "'Liberation Mono',monospace")
SERIF = ("'Iowan Old Style','Palatino Linotype',Palatino,Georgia,"
         "'Times New Roman',serif")

ASCII_ROWS = [
    '.-::=+:*+++==-=------===++*+**##%%%%*#%###*+',
    ' -:+%#-++*#*+**++==+=====--===++**####%####*',
    '.-.=@@+-+#+--.  . .::-++++=++++===++#*+*****',
    ':::===-:--::-..:. ..::-:::::-=+=***+#*+***##',
    '-*==--. .:::.:-=: .:::-:.. .:...:*##%#*#**#%',
    '=#=-=-..::---::-. .:....  ..     =@%%%%%#+%@',
    '+*=-:.:-:::-+++=-::-::::..      .=#%%%%%%+%@',
    '==:::.::-=+**++*#%*-=*=-::       .+%%%#++-+@',
    '---... . *@%%##%@@#+*#**+=.      :*%###=--*@',
    '=-::.. :++@@@@@@%%#+=#%##+:..   .*%%#++*#+%@',
    '=*:.:.. *%%@@@%@%%*==**#*=::    :%%%#*==++#@',
    '-#=--....*#%@%%%%##*+++*+=:.    :*+**++===#@',
    '-*=-::.... =@@@@@%####===-       :.:===---*@',
    ':--=::::::. *%%%%%##*=-:-:   .  .-+=-++=-:*#',
    '.#**=:-:::. *@%###*+=-----    :-:++=:::=+-#@',
    ':=-=+-:::::-%@@%%%%#*++++=:--:=-.-=:  .::-*%',
    '%=.=**+*##%%%@@@@%%#**#***+****+==-:  :.:=-+',
    '%#+#%%%%%#%@%%%%%%%####******###%**#*=:-:-=+',
    '%%#%%#%%%#%%%%%%%#######*#####*#%**#%%%#*+==',
    '#%#%%#%@%##%%%%%%##########%#*##%*#%##%%%**=',
    '#%#%%#%%%%##%%%%%%#######%%####%####*%%%*=##',
]

# notable upstream merges, newest/most-used first; README uses the same list
MERGED = [
    ("featrs/featrs", "12 fixes", "Data-quality, preprocessing and time-series edge cases"),
    ("pydantic/pydantic-ai", "#6098", "Bedrock tool results with co-located attachments"),
    ("mlflow/mlflow", "#25807", "Strands autologging with foreign OpenTelemetry spans"),
    ("apache/datafusion", "#24484", "`CASE` evaluation for custom physical expressions"),
    ("ultralytics/ultralytics", "#25153", "RT-DETR `max_det` in export and validation"),
    ("tobymao/sqlglot", "#7807", "Parenthesized SQLite tuple parsing"),
    ("plotly/plotly.js", "#7768", "Exponent formatting for small tick values"),
    ("1mcp-app/agent", "#557", "Protocol-era-aware conformance checks"),
    ("dprint/dprint", "#1532", "Markdown YAML front matter, documented"),
    ("foundry-rs/foundry", "#18660", "Anvil forked-log keys by `Filter`"),
]

OPEN = [
    ("apache/datafusion", "#27828", "test: verify final grouping-set aggregation spills"),
    ("apache/datafusion", "#27675", "test: cover the filter pushdown join guard"),
    ("paradigmxyz/reth", "#28655", "fix(rpc): reject conflicting simulation lists"),
    ("dprint/dprint-plugin-markdown", "#364", "fix: preserve YAML whitespace in front matter"),
    ("featrs/featrs", "#490", "fix(imputer): validate AutoImputer thresholds at fit"),
    ("bentoml/BentoML", "#5671", "fix(server): retain CapacityLimiter slot"),
    ("BerriAI/litellm", "#32452", "fix(utils): drop_params for embedding dimensions"),
    ("pandas-dev/pandas", "#66209", "BUG: resample with CustomBusinessDay and closed='right'"),
    ("getzep/graphiti", "#1604", "fix: respect LLMConfig.max_tokens"),
]


# ── tiny SVG toolkit ─────────────────────────────────────────────────────────
def esc(s: str) -> str:
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def txt(x, y, s, *, fill=INK2, size=13, weight=400, font=MONO, anchor="start",
        ls=None, opacity=None, cls=None, extra=""):
    a = f'<text x="{x:.1f}" y="{y:.1f}" font-family="{font}" font-size="{size}" ' \
        f'font-weight="{weight}" fill="{fill}" text-anchor="{anchor}"'
    if ls is not None:
        a += f' letter-spacing="{ls}"'
    if opacity is not None:
        a += f' opacity="{opacity}"'
    if cls:
        a += f' class="{cls}"'
    if extra:
        a += " " + extra
    return a + f' xml:space="preserve">{esc(s)}</text>'


def _stop(o, c, a=None):
    return (f'<stop offset="{o}" stop-color="{c}"'
            + (f' stop-opacity="{a}"' if a is not None else "") + "/>")


def lg(id_, stops, x1=0, y1=0, x2=0, y2=1):
    body = "".join(_stop(*st) for st in stops)
    return (f'<linearGradient id="{id_}" x1="{x1}" y1="{y1}" x2="{x2}" '
            f'y2="{y2}">{body}</linearGradient>')


def rg(id_, stops, cx="50%", cy="50%", r="50%"):
    body = "".join(_stop(*st) for st in stops)
    return f'<radialGradient id="{id_}" cx="{cx}" cy="{cy}" r="{r}">{body}</radialGradient>'


def frame(w, h, *, rx=20, edge=True):
    """The shared card shell: deep space, faint grain, aurora edge."""
    out = [f'<rect x="0.5" y="0.5" width="{w-1}" height="{h-1}" rx="{rx}" fill="url(#card)"/>']
    out.append(f'<rect x="0.5" y="0.5" width="{w-1}" height="{h-1}" rx="{rx}" '
               f'fill="none" stroke="url(#edge)" stroke-width="1"/>')
    out.append(f'<path d="M{rx} 0.5h{w-2*rx}" stroke="{INK}" stroke-opacity=".10" '
               f'stroke-width="1" fill="none"/>')
    return "".join(out)


def defs_common(w, h):
    return (
        "<defs>"
        + lg("card", [(0, BG), (1, BG2)])
        + lg("edge", [(0, VIOLET, ".42"), (.45, "#39456b", ".55"), (1, CYAN, ".30")], 0, 0, 1, 1)
        + rg("violetBlob", [(0, "#7b5cff", ".55"), (1, "#7b5cff", "0")])
        + rg("cyanBlob", [(0, "#3fd9ff", ".42"), (1, "#3fd9ff", "0")])
        + rg("roseBlob", [(0, "#ff8fc0", ".34"), (1, "#ff8fc0", "0")])
        + rg("mintBlob", [(0, "#8ef0c8", ".40"), (1, "#8ef0c8", "0")])
        + lg("nameFill", [(0, INK), (.55, "#d8d2ff"), (1, "#9fdcff")], 0, 0, 1, 0)
        + lg("violetCyan", [(0, VIOLET), (1, CYAN)], 0, 0, 1, 0)
        + lg("mintCyan", [(0, MINT), (1, CYAN)], 0, 0, 1, 0)
        + lg("roseGold", [(0, ROSE), (1, GOLD)], 0, 0, 1, 0)
        + '<filter id="blur60" x="-60%" y="-60%" width="220%" height="220%">'
          '<feGaussianBlur stdDeviation="55"/></filter>'
        + '<filter id="blur18" x="-80%" y="-80%" width="260%" height="260%">'
          '<feGaussianBlur stdDeviation="14"/></filter>'
        + '<filter id="glow" x="-120%" y="-120%" width="340%" height="340%">'
          '<feGaussianBlur stdDeviation="3.4" result="b"/>'
          '<feMerge><feMergeNode in="b"/><feMergeNode in="b"/>'
          '<feMergeNode in="SourceGraphic"/></feMerge></filter>'
        + "</defs>"
    )


def stars(seed, n, x0, y0, x1, y1, rmax=1.5):
    rnd = random.Random(seed)
    out = []
    for i in range(n):
        x = rnd.uniform(x0, x1)
        y = rnd.uniform(y0, y1)
        r = rnd.uniform(.45, rmax)
        o = rnd.uniform(.10, .50)
        d = rnd.uniform(0, 7)
        out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.2f}" fill="{INK}" '
                   f'opacity="{o:.2f}" class="twinkle" style="animation-delay:-{d:.2f}s"/>')
    return "".join(out)


def local_time(now=None):
    now = now or dt.datetime.now(dt.timezone.utc)
    return now.astimezone(dt.timezone(dt.timedelta(hours=5)))


# ── live data ────────────────────────────────────────────────────────────────
def token():
    t = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if t:
        return t
    try:
        return subprocess.check_output(["gh", "auth", "token"], text=True).strip()
    except Exception:
        sys.exit("Need GITHUB_TOKEN or an authenticated gh CLI.")


def api(path, tok):
    req = urllib.request.Request(
        "https://api.github.com" + path,
        headers={"Authorization": f"bearer {tok}",
                 "Accept": "application/vnd.github+json",
                 "User-Agent": "hasnaat-profile-builder"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def graphql(query, tok):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query}).encode(),
        headers={"Authorization": f"bearer {tok}",
                 "Content-Type": "application/json",
                 "User-Agent": "hasnaat-profile-builder"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def streaks(days):
    counts = [d["contributionCount"] for d in days]
    longest = run = 0
    for c in counts:
        run = run + 1 if c else 0
        longest = max(longest, run)
    if counts and counts[-1] == 0:
        counts = counts[:-1]
    current = 0
    for c in reversed(counts):
        if not c:
            break
        current += 1
    return longest, current


def fetch(tok):
    q = """
    {
      user(login: "%s") {
        name bio location websiteUrl
        followers { totalCount }
        repositories(privacy: PUBLIC) { totalCount }
        contributionsCollection {
          totalCommitContributions
          totalPullRequestContributions
          contributionCalendar {
            totalContributions
            weeks { firstDay contributionDays { date contributionCount } }
          }
        }
      }
    }""" % USER
    u = graphql(q, tok)["data"]["user"]
    repos = api(f"/users/{USER}/repos?per_page=100&sort=pushed", tok)
    merged = api(f"/search/issues?q=author:{USER}+type:pr+is:merged+-user:{USER}&per_page=1", tok)["total_count"]
    opened = api(f"/search/issues?q=author:{USER}+type:pr+is:open+-user:{USER}&per_page=1", tok)["total_count"]
    cal = u["contributionsCollection"]["contributionCalendar"]
    days = [d for w in cal["weeks"] for d in w["contributionDays"]]
    weeks = cal["weeks"]
    weekly = [sum(d["contributionCount"] for d in w["contributionDays"]) for w in weeks]
    longest, current = streaks(days)
    own = [r for r in repos if not r["fork"]]
    return {
        "name": (u["name"] or USER).strip().title(),
        "location": u["location"],
        "site": (u["websiteUrl"] or "").replace("https://", "").rstrip("/"),
        "followers": u["followers"]["totalCount"],
        "repos": len(repos),
        "own": len(own),
        "forks": len(repos) - len(own),
        "stars": sum(r["stargazers_count"] for r in own),
        "contribs": cal["totalContributions"],
        "commits": u["contributionsCollection"]["totalCommitContributions"],
        "prs": u["contributionsCollection"]["totalPullRequestContributions"],
        "merged": merged,
        "open": opened,
        "longest": longest,
        "current": current,
        "weeks": [(w["firstDay"], sum(d["contributionCount"] for d in w["contributionDays"]))
                  for w in weeks],
        "first_day": days[0]["date"],
        "last_day": days[-1]["date"],
        "synced": local_time().strftime("%d %b %Y"),
    }


def load(offline=False):
    if offline:
        return json.loads(CACHE.read_text())
    data = fetch(token())
    CACHE.parent.mkdir(exist_ok=True)
    CACHE.write_text(json.dumps(data, indent=1))
    return data


# ── hero ─────────────────────────────────────────────────────────────────────
def render_hero(d):
    W, H = 1200, 360
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
         f'viewBox="0 0 {W} {H}" role="img" aria-labelledby="ht hd">',
         f'<title id="ht">Hasnaat Hussain — AI/ML engineer</title>',
         f'<desc id="hd">An aurora-night banner. Hasnaat Hussain, AI/ML engineer in '
         f'Islamabad, building agent infrastructure and reliable LLM integrations. '
         f'{d["contribs"]:,} contributions in the last year and {d["merged"]} merged '
         f'upstream pull requests.</desc>',
         "<style>",
         "@keyframes drift1{0%,100%{transform:translate(0,0) scale(1)}50%{transform:translate(30px,-18px) scale(1.08)}}",
         "@keyframes drift2{0%,100%{transform:translate(0,0) scale(1)}50%{transform:translate(-26px,14px) scale(1.05)}}",
         "@keyframes twinkle{0%,100%{opacity:.15}50%{opacity:.65}}",
         "@keyframes dash{to{stroke-dashoffset:-160}}",
         "@keyframes fade{from{opacity:0;transform:translateY(7px)}to{opacity:1;transform:translateY(0)}}",
         "@keyframes blink{0%,48%{opacity:1}49%,100%{opacity:0}}",
         ".twinkle{animation:twinkle 4.8s ease-in-out infinite}",
         ".drift1{transform-box:fill-box;transform-origin:center;animation:drift1 16s ease-in-out infinite}",
         ".drift2{transform-box:fill-box;transform-origin:center;animation:drift2 19s ease-in-out infinite}",
         ".rise{animation:fade .9s cubic-bezier(.22,.7,.2,1) both}",
         ".link{animation:dash 7s linear infinite}",
         ".caret{animation:blink 1.15s steps(1) infinite}",
         "@media (prefers-reduced-motion: reduce){*{animation:none!important}}",
         "</style>",
         defs_common(W, H)]
    s.append(frame(W, H))
    # aurora
    s.append('<g class="drift1"><ellipse cx="190" cy="-10" rx="440" ry="250" fill="url(#violetBlob)" filter="url(#blur60)"/></g>')
    s.append('<g class="drift2"><ellipse cx="1080" cy="380" rx="420" ry="250" fill="url(#cyanBlob)" filter="url(#blur60)"/></g>')
    s.append('<g class="drift2" style="animation-delay:-8s"><ellipse cx="720" cy="10" rx="300" ry="160" fill="url(#roseBlob)" filter="url(#blur60)"/></g>')
    s.append(stars(11, 46, 30, 24, 1170, 336))
    # faint vertical grid
    s.append('<g opacity=".30">')
    for x in range(60, 1200, 60):
        s.append(f'<line x1="{x}" y1="22" x2="{x}" y2="338" stroke="{INK}" stroke-opacity=".028"/>')
    s.append('</g>')

    # left: identity
    s.append(f'<g class="rise">')
    s.append(f'<circle cx="66" cy="67" r="3.2" fill="{MINT}"/>')
    s.append(f'<circle cx="66" cy="67" r="7" fill="none" stroke="{MINT}" stroke-opacity=".35"/>')
    s.append(txt(80, 72, "OPEN SOURCE  ·  AI INFRASTRUCTURE", fill=MUTED, size=10.5, ls=2.6, weight=500))
    s.append(f'</g>')
    s.append(f'<g class="rise" style="animation-delay:.08s">')
    s.append(txt(60, 157, d["name"], fill="url(#nameFill)", size=62, weight=300, font=SANS, ls="-1.6"))
    s.append('</g>')
    s.append(f'<g class="rise" style="animation-delay:.16s">')
    s.append(txt(62, 199, "Building the quiet layer beneath intelligent software.",
                 fill="#d3d7f2", size=21, weight=400, font=SERIF, ls=".1",
                 extra='font-style="italic"'))
    s.append(txt(62, 231, "AI/ML engineer — agent infrastructure, reliable LLM integrations.",
                 fill=INK2, size=13, weight=400, ls=".15"))
    s.append('</g>')

    # pills
    pills = [("ISLAMABAD · UTC+5", CYAN),
             (f'{d["contribs"]:,} CONTRIBUTIONS / YR', VIOLET),
             (f'{d["merged"]} UPSTREAM MERGES', MINT)]
    x = 62
    s.append(f'<g class="rise" style="animation-delay:.24s">')
    for label, accent in pills:
        w = 30 + len(label) * 7.45
        s.append(f'<rect x="{x:.1f}" y="252" width="{w:.1f}" height="30" rx="15" '
                 f'fill="#111527" fill-opacity=".72" stroke="{LINE2}"/>')
        s.append(f'<circle cx="{x+15:.1f}" cy="267" r="2.6" fill="{accent}"/>')
        s.append(txt(x + 25, 271.5, label, fill="#c3c9e2", size=10.5, weight=500, ls="1.1"))
        x += w + 10
    s.append('</g>')

    s.append(f'<g class="rise" style="animation-delay:.32s">')
    cmd = "agent tooling, tracing, and the data paths underneath"
    s.append(txt(62, 322, "$", fill=MINT, size=11.5, weight=500))
    s.append(txt(78, 322, "currently  →  " + cmd, fill=MUTED, size=11.5))
    s.append(f'<rect x="{78 + len("currently  →  " + cmd) * 7.15 + 2:.1f}" y="310" width="6.4" '
             f'height="13" fill="{MINT}" class="caret" opacity=".9"/>')
    s.append('</g>')

    # right: constellation / agent trace
    hx, hy = 982, 186
    sats = [(858, 98, "tools", VIOLET), (838, 268, "evals", ROSE),
            (1112, 104, "traces", CYAN), (1096, 276, "data", GOLD),
            (996, 62, "models", MINT)]
    s.append('<g opacity=".9">')
    s.append(f'<circle cx="{hx}" cy="{hy}" r="156" fill="none" stroke="{INK}" stroke-opacity=".07" stroke-dasharray="1 7"/>')
    s.append(f'<circle cx="{hx}" cy="{hy}" r="112" fill="none" stroke="{INK}" stroke-opacity=".06"/>')
    s.append(f'<circle cx="{hx}" cy="{hy}" r="68" fill="none" stroke="{INK}" stroke-opacity=".09" stroke-dasharray="2 5">'
             f'<animateTransform attributeName="transform" type="rotate" from="0 {hx} {hy}" '
             f'to="360 {hx} {hy}" dur="60s" repeatCount="indefinite"/></circle>')
    s.append('</g>')
    for i, (x2, y2, label, accent) in enumerate(sats):
        mx, my = (hx + x2) / 2 + (y2 - hy) * .22, (hy + y2) / 2 - (x2 - hx) * .22
        path = f"M{hx} {hy} Q{mx:.0f} {my:.0f} {x2} {y2}"
        s.append(f'<path d="{path}" fill="none" stroke="url(#violetCyan)" stroke-opacity=".24" stroke-width="1"/>')
        s.append(f'<path d="{path}" fill="none" stroke="{accent}" stroke-opacity=".55" '
                 f'stroke-width="1.1" stroke-dasharray="3 9" class="link" '
                 f'style="animation-delay:-{i*1.3:.1f}s"/>')
        s.append(f'<circle r="2.3" fill="{accent}" filter="url(#glow)">'
                 f'<animateMotion dur="{6+i*0.9:.1f}s" repeatCount="indefinite" path="{path}" '
                 f'begin="-{i*1.7:.1f}s"/></circle>')
        s.append(f'<circle cx="{x2}" cy="{y2}" r="9" fill="{accent}" opacity=".10"/>')
        s.append(f'<circle cx="{x2}" cy="{y2}" r="3.2" fill="{accent}"/>')
        lx = x2 + (12 if x2 >= hx else -12)
        anchor = "start" if x2 >= hx else "end"
        s.append(txt(lx, y2 + 4, label, fill=MUTED, size=9.5, anchor=anchor, ls="1.6"))
    # hub
    s.append(f'<circle cx="{hx}" cy="{hy}" r="40" fill="{VIOLET}" opacity=".07" filter="url(#blur18)"/>')
    s.append(f'<circle cx="{hx}" cy="{hy}" r="25" fill="#0d1121" stroke="url(#violetCyan)" stroke-width="1.2"/>')
    star = (f'{hx},{hy-11} {hx+2.6},{hy-2.6} {hx+11},{hy} {hx+2.6},{hy+2.6} '
            f'{hx},{hy+11} {hx-2.6},{hy+2.6} {hx-11},{hy} {hx-2.6},{hy-2.6}')
    s.append(f'<polygon points="{star}" fill="{MINT}" filter="url(#glow)"/>')
    s.append(txt(hx, hy + 44, "AGENT CORE", fill=DIM, size=8.5, anchor="middle", ls="2.2"))
    s.append('</svg>')
    return "".join(s)


# ── mobile hero ──────────────────────────────────────────────────────────────
def render_hero_mobile(d):
    W, H = 640, 740
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
         f'viewBox="0 0 {W} {H}" role="img" aria-labelledby="hmt hmd">',
         '<title id="hmt">Hasnaat Hussain — AI/ML engineer</title>',
         f'<desc id="hmd">A portrait-format aurora banner with a small agent '
         f'constellation. {d["contribs"]:,} contributions in the last year, '
         f'{d["merged"]} merged upstream pull requests, {d["repos"]} public repositories.</desc>',
         "<style>",
         "@keyframes twinkle{0%,100%{opacity:.15}50%{opacity:.65}}",
         "@keyframes dash{to{stroke-dashoffset:-160}}",
         "@keyframes fade{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:translateY(0)}}",
         "@keyframes blink{0%,48%{opacity:1}49%,100%{opacity:0}}",
         ".twinkle{animation:twinkle 4.8s ease-in-out infinite}",
         ".rise{animation:fade .9s cubic-bezier(.22,.7,.2,1) both}",
         ".link{animation:dash 7s linear infinite}",
         ".caret{animation:blink 1.15s steps(1) infinite}",
         "@media (prefers-reduced-motion: reduce){*{animation:none!important}}",
         "</style>",
         defs_common(W, H)]
    s.append(frame(W, H, rx=18))
    s.append('<ellipse cx="90" cy="0" rx="300" ry="190" fill="url(#violetBlob)" filter="url(#blur60)"/>')
    s.append('<ellipse cx="600" cy="700" rx="300" ry="190" fill="url(#cyanBlob)" filter="url(#blur60)"/>')
    s.append('<ellipse cx="480" cy="20" rx="190" ry="120" fill="url(#roseBlob)" filter="url(#blur60)"/>')
    s.append(stars(23, 40, 16, 18, 624, 684))

    s.append(f'<g class="rise">')
    s.append(f'<circle cx="40" cy="59" r="3" fill="{MINT}"/>')
    s.append(txt(52, 63, "OPEN SOURCE · AI INFRASTRUCTURE", fill=MUTED, size=10, ls="2.1", weight=500))
    s.append('</g>')
    s.append(f'<g class="rise" style="animation-delay:.08s">')
    s.append(txt(36, 136, "Hasnaat", fill="url(#nameFill)", size=52, weight=300, font=SANS, ls="-1.2"))
    s.append(txt(36, 188, "Hussain", fill="url(#nameFill)", size=52, weight=300, font=SANS, ls="-1.2"))
    s.append('</g>')
    s.append(f'<g class="rise" style="animation-delay:.16s">')
    s.append(txt(38, 225, "Building the quiet layer", fill="#d3d7f2", size=23, font=SERIF,
                 extra='font-style="italic"'))
    s.append(txt(38, 253, "beneath intelligent software.", fill="#d3d7f2", size=23, font=SERIF,
                 extra='font-style="italic"'))
    s.append(txt(38, 285, "AI/ML engineer — agent infrastructure", fill=INK2, size=13))
    s.append(txt(38, 305, "and reliable LLM integrations.", fill=INK2, size=13))
    s.append('</g>')

    # stat strip
    s.append(f'<g class="rise" style="animation-delay:.24s">')
    vals = [(f'{d["contribs"]:,}', "CONTRIBUTIONS", INK),
            (str(d["merged"]), "MERGED UPSTREAM", MINT),
            (str(d["repos"]), "PUBLIC REPOS", CYAN)]
    for i, (num, label, col) in enumerate(vals):
        x = 38 + i * 196
        s.append(txt(x, 356, num, fill=col, size=27, weight=600, font=SANS, ls="-.6"))
        s.append(txt(x, 374, label, fill=MUTED, size=9, ls="1.1"))
        if i:
            s.append(f'<line x1="{x-24}" y1="332" x2="{x-24}" y2="368" stroke="{LINE}"/>')
    s.append('</g>')

    # constellation
    hx, hy = 320, 550
    sats = [(176, 474, "tools", VIOLET, "end"), (470, 474, "traces", CYAN, "start"),
            (188, 658, "evals", ROSE, "end"), (456, 658, "data", GOLD, "start")]
    s.append('<g opacity=".9">')
    s.append(f'<circle cx="{hx}" cy="{hy}" r="152" fill="none" stroke="{INK}" stroke-opacity=".07" stroke-dasharray="1 7"/>')
    s.append(f'<circle cx="{hx}" cy="{hy}" r="96" fill="none" stroke="{INK}" stroke-opacity=".08" stroke-dasharray="2 5">'
             f'<animateTransform attributeName="transform" type="rotate" from="0 {hx} {hy}" '
             f'to="360 {hx} {hy}" dur="60s" repeatCount="indefinite"/></circle>')
    s.append('</g>')
    for i, (x2, y2, label, accent, anchor) in enumerate(sats):
        mx, my = (hx + x2) / 2 + (y2 - hy) * .22, (hy + y2) / 2 - (x2 - hx) * .22
        path = f"M{hx} {hy} Q{mx:.0f} {my:.0f} {x2} {y2}"
        s.append(f'<path d="{path}" fill="none" stroke="url(#violetCyan)" stroke-opacity=".24"/>')
        s.append(f'<path d="{path}" fill="none" stroke="{accent}" stroke-opacity=".55" '
                 f'stroke-width="1.1" stroke-dasharray="3 9" class="link" style="animation-delay:-{i*1.3:.1f}s"/>')
        s.append(f'<circle r="2.2" fill="{accent}" filter="url(#glow)">'
                 f'<animateMotion dur="{6+i*0.8:.1f}s" repeatCount="indefinite" path="{path}" begin="-{i*1.5:.1f}s"/></circle>')
        s.append(f'<circle cx="{x2}" cy="{y2}" r="8" fill="{accent}" opacity=".10"/>')
        s.append(f'<circle cx="{x2}" cy="{y2}" r="3" fill="{accent}"/>')
        if anchor == "end":
            s.append(txt(x2 - 13, y2 + 4, label, fill=MUTED, size=10, anchor="end", ls="1.4"))
        elif anchor == "middle":
            s.append(txt(x2, y2 - 14, label, fill=MUTED, size=10, anchor="middle", ls="1.4"))
        else:
            s.append(txt(x2 + 13, y2 + 4, label, fill=MUTED, size=10, anchor="start", ls="1.4"))
    s.append(f'<circle cx="{hx}" cy="{hy}" r="25" fill="#0d1121" stroke="url(#violetCyan)" stroke-width="1.2"/>')
    star = (f'{hx},{hy-11} {hx+2.6},{hy-2.6} {hx+11},{hy} {hx+2.6},{hy+2.6} '
            f'{hx},{hy+11} {hx-2.6},{hy+2.6} {hx-11},{hy} {hx-2.6},{hy-2.6}')
    s.append(f'<polygon points="{star}" fill="{MINT}" filter="url(#glow)"/>')
    s.append(txt(hx, hy + 42, "AGENT CORE", fill=DIM, size=8.5, anchor="middle", ls="2.2"))

    s.append(f'<g class="rise" style="animation-delay:.32s">')
    s.append(txt(38, 716, "$", fill=MINT, size=11, weight=500))
    s.append(txt(52, 716, "currently → agent tooling, tracing, data paths", fill=MUTED, size=11))
    s.append(f'<rect x="{52 + len("currently → agent tooling, tracing, data paths") * 6.6 + 2:.1f}" '
             f'y="705" width="6" height="12" fill="{MINT}" class="caret" opacity=".9"/>')
    s.append('</g>')
    s.append('</svg>')
    return "".join(s)



# ── neofetch card ────────────────────────────────────────────────────────────
def spark_data(d):
    weeks = d["weeks"][-53:]
    vals = [v for _, v in weeks]
    peak = max(vals) if vals else 1
    return weeks, vals, peak


def render_neofetch(d):
    W, H = 1200, 660
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
         f'viewBox="0 0 {W} {H}" role="img" aria-labelledby="nt nd">',
         '<title id="nt">Hasnaat Hussain — terminal profile</title>',
         f'<desc id="nd">A terminal-shaped profile card. {d["name"]}, AI/ML engineer in '
         f'{d["location"]}. {d["contribs"]:,} contributions in the last year, '
         f'{d["merged"]} merged and {d["open"]} open upstream pull requests, '
         f'{d["repos"]} public repositories. A live ASCII portrait sits beside the stats.</desc>',
         "<style>",
         "@keyframes rise{from{transform:scaleY(0)}to{transform:scaleY(1)}}",
         "@keyframes blink{0%,48%{opacity:1}49%,100%{opacity:0}}",
         "@keyframes pulse{0%,100%{opacity:.35}50%{opacity:1}}",
         "@keyframes sheen{0%{transform:translateX(-120px)}100%{transform:translateX(1250px)}}",
         ".bar{transform-box:fill-box;transform-origin:center bottom;"
         "animation:rise .7s cubic-bezier(.2,.75,.2,1) both}",
         ".caret{animation:blink 1.2s steps(1) infinite}",
         ".pulse{animation:pulse 3.6s ease-in-out infinite}",
         ".sheen{animation:sheen 9s ease-in-out infinite}",
         "@media (prefers-reduced-motion: reduce){*{animation:none!important}}",
         "</style>",
         defs_common(W, H)]
    s.append(frame(W, H))
    # title bar
    s.append(f'<path d="M20 .5h1160a20 20 0 0 1 20 20v23.5H.5V20.5a20 20 0 0 1 20-20z" fill="#0e1222"/>')
    s.append(f'<rect x="1" y="44" width="1198" height="1" fill="{LINE}"/>')
    for cx, c in ((24, "#ff7b8a"), (44, "#ffd18a"), (64, "#7ee0b8")):
        s.append(f'<circle cx="{cx}" cy="22" r="5" fill="{c}" opacity=".9"/>')
    s.append(txt(84, 27, "hasnaat@aurora", fill="#c6cce6", size=11.5, weight=500))
    s.append(txt(84 + 104, 27, ": ~/profile — zsh", fill=DIM, size=11.5))
    s.append(txt(1180, 27, f"synced {d['synced']} · 120×40", fill=DIM, size=10.5, anchor="end"))
    # a barely-there aurora behind the card
    s.append(f'<ellipse cx="1080" cy="620" rx="330" ry="200" fill="url(#violetBlob)" opacity=".20" filter="url(#blur60)"/>')
    s.append(f'<ellipse cx="210" cy="80" rx="260" ry="150" fill="url(#cyanBlob)" opacity=".12" filter="url(#blur60)"/>')

    # left: ASCII portrait
    s.append(txt(52, 82, "// portrait", fill=DIM, size=9.5, ls="2.2"))
    s.append(lg("portraitFill", [(0, MINT), (.38, CYAN), (.72, "#9fb6ff"), (1, VIOLET)], 0, 0, 0, 1))
    s.append(f'<g opacity=".98">')
    for i, row in enumerate(ASCII_ROWS):
        y = 100 + i * 11.6
        s.append(f'<text x="52" y="{y:.1f}" font-family="{MONO}" font-size="10.4" '
                 f'fill="url(#portraitFill)" xml:space="preserve">{esc(row)}</text>')
    s.append('</g>')
    # palette
    s.append(f'<line x1="52" y1="380" x2="344" y2="380" stroke="{LINE}"/>')
    s.append(txt(52, 404, "// palette", fill=DIM, size=9.5, ls="2.2"))
    swatches = [("aurora", VIOLET), ("signal", CYAN), ("bloom", ROSE),
                ("mint", MINT), ("gold", GOLD), ("ink", INK)]
    for i, (name, c) in enumerate(swatches):
        col, row = i % 3, i // 3
        x, y = 52 + col * 100, 418 + row * 24
        s.append(f'<rect x="{x}" y="{y}" width="10" height="10" rx="3" fill="{c}"/>')
        s.append(txt(x + 17, y + 9, name, fill=MUTED, size=9.5))
    # mood line
    s.append(f'<line x1="52" y1="486" x2="344" y2="486" stroke="{LINE}"/>')
    s.append(txt(52, 516, "The details are", fill="#b7bdd8", size=17, font=SERIF,
                 extra='font-style="italic"'))
    s.append(txt(52, 538, "the design.", fill="#b7bdd8", size=17, font=SERIF,
                 extra='font-style="italic"'))
    s.append(txt(52, 566, "— a note to self", fill=DIM, size=10))
    # faint location stamp
    s.append(f'<path d="M52 606h3l1-3 1 3h3l-2.5 2 1 3-2.5-2-2.5 2 1-3z" fill="{MUTED}" opacity=".7"/>')
    s.append(txt(66, 611, "33.6844° N, 73.0479° E", fill=DIM, size=9.5, ls=".6"))

    # right column
    X = 400
    s.append(txt(X, 96, d["name"], fill="url(#nameFill)", size=30, weight=600, font=SANS, ls="-.4"))
    s.append(f'<circle cx="{X+2}" cy="115" r="2.4" fill="{MINT}" class="pulse"/>')
    s.append(txt(X + 12, 119, "AI/ML engineer  ·  Islamabad, Pakistan  ·  open source",
                 fill=MUTED, size=11.5))
    # live chip
    s.append(f'<rect x="1078" y="80" width="78" height="26" rx="13" fill="#101628" stroke="{LINE2}"/>')
    s.append(f'<circle cx="1092" cy="93" r="2.8" fill="{MINT}" class="pulse"/>')
    s.append(txt(1101, 97, "live data", fill="#a9b2cc", size=9.5, ls=".8"))

    rows = [
        ("role", "AI/ML engineer — agent infrastructure"),
        ("focus", "agent tooling · reliable LLM integrations"),
        ("stack", "Python · TypeScript · C++ · Rust · SQL"),
        ("tools", "Pydantic AI · FastAPI · MCP · Next.js"),
        ("shell", "zsh · VS Code · uv · ruff"),
        ("base", f'{d["location"]} · UTC+5'),
    ]
    y = 158
    for k, v in rows:
        s.append(txt(X, y, k, fill=VIOLET, size=11.5, weight=500))
        s.append(txt(X + 76, y, v, fill=INK2, size=11.5))
        y += 25

    s.append(f'<line x1="{X}" y1="318" x2="1156" y2="318" stroke="{LINE}"/>')
    s.append(txt(X, 346, "github signal", fill=GOLD, size=10, ls="2.2", weight=500))
    s.append(txt(1156, 346, "last 12 months", fill=DIM, size=9.5, anchor="end", ls="1"))

    stats = [(f'{d["contribs"]:,}', "contributions", "this year", INK),
             (str(d["merged"]), "upstream merges", "across 10 projects", MINT),
             (str(d["open"]), "upstream open", "in review", GOLD),
             (str(d["repos"]), "public repos", f'{d["own"]} own · {d["forks"]} forks', CYAN)]
    for i, (num, label, sub, col) in enumerate(stats):
        cx = X + i * 190
        s.append(txt(cx, 390, num, fill=col, size=31, weight=600, font=SANS, ls="-1"))
        s.append(txt(cx, 410, label, fill="#c9cee4", size=10.5, weight=500, ls=".4"))
        s.append(txt(cx, 426, sub, fill=DIM, size=9.5))

    # sparkline
    weeks, vals, peak = spark_data(d)
    bx, by, pitch, bw, maxh = X, 506, 14, 8, 34
    s.append(txt(X, 462, f"commit pulse · per week · peak {peak}", fill=MUTED, size=9.5))
    s.append(txt(1156, 462, f"longest streak {d['longest']}d", fill=DIM, size=9.5, anchor="end"))
    for i, v in enumerate(vals):
        h = 2 + math.sqrt(v / peak) * maxh if peak else 2
        col = ("#272d4d" if v == 0 else
               "#3b3a72" if v < peak * .25 else
               "#5b4a9e" if v < peak * .5 else
               "#8a6ce0" if v < peak * .78 else MINT)
        s.append(f'<rect class="bar" x="{bx+i*pitch}" y="{by-h:.1f}" width="{bw}" '
                 f'height="{h:.1f}" rx="2" fill="{col}" style="animation-delay:{i*11}ms">'
                 f'<title>{weeks[i][0]}: {v} contributions</title></rect>')
    s.append(f'<line x1="{X}" y1="{by+4}" x2="1140" y2="{by+4}" stroke="{LINE}"/>')

    # bottom links + now
    s.append(f'<line x1="{X}" y1="540" x2="1156" y2="540" stroke="{LINE}"/>')
    s.append(txt(X, 568, "$ git remote -v", fill=DIM, size=10))
    links = [("origin", "github.com/" + USER, CYAN),
             ("web", d["site"], VIOLET),
             ("mail", "hasnaat.hussain.2@gmail.com", MINT)]
    y = 590
    for k, v, c in links:
        s.append(txt(X, y, k, fill=c, size=10.5, weight=500))
        s.append(txt(X + 62, y, v, fill="#a8b0ca", size=10.5))
        y += 18
    s.append(txt(X, 646, "$ ", fill=MINT, size=10.5))
    s.append(f'<rect x="{X+18}" y="636" width="6" height="11" fill="{MINT}" class="caret" opacity=".85"/>')

    s.append(txt(790, 568, "// now", fill=MUTED, size=10, ls="2"))
    now = [
        ("shipping", "productionos — guardrails for coding agents", VIOLET),
        ("reviewing", "grouping-set spill coverage in DataFusion", CYAN),
        ("reading", "trace spans, one execution path at a time", MINT),
    ]
    y = 592
    for k, v, c in now:
        s.append(f'<circle cx="794" cy="{y-3.5:.1f}" r="2.2" fill="{c}"/>')
        s.append(txt(804, y, v, fill="#aeb5cd", size=10.5))
        y += 20
    s.append('</svg>')
    return "".join(s)


# ── link pills ───────────────────────────────────────────────────────────────
ICONS = {
    "globe": ('<circle cx="12" cy="12" r="8.2"/><ellipse cx="12" cy="12" rx="3.6" ry="8.2"/>'
              '<path d="M4 12h16M5.3 7.2h13.4M5.3 16.8h13.4"/>'),
    "github": ('<path d="M12 .297c-6.63 0-12 5.373-12 12 0 5.303 3.438 9.8 8.205 11.385.6.113'
               '.82-.258.82-.577 0-.285-.01-1.04-.015-2.04-3.338.724-4.042-1.61-4.042-1.61'
               'C4.422 18.07 3.633 17.7 3.633 17.7c-1.087-.744.084-.729.084-.729 1.205.084 '
               '1.838 1.236 1.838 1.236 1.07 1.835 2.809 1.305 3.495.998.108-.776.417-1.305.'
               '76-1.605-2.665-.3-5.466-1.332-5.466-5.93 0-1.31.465-2.38 1.235-3.22-.135-.303'
               '-.54-1.523.105-3.176 0 0 1.005-.322 3.3 1.23.96-.267 1.98-.399 3-.405 1.02.'
               '006 2.04.138 3 .405 2.28-1.552 3.285-1.23 3.285-1.23.645 1.653.24 2.873.12 '
               '3.176.765.84 1.23 1.91 1.23 3.22 0 4.61-2.805 5.625-5.475 5.92.42.36.81 '
               '1.096.81 2.22 0 1.606-.015 2.896-.015 3.286 0 .315.21.69.825.57C20.565 '
               '22.092 24 17.592 24 12.297c0-6.627-5.373-12-12-12"/>'),
    "linkedin": ('<path d="M20.447 20.452h-3.554v-5.569c0-1.328-.027-3.037-1.852-3.037'
                 '-1.853 0-2.136 1.445-2.136 2.939v5.667H9.351V9h3.414v1.561h.046c.477-.9 '
                 '1.637-1.85 3.37-1.85 3.601 0 4.267 2.37 4.267 5.455v6.286zM5.337 7.433c'
                 '-1.144 0-2.063-.926-2.063-2.065 0-1.138.92-2.063 2.063-2.063 1.14 0 '
                 '2.064.925 2.064 2.063 0 1.139-.925 2.065-2.064 2.065zm1.782 13.019H3.555V9'
                 'h3.564v11.452zM22.225 0H1.771C.792 0 0 .774 0 1.729v20.542C0 23.227.792 '
                 '24 1.771 24h20.451C23.2 24 24 23.227 24 22.271V1.729C24 .774 23.2 0 22.222 '
                 '0h.003z"/>'),
    "mail": '<rect x="3.4" y="5.6" width="17.2" height="12.8" rx="2.4"/><path d="M4.4 7.2 12 13l7.6-5.8"/>',
}


def render_pill(label, icon, accent, out):
    W, H = 152, 40
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
         f'viewBox="0 0 {W} {H}" role="img" aria-label="{esc(label)}">',
         "<defs>" + lg("pill", [(0, "#11152a"), (1, "#0b0f1e")])
         + lg("edge", [(0, accent, ".55"), (1, "#2c3552", ".55")], 0, 0, 1, 1)
         + f'<filter id="g"><feGaussianBlur stdDeviation="2.2" result="b"/>'
           f'<feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>'
         + "</defs>",
         f'<rect x=".5" y=".5" width="{W-1}" height="{H-1}" rx="20" fill="url(#pill)"/>',
         f'<rect x=".5" y=".5" width="{W-1}" height="{H-1}" rx="20" fill="none" stroke="url(#edge)"/>',
         f'<circle cx="23" cy="20" r="12" fill="{accent}" opacity=".10"/>',
         f'<g transform="translate(15.5 12.5) scale(.72)" fill="none" stroke="{accent}" '
         f'stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" filter="url(#g)">',
         ICONS[icon], "</g>",
         txt(42, 24.5, label.upper(), fill="#d5d9ec", size=10.5, weight=600, ls="1.5"),
         txt(134, 24.5, "↗", fill=accent, size=11, weight=500),
         "</svg>"]
    (ASSETS / "links").mkdir(parents=True, exist_ok=True)
    (ASSETS / "links" / out).write_text("".join(s))


# ── snake frame ──────────────────────────────────────────────────────────────
SNAKE_EMPTY = "#101527"
SNAKE_STOPS = ["#101527", "#282454", "#463184", "#6d4dba", "#a07ff0"]


def render_snake(raw: str, d):
    W, H = 1200, 356
    body = raw.split("<svg", 1)[1]
    props = re.match(r'([^>]*)>(.*)</svg>\s*$', body, re.S)
    attrs, inner = props.group(1), props.group(2)
    vb = re.search(r'viewBox="([^"]+)"', attrs).group(1)
    sw = re.search(r'width="([\d.]+)"', attrs).group(1)
    sh = re.search(r'height="([\d.]+)"', attrs).group(1)
    vx, vy = (float(v) for v in vb.split()[:2])

    # recolour snk's own palette so the snake sits inside our aurora world
    inner = re.sub(r'--cs:[^;}]+', f'--cs:{MINT}', inner)
    inner = re.sub(r'--ce:[^;}]+', f'--ce:{SNAKE_EMPTY}', inner)
    inner = re.sub(r'--cb:[^;}]+', '--cb:#00000000', inner)
    for i, c in enumerate(SNAKE_STOPS):
        inner = re.sub(rf'--c{i}:[^;}}]+', f'--c{i}:{c}', inner)

    weeks = d["weeks"][-53:]
    ncols = len(weeks)
    pitch, cell = 16, 12
    gw = ncols * pitch - 4
    gx = (W - gw) / 2
    gy = 158
    nest_x = gx - 2 - vx
    nest_y = gy - 2 - vy

    s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
         f'viewBox="0 0 {W} {H}" role="img" aria-labelledby="st sd">',
         '<title id="st">A year of commits, eaten by a snake</title>',
         f'<desc id="sd">{d["contribs"]:,} GitHub contributions in the last year, '
         f'drawn as a contribution grid with an animated snake. Longest streak '
         f'{d["longest"]} days, current streak {d["current"]} days.</desc>',
         "<style>",
         ".s{filter:drop-shadow(0 0 3px rgba(142,240,200,.45))}",
         ".s.s0{fill:#effff9}.s.s1{fill:#8ef0c8}.s.s2{fill:#56c9b2;opacity:.92}"
         ".s.s3{fill:#369a94;opacity:.78}",
         ".c{shape-rendering:geometricPrecision}",
         "@media (prefers-reduced-motion: reduce){.s{animation:none!important}}",
         "</style>",
         defs_common(W, H)]
    s.append(frame(W, H))
    # title bar
    s.append(f'<path d="M20 .5h1160a20 20 0 0 1 20 20v23.5H.5V20.5a20 20 0 0 1 20-20z" fill="#0e1222"/>')
    s.append(f'<rect x="1" y="44" width="1198" height="1" fill="{LINE}"/>')
    for cx, c in ((24, "#ff7b8a"), (44, "#ffd18a"), (64, "#7ee0b8")):
        s.append(f'<circle cx="{cx}" cy="22" r="5" fill="{c}" opacity=".9"/>')
    s.append(txt(84, 27, f"~/{USER.lower()}/contributions", fill="#c6cce6", size=11.5, weight=500))
    s.append(txt(1180, 27, "a snake ate my commits", fill=DIM, size=10.5, anchor="end"))
    s.append(f'<ellipse cx="600" cy="190" rx="420" ry="150" fill="url(#violetBlob)" opacity=".18" filter="url(#blur60)"/>')
    s.append(f'<ellipse cx="{gx+gw*.7:.0f}" cy="250" rx="260" ry="90" fill="url(#mintBlob)" opacity=".12" filter="url(#blur60)"/>')

    # header stats
    s.append(txt(gx, 100, f'{d["contribs"]:,}', fill=INK, size=32, weight=600, font=SANS, ls="-.8"))
    lx = gx + (len(f'{d["contribs"]:,}') * 18.5) + 12
    s.append(txt(lx, 100, "contributions in the last year", fill=INK2, size=12.5))
    s.append(txt(gx + gw, 100, f'longest streak {d["longest"]}d  ·  current {d["current"]}d',
                 fill=MUTED, size=11.5, anchor="end"))

    # month labels
    last = -9
    for i, (first, _) in enumerate(weeks):
        day = dt.date.fromisoformat(first)
        prev = dt.date.fromisoformat(weeks[i - 1][0]) if i else None
        if (prev is None or day.month != prev.month) and i - last >= 3:
            s.append(txt(gx + i * pitch, 140, day.strftime("%b"), fill=MUTED, size=10))
            last = i
    for row, name in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        s.append(txt(gx - 9, gy + row * pitch + 11, name, fill=DIM, size=9.5, anchor="end"))

    # snake
    s.append(f'<svg x="{nest_x:.1f}" y="{nest_y:.1f}" width="{sw}" height="{sh}" '
             f'viewBox="{vb}" overflow="visible">{inner}</svg>')

    # legend
    ly = H - 34
    s.append(txt(gx, ly, f'{d["first_day"]}  →  {d["last_day"]}', fill=MUTED, size=10))
    more_w = 26
    x = gx + gw - more_w - 8 - len(SNAKE_STOPS) * 15
    for k, c in enumerate(SNAKE_STOPS):
        s.append(f'<rect x="{x + k*15}" y="{ly-9}" width="11" height="11" rx="2.5" fill="{c}"/>')
    s.append(txt(x - 8, ly, "less", fill=MUTED, size=10, anchor="end"))
    s.append(txt(gx + gw, ly, "more", fill=MUTED, size=10, anchor="end"))
    s.append('</svg>')
    return "".join(s)


# ── README ───────────────────────────────────────────────────────────────────
def render_readme(d):
    rows = []
    for repo, num, desc in MERGED:
        if num.startswith("#"):
            link = f"https://github.com/{repo}/pull/{num[1:]}"
            rows.append(f"| [{repo}](https://github.com/{repo}) | [`{num}`]({link}) | {desc} |")
        else:
            link = f"https://github.com/{repo}/pulls?q=is%3Apr+author%3A{USER}+is%3Amerged"
            rows.append(f"| [{repo}](https://github.com/{repo}) | [{num}]({link}) | {desc} |")
    merged_rows = "\n".join(rows)
    open_rows = "\n".join(
        f"| [{repo}](https://github.com/{repo}) | [`{num}`](https://github.com/{repo}/pull/{num.lstrip('#')}) | {desc} |"
        for repo, num, desc in OPEN)

    return f"""<div align="center">

<picture>
  <source media="(max-width: 700px)" srcset="./assets/hero-mobile.svg" />
  <img src="./assets/hero.svg" width="100%" alt="Hasnaat Hussain — AI/ML engineer building agent infrastructure, drawn as an aurora-night constellation" />
</picture>

<p>
  <a href="https://hasnaat.vercel.app"><img src="./assets/links/portfolio.svg" height="38" alt="Portfolio" /></a>
  <a href="https://www.linkedin.com/in/hasnaathussain"><img src="./assets/links/linkedin.svg" height="38" alt="LinkedIn" /></a>
  <a href="https://github.com/{USER}?tab=repositories"><img src="./assets/links/projects.svg" height="38" alt="Repositories" /></a>
  <a href="mailto:hasnaat.hussain.2@gmail.com"><img src="./assets/links/email.svg" height="38" alt="Email" /></a>
</p>

<img src="./assets/neofetch.svg" width="100%" alt="Terminal profile: Hasnaat Hussain, AI/ML engineer in Islamabad. {d['contribs']:,} contributions this year, {d['merged']} merged upstream pull requests, {d['open']} open, {d['repos']} public repositories. The stats animate beside a live ASCII portrait." />

</div>

<br />

I build and debug the layer underneath AI products: agent tooling, model integrations, and the execution paths they quietly depend on. My work starts with a reproducible failure and ends with a focused fix, a test, and one less sharp edge for the next person.

## what i'm doing

- **Agent infrastructure** — building [productionos](https://github.com/{USER}/productionos), evidence-driven guardrails for AI coding agents.
- **Upstream fixes** — {d['merged']} merged pull requests across featrs, Pydantic AI, MLflow, DataFusion, Ultralytics, Plotly.js, SQLGlot, dprint, Foundry and 1MCP.
- **Data correctness** — making [featrs](https://github.com/featrs/featrs) fail closed on the messy edges: preprocessing, imputers, time series, feature selection.

## merged upstream

| Project | Pull request | What changed |
| --- | --- | --- |
{merged_rows}

<details>
<summary><b>{d['open']} open upstream pull requests</b> · in review right now</summary>

| Project | Pull request | What it does |
| --- | --- | --- |
{open_rows}

</details>

## selected work

| Project | Why it exists |
| --- | --- |
| [productionos](https://github.com/{USER}/productionos) | Evidence-driven production engineering for AI coding agents. |
| [nn_inference](https://github.com/{USER}/nn_inference) | C++17 ONNX CPU runtime with SIMD GEMM and activation memory planning. |
| [OmniChat Showcase](https://github.com/{USER}/OmniChat-Showcase) | A CPU-first multimodal RAG assistant, documented as a sanitized case study. |
| [change-order-extractor](https://github.com/{USER}/change-order-extractor) | PDF and text extraction with source evidence, confidence scores and review decisions. |

<br />

<div align="center">

<img src="./assets/snake.svg" width="100%" alt="An aurora-lit contribution grid for the last year, with a mint snake eating the cells. {d['contribs']:,} contributions, longest streak {d['longest']} days." />

<sub>
  reproduce the failure · understand the system · leave a regression test
</sub>

<br /><br />

<sub>aurora theme · {d['contribs']:,} commit-shaped stars this year · built from live GitHub data · <a href="https://github.com/{USER}/{USER}">source</a></sub>

</div>

<!-- the quiet part: the snake is real, the aurora is not. -->
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--snake", help="path to a raw Platane/snk SVG")
    args = ap.parse_args()

    ASSETS.mkdir(exist_ok=True)
    d = load(args.offline)
    (ASSETS / "hero.svg").write_text(render_hero(d))
    (ASSETS / "hero-mobile.svg").write_text(render_hero_mobile(d))
    (ASSETS / "neofetch.svg").write_text(render_neofetch(d))
    render_pill("portfolio", "globe", VIOLET, "portfolio.svg")
    render_pill("linkedin", "linkedin", CYAN, "linkedin.svg")
    render_pill("repos", "github", ROSE, "projects.svg")
    render_pill("email", "mail", MINT, "email.svg")
    if args.snake:
        raw = pathlib.Path(args.snake).read_text()
        (ASSETS / "snake.svg").write_text(render_snake(raw, d))
    (ROOT / "README.md").write_text(render_readme(d))
    print(f"built profile for {d['name']} — {d['contribs']:,} contributions, "
          f"{d['merged']} merged, {d['open']} open")


if __name__ == "__main__":
    main()
