#!/usr/bin/env python3
"""Build Hasnaat's profile art from live GitHub data.

The visual language is a technical field-notes plate: warm paper, ink, a single
vermilion accent, old-style serif display type and monospaced specifications.
Everything is hand-drawn SVG — the masthead, the contribution plot, the operator
specimen, the register around Platane/snk's snake, and the printed link tags.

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

# ── the field-notes palette ──────────────────────────────────────────────────
PAPER = "#f0e9d8"
PAPER2 = "#e6ddc7"
INK = "#17160f"
INK2 = "#3a372b"
MUTED = "#6b6451"
DIM = "#8f876f"
RULE = "#c8bda3"
RULE2 = "#b2a78c"
RED = "#c4401f"
RED_DEEP = "#8a2c12"

SERIF = ("'Iowan Old Style','Palatino Linotype',Palatino,'Book Antiqua',"
         "Georgia,'Times New Roman',serif")
MONO = ("ui-monospace,SFMono-Regular,'SF Mono','Cascadia Mono',Menlo,Consolas,"
        "'Liberation Mono',monospace")
SANS = "'Helvetica Neue',Helvetica,Arial,sans-serif"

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
    ("featrs/featrs", "#532", "fix(scalers): keep AutoScaler strategy stable at large magnitudes"),
    ("featrs/featrs", "#490", "fix(imputer): validate AutoImputer thresholds at fit"),
    ("pandas-dev/pandas", "#66209", "BUG: resampling with CustomBusinessDay and closed='right'"),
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


def rule(x1, y, x2, color=RULE, width=1, opacity=None):
    o = f' opacity="{opacity}"' if opacity is not None else ""
    return (f'<line x1="{x1}" y1="{y}" x2="{x2}" y2="{y}" stroke="{color}" '
            f'stroke-width="{width}"{o}/>')


def vrule(x, y1, y2, color=RULE, width=1):
    return (f'<line x1="{x}" y1="{y1}" x2="{x}" y2="{y2}" stroke="{color}" '
            f'stroke-width="{width}"/>')


def leader(x1, x2, y, color=DIM):
    """A dotted specification leader."""
    return (f'<line x1="{x1:.1f}" y1="{y}" x2="{x2:.1f}" y2="{y}" stroke="{color}" '
            f'stroke-width="1.2" stroke-dasharray="1 3.4" stroke-linecap="round" opacity=".8"/>')


def plate(w, h):
    """A printed page: paper ground, faint dot grain, frame, registration ticks."""
    out = [f'<rect width="{w}" height="{h}" fill="{PAPER}"/>',
           f'<defs><pattern id="grain" width="22" height="22" patternUnits="userSpaceOnUse">'
           f'<circle cx="1" cy="1" r=".55" fill="{INK}" opacity=".055"/></pattern></defs>',
           f'<rect width="{w}" height="{h}" fill="url(#grain)"/>',
           f'<rect x="10.5" y="10.5" width="{w-21}" height="{h-21}" fill="none" '
           f'stroke="{INK}" stroke-width="1"/>']
    ticks = [(2, 8, 2, 2, 8, 2), (w - 8, 2, w - 2, 2, w - 2, 8),
             (2, h - 8, 2, h - 2, 8, h - 2), (w - 8, h - 2, w - 2, h - 2, w - 2, h - 8)]
    for x1, y1, x2, y2, x3, y3 in ticks:
        out.append(f'<path d="M{x1} {y1}L{x2} {y2}L{x3} {y3}" fill="none" '
                   f'stroke="{RULE2}" stroke-width="1"/>')
    return "".join(out)


def masthead(w, d, plate_no, *, right_extra=""):
    """The shared top rule of every plate."""
    right = f"PLATE {plate_no} / 03"
    if right_extra:
        right += "  ·  " + right_extra
    return (txt(32, 42, "HASNAAT HUSSAIN — FIELD NOTES", fill=INK, size=8.6,
                weight=600, ls=2.2)
            + txt(w - 32, 42, right, fill=MUTED, size=8.6, ls=1.8, anchor="end")
            + rule(32, 53, w - 32, INK, 1))


def smooth_path(pts):
    """Catmull-Rom through points, emitted as cubic beziers."""
    if len(pts) < 2:
        return ""
    d = f"M{pts[0][0]:.1f} {pts[0][1]:.1f}"
    for i in range(len(pts) - 1):
        p0 = pts[i - 1] if i else pts[i]
        p1, p2 = pts[i], pts[i + 1]
        p3 = pts[i + 2] if i + 2 < len(pts) else p2
        c1x, c1y = p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6
        c2x, c2y = p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6
        d += (f" C{c1x:.1f} {c1y:.1f} {c2x:.1f} {c2y:.1f} "
              f"{p2[0]:.1f} {p2[1]:.1f}")
    return d


def series(vals, x0, y0, w, h):
    """Weekly values to plot coordinates, square-root ordinate."""
    n = len(vals)
    peak = max(vals) if vals else 1
    base = y0 + h
    xs = [x0 + 4 + i * (w - 8) / max(n - 1, 1) for i in range(n)]
    ys = [base - 2 - (math.sqrt(v / peak) if peak else 0) * (h - 10) for v in vals]
    return xs, ys, peak, base


def barcode(x, y, w, h, seed=11):
    """A small printed barcode; pure decoration, like a form number."""
    rnd = random.Random(seed)
    out = []
    cursor = 0
    while cursor < w - 2:
        bw = rnd.choice((1, 1, 1, 2, 2, 3))
        gap = rnd.choice((1, 2, 2, 3))
        out.append(f'<rect x="{x + cursor}" y="{y}" width="{bw}" height="{h}" fill="{INK}"/>')
        cursor += bw + gap
    return "".join(out)


def local_time(now=None):
    now = now or dt.datetime.now(dt.timezone.utc)
    return now.astimezone(dt.timezone(dt.timedelta(hours=5)))


def month_ticks(weeks, xs, y, *, top=0, xmax=None, size=8.5, min_gap=26):
    """Print month rules and labels beneath a plot, clamped to the frame."""
    out = []
    last_x = -999
    prev = None
    for i, (first, _) in enumerate(weeks):
        day = dt.date.fromisoformat(first)
        if prev is None or day.month != prev:
            if xs[i] - last_x >= min_gap:
                out.append(f'<line x1="{xs[i]:.1f}" y1="{top}" x2="{xs[i]:.1f}" '
                           f'y2="{y}" stroke="{RULE}" stroke-width=".8" opacity=".55"/>')
                lx, anchor = xs[i] + 3, "start"
                if xmax and xs[i] > xmax - 28:
                    lx, anchor = xs[i] - 2, "end"
                out.append(txt(lx, y + 12, day.strftime("%b").upper(),
                               fill=MUTED, size=size, ls="1.1", anchor=anchor))
                last_x = xs[i]
        prev = day.month
    return "".join(out)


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


def spark_data(d):
    weeks = d["weeks"][-53:]
    vals = [v for _, v in weeks]
    return weeks, vals, max(vals) if vals else 1


# ── hero ─────────────────────────────────────────────────────────────────────
def render_hero(d):
    W, H = 1200, 456
    weeks, vals, _ = spark_data(d)
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
         f'viewBox="0 0 {W} {H}" role="img" aria-labelledby="ht hd">',
         '<title id="ht">Hasnaat Hussain — field notes</title>',
         f'<desc id="hd">A printed field-notes masthead for Hasnaat Hussain, AI/ML '
         f'engineer in Islamabad. {d["contribs"]:,} contributions in the last year, '
         f'{d["merged"]} merged upstream pull requests. The year is drawn as a '
         f'square-root contribution plot.</desc>',
         "<style>",
         "@keyframes pulse{0%,100%{opacity:1}50%{opacity:.3}}",
         "@keyframes fade{from{opacity:0}to{opacity:1}}",
         ".live{animation:pulse 3.4s ease-in-out infinite}",
         ".rise{animation:fade 1.1s ease-out both}",
         "@media (prefers-reduced-motion: reduce){*{animation:none!important}}",
         "</style>",
         plate(W, H),
         masthead(W, d, "01")]
    s.append(f'<g class="rise">')
    s.append(txt(32, 88, "01 — OPERATOR", fill=RED, size=8.6, weight=600, ls=2.2))
    s.append(txt(29, 178, "Hasnaat", fill=INK, size=85, weight=400, font=SERIF, ls="-2.6"))
    s.append(txt(29, 258, "Hussain", fill=INK, size=85, weight=400, font=SERIF, ls="-2.6"))
    s.append(rule(32, 280, 470, INK))
    s.append(txt(32, 312, "Agent infrastructure, reliable LLM", fill=INK2, size=20,
                 font=SERIF, extra='font-style="italic"'))
    s.append(txt(32, 336, "integrations, and the data paths", fill=INK2, size=20,
                 font=SERIF, extra='font-style="italic"'))
    s.append(txt(32, 360, "underneath them.", fill=INK2, size=20,
                 font=SERIF, extra='font-style="italic"'))
    s.append(txt(32, 396, "01  PRACTICE     02  UPSTREAM     03  SELECTED WORK",
                 fill=DIM, size=8.2, ls=1.4))
    s.append('</g>')

    # ── the year as a plot ──────────────────────────────────────────────────
    px, py, pw, ph = 536, 98, 632, 176
    xs, ys, peak, base = series(vals, px, py, pw, ph)
    pts = list(zip(xs, ys))
    line = smooth_path(pts)
    area = line + f" L{xs[-1]:.1f} {base:.1f} L{xs[0]:.1f} {base:.1f} Z"
    s.append(txt(536, 88, "FIG. 01 — CONTRIBUTIONS / 53 WEEKS", fill=INK,
                 size=8.6, weight=600, ls=1.7))
    s.append(txt(1168, 88, "ORDINATE √", fill=MUTED, size=8, ls=1.2, anchor="end"))
    s.append(f'<rect x="{px}" y="{py}" width="{pw}" height="{ph}" fill="none" '
             f'stroke="{RULE2}" stroke-width="1"/>')
    for frac in (.25, .5, .75):
        gy = py + ph * frac
        s.append(f'<line x1="{px}" y1="{gy:.1f}" x2="{px+pw}" y2="{gy:.1f}" '
                 f'stroke="{RULE}" stroke-width=".8" opacity=".7"/>')
    for i in range(1, len(weeks)):
        cur = dt.date.fromisoformat(weeks[i][0])
        prev = dt.date.fromisoformat(weeks[i - 1][0])
        if cur.month != prev.month:
            s.append(f'<line x1="{xs[i]:.1f}" y1="{py}" x2="{xs[i]:.1f}" y2="{py+ph}" '
                     f'stroke="{RULE}" stroke-width=".8" opacity=".55"/>')
    s.append(f'<path d="{area}" fill="{RED}" opacity=".08"/>')
    s.append(f'<path d="{line}" fill="none" stroke="{RED}" stroke-width="2.1" '
             f'stroke-linejoin="round" stroke-linecap="round"/>')
    for i, (x, y) in enumerate(zip(xs, ys)):
        if i % 2 == 0:
            s.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="1.5" fill="{RED}" opacity=".55"/>')
    s.append(f'<line x1="{px}" y1="{base:.1f}" x2="{px+pw}" y2="{base:.1f}" '
             f'stroke="{INK}" stroke-width="1"/>')
    s.append(month_ticks(weeks, xs, int(base), top=py, xmax=px+pw, size=8.2, min_gap=30))

    # annotate the peak week
    peak_i = vals.index(peak)
    lx, ly = xs[peak_i], ys[peak_i]
    label = f"PEAK {peak}"
    if lx > px + pw - 110:
        anchor, tx = "end", lx - 8
    else:
        anchor, tx = "start", lx + 8
    s.append(f'<line x1="{lx:.1f}" y1="{ly:.1f}" x2="{lx:.1f}" y2="{ly-16:.1f}" '
             f'stroke="{RED}" stroke-width=".9"/>')
    s.append(f'<circle cx="{lx:.1f}" cy="{ly:.1f}" r="3.2" fill="{RED}"/>')
    s.append(txt(tx, ly - 20, label, fill=RED, size=8.2, weight=600, ls=1.1,
                 anchor=anchor))
    s.append(txt(tx, ly - 9, dt.date.fromisoformat(weeks[peak_i][0]).strftime("%d %b").upper(),
                 fill=MUTED, size=7.6, anchor=anchor, ls=".8"))

    # live point
    s.append(f'<circle cx="{xs[-1]:.1f}" cy="{ys[-1]:.1f}" r="7" fill="none" '
             f'stroke="{RED}" stroke-width="1" class="live" opacity=".5"/>')
    s.append(f'<circle cx="{xs[-1]:.1f}" cy="{ys[-1]:.1f}" r="2.6" fill="{RED}"/>')

    # ── stats under the plot ────────────────────────────────────────────────
    stats = [(f'{d["contribs"]:,}', "CONTRIBUTIONS / YR"),
             (str(d["merged"]), "UPSTREAM MERGES"),
             (str(d["repos"]), "PUBLIC REPOS")]
    for i, (num, label) in enumerate(stats):
        x = 536 + i * 211
        if i:
            s.append(vrule(x - 26, 312, 366, RULE))
        s.append(txt(x, 344, num, fill=INK, size=31, weight=400, font=SERIF, ls="-0.8"))
        s.append(txt(x, 362, label, fill=MUTED, size=8, ls=1.5))
    s.append(txt(536, 396, f"LIVE — GITHUB GRAPHQL  ·  SYNCED {d['synced'].upper()}  ·  "
                            f"LONGEST STREAK {d['longest']}D",
                 fill=DIM, size=8, ls="1"))

    # ── title block ─────────────────────────────────────────────────────────
    s.append(rule(10, 410, 1190, INK))
    for x in (350, 620, 890):
        s.append(vrule(x, 410, 445, INK))
    cells = [("LOCATION", "ISLAMABAD, PK — 33.6844 N, 73.0479 E"),
             ("SHEET", "01 OF 03"),
             ("REVISION", dt.datetime.strptime(d["synced"], "%d %b %Y").strftime("%Y.%m.%d")),
             ("SOURCE", "LIVE GITHUB DATA")]
    xs_cells = (10, 350, 620, 890)
    for (label, value), x in zip(cells, xs_cells):
        s.append(txt(x + 16, 424, label, fill=DIM, size=7.2, ls=1.6))
        s.append(txt(x + 16, 439, value, fill=INK, size=9.2, weight=500))
    s.append('</svg>')
    return "".join(s)


# ── mobile hero ──────────────────────────────────────────────────────────────
def render_hero_mobile(d):
    W, H = 640, 690
    weeks, vals, _ = spark_data(d)
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
         f'viewBox="0 0 {W} {H}" role="img" aria-labelledby="hmt hmd">',
         '<title id="hmt">Hasnaat Hussain — field notes</title>',
         f'<desc id="hmd">A portrait field-notes plate. {d["contribs"]:,} contributions, '
         f'{d["merged"]} merged upstream pull requests, {d["repos"]} public repositories.</desc>',
         "<style>",
         "@keyframes pulse{0%,100%{opacity:1}50%{opacity:.3}}",
         "@keyframes fade{from{opacity:0}to{opacity:1}}",
         ".live{animation:pulse 3.4s ease-in-out infinite}",
         ".rise{animation:fade 1.1s ease-out both}",
         "@media (prefers-reduced-motion: reduce){*{animation:none!important}}",
         "</style>",
         plate(W, H),
         masthead(W, d, "01")]
    s.append('<g class="rise">')
    s.append(txt(32, 84, "01 — OPERATOR", fill=RED, size=8.6, weight=600, ls=2.2))
    s.append(txt(30, 154, "Hasnaat", fill=INK, size=64, weight=400, font=SERIF, ls="-2"))
    s.append(txt(30, 212, "Hussain", fill=INK, size=64, weight=400, font=SERIF, ls="-2"))
    s.append(rule(32, 232, 608, INK))
    s.append(txt(32, 262, "Agent infrastructure, reliable LLM", fill=INK2, size=17,
                 font=SERIF, extra='font-style="italic"'))
    s.append(txt(32, 284, "integrations, and the data paths", fill=INK2, size=17,
                 font=SERIF, extra='font-style="italic"'))
    s.append(txt(32, 306, "underneath them.", fill=INK2, size=17,
                 font=SERIF, extra='font-style="italic"'))
    s.append(txt(32, 336, "ISLAMABAD  ·  33.6844 N / 73.0479 E", fill=DIM,
                 size=8, ls=1.4))
    s.append('</g>')

    px, py, pw, ph = 32, 372, 576, 104
    xs, ys, peak, base = series(vals, px, py, pw, ph)
    line = smooth_path(list(zip(xs, ys)))
    area = line + f" L{xs[-1]:.1f} {base:.1f} L{xs[0]:.1f} {base:.1f} Z"
    s.append(txt(32, 362, "FIG. 01 — CONTRIBUTIONS / 53 WEEKS", fill=INK,
                 size=8.2, weight=600, ls=1.5))
    s.append(txt(608, 362, "√ SCALE", fill=MUTED, size=7.6, anchor="end", ls=1))
    s.append(f'<rect x="{px}" y="{py}" width="{pw}" height="{ph}" fill="none" '
             f'stroke="{RULE2}"/>')
    s.append(f'<path d="{area}" fill="{RED}" opacity=".08"/>')
    s.append(f'<path d="{line}" fill="none" stroke="{RED}" stroke-width="1.9" '
             f'stroke-linejoin="round"/>')
    s.append(f'<line x1="{px}" y1="{base:.1f}" x2="{px+pw}" y2="{base:.1f}" '
             f'stroke="{INK}"/>')
    s.append(month_ticks(weeks, xs, int(base), top=py, xmax=px+pw, size=7.4, min_gap=62))
    s.append(f'<circle cx="{xs[-1]:.1f}" cy="{ys[-1]:.1f}" r="2.4" fill="{RED}"/>')

    stats = [(f'{d["contribs"]:,}', "CONTRIBUTIONS"),
             (str(d["merged"]), "MERGED"),
             (str(d["repos"]), "REPOS")]
    for i, (num, label) in enumerate(stats):
        x = 32 + i * 194
        if i:
            s.append(vrule(x - 20, 512, 556, RULE))
        s.append(txt(x, 540, num, fill=INK, size=26, weight=400, font=SERIF, ls="-.6"))
        s.append(txt(x, 556, label, fill=MUTED, size=7.8, ls=1.4))
    s.append(txt(32, 580, f"SYNCED {d['synced'].upper()}  ·  LONGEST {d['longest']}D",
                 fill=DIM, size=7.8, ls="1"))

    s.append(rule(10, 596, 630, INK))
    s.append(vrule(320, 596, 680, INK))
    s.append(rule(10, 638, 630, INK))
    cells = [("LOCATION", "ISLAMABAD, PK"), ("SHEET", "01 OF 03"),
             ("REVISION", dt.datetime.strptime(d["synced"], "%d %b %Y").strftime("%Y.%m.%d")),
             ("SOURCE", "LIVE GITHUB DATA")]
    for i, (label, value) in enumerate(cells):
        x = 26 + (i % 2) * 310
        y = 614 if i < 2 else 656
        s.append(txt(x, y, label, fill=DIM, size=7, ls=1.5))
        s.append(txt(x, y + 14, value, fill=INK, size=8.8, weight=500))
    s.append('</svg>')
    return "".join(s)


# ── operator specimen ────────────────────────────────────────────────────────
def render_neofetch(d):
    W, H = 1200, 684
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
         f'viewBox="0 0 {W} {H}" role="img" aria-labelledby="nt nd">',
         '<title id="nt">Hasnaat Hussain — operator specimen</title>',
         f'<desc id="nd">A printed specimen sheet: an ASCII portrait of Hasnaat '
         f'Hussain beside monospaced specifications. {d["contribs"]:,} contributions, '
         f'{d["merged"]} merged upstream pull requests, {d["open"]} in review, '
         f'{d["repos"]} public repositories.</desc>',
         "<style>",
         "@keyframes grow{from{transform:scaleY(0)}to{transform:scaleY(1)}}",
         "@keyframes blink{0%,48%{opacity:1}49%,100%{opacity:0}}",
         "@keyframes pulse{0%,100%{opacity:1}50%{opacity:.35}}",
         ".bar{transform-box:fill-box;transform-origin:center bottom;"
         "animation:grow .7s cubic-bezier(.2,.75,.2,1) both}",
         ".caret{animation:blink 1.1s steps(1) infinite}",
         ".live{animation:pulse 3.4s ease-in-out infinite}",
         "@media (prefers-reduced-motion: reduce){*{animation:none!important}}",
         "</style>",
         plate(W, H),
         masthead(W, d, "02")]
    s.append(txt(32, 84, "FIG. 02 — OPERATOR", fill=RED, size=8.6, weight=600, ls=2))

    # portrait as a printed figure
    s.append(f'<rect x="29.5" y="96.5" width="286" height="250" fill="none" '
             f'stroke="{RULE}"/>')
    s.append(f'<rect x="26" y="90" width="5" height="5" fill="{RED}"/>')
    for i, row in enumerate(ASCII_ROWS):
        y = 108 + i * 11.7
        s.append(f'<text x="36" y="{y:.1f}" font-family="{MONO}" font-size="10.4" '
                 f'fill="{INK}" xml:space="preserve">{esc(row)}</text>')
    s.append(txt(32, 362, "RENDERED FROM AVATAR  /  44 × 21  /  10.4 PX MONO",
                 fill=DIM, size=7.8, ls=1.2))

    # inks legend — a small print-nerd detail
    s.append(rule(32, 386, 316, RULE))
    s.append(txt(32, 404, "INKS", fill=MUTED, size=8.2, ls=1.8, weight=600))
    inks = [("INK 100", INK, False), ("VERMILION 032", RED, False), ("PAPER", PAPER, True)]
    for i, (label, color, outline) in enumerate(inks):
        x = 32 + i * 96
        stroke = f'stroke="{INK}" stroke-width="1"' if outline else ""
        s.append(f'<rect x="{x}" y="414" width="9" height="9" fill="{color}" {stroke}/>')
        s.append(txt(x + 14, 422, label, fill=MUTED, size=7.6, ls=".5"))

    s.append(rule(32, 446, 316, RULE))
    s.append(txt(32, 482, "The details are", fill=INK2, size=20, font=SERIF,
                 extra='font-style="italic"'))
    s.append(txt(32, 506, "the design.", fill=INK2, size=20, font=SERIF,
                 extra='font-style="italic"'))
    s.append(txt(32, 528, "— A NOTE TO SELF", fill=DIM, size=7.6, ls=1.4))
    s.append(txt(32, 558, "33.6844° N  /  73.0479° E", fill=MUTED, size=8, ls=".8"))
    s.append(barcode(32, 578, 120, 22, seed=5))
    s.append(txt(32, 612, "H.H. — " + dt.datetime.strptime(d["synced"], "%d %b %Y").strftime("%Y.%m.%d"),
                 fill=DIM, size=7.2, ls="1"))

    # ── right: specifications ───────────────────────────────────────────────
    X, R = 400, 1168
    s.append(txt(X, 84, "OPERATOR / SPECIMEN", fill=RED, size=8.6, weight=600, ls=2))
    s.append(txt(X, 132, d["name"], fill=INK, size=47, weight=400, font=SERIF, ls="-1.2"))
    s.append(txt(X, 156, "AI/ML engineer — agent infrastructure · reliable LLM integrations",
                 fill=MUTED, size=10.6))
    s.append(rule(X, 174, R, INK))

    rows = [
        ("ROLE", "AI/ML engineer"),
        ("FOCUS", "agent tooling · reliable LLM integrations"),
        ("STACK", "Python · TypeScript · C++ · Rust · SQL"),
        ("TOOLS", "Pydantic AI · FastAPI · MCP · Next.js"),
        ("SHELL", "zsh · VS Code · uv · ruff"),
        ("BASE", f'{d["location"]} · UTC+5'),
    ]
    y = 205
    for label, value in rows:
        s.append(txt(X, y, label, fill=INK, size=8.4, weight=600, ls=1.8))
        vx = R - len(value) * 6.75
        lx = X + len(label) * 5.6 + 8
        s.append(leader(lx, vx - 10, y - 3))
        s.append(txt(R, y, value, fill=INK2, size=11, anchor="end"))
        y += 26
    s.append(rule(X, 356, R, INK))

    # signal
    s.append(txt(X, 380, "SIGNAL / 53 WEEKS", fill=RED, size=8.4, weight=600, ls=1.8))
    s.append(txt(R, 380, f"LONGEST {d['longest']}D  ·  CURRENT {d['current']}D",
                 fill=MUTED, size=8.2, anchor="end", ls="1"))
    weeks, vals, peak = spark_data(d)
    bx, by, pitch, bw, maxh = X, 448, 14.3, 8.6, 44
    for i, v in enumerate(vals):
        h = 2 + (math.sqrt(v / peak) if peak else 0) * maxh
        col = (PAPER2 if v == 0 else
               "#b9ae94" if v < peak * .25 else
               "#8f876f" if v < peak * .5 else
               "#4d4839" if v < peak * .78 else RED)
        s.append(f'<rect class="bar" x="{bx+i*pitch:.1f}" y="{by-h:.1f}" width="{bw}" '
                 f'height="{h:.1f}" fill="{col}" style="animation-delay:{i*11}ms">'
                 f'<title>{weeks[i][0]}: {v} contributions</title></rect>')
    s.append(f'<line x1="{X}" y1="{by+3}" x2="{R-8}" y2="{by+3}" stroke="{INK}"/>')
    s.append(txt(X, 470, f"PER WEEK  /  PEAK {peak}", fill=DIM, size=7.6, ls="1.2"))
    s.append(txt(R, 470, f"MEDIAN {sorted(vals)[len(vals)//2]}", fill=DIM, size=7.6,
                 anchor="end", ls="1.2"))

    # stats
    stats = [(f'{d["contribs"]:,}', "CONTRIBUTIONS", "THIS YEAR", INK),
             (str(d["merged"]), "MERGED", "10 PROJECTS", INK),
             (str(d["open"]), "IN REVIEW", "OPEN PRS", RED),
             (str(d["repos"]), "PUBLIC REPOS", f'{d["own"]} OWN · {d["forks"]} FORKS', INK)]
    for i, (num, label, sub, col) in enumerate(stats):
        x = X + i * 190
        if i:
            s.append(vrule(x - 24, 496, 552, RULE))
        s.append(txt(x, 522, num, fill=col, size=32, weight=400, font=SERIF, ls="-.8"))
        s.append(txt(x, 540, label, fill=INK, size=8, weight=600, ls=1.5))
        s.append(txt(x, 554, sub, fill=DIM, size=7.4, ls="1"))
    s.append(rule(X, 572, R, RULE))

    s.append(txt(X, 602, "CURRENTLY", fill=RED, size=8.2, weight=600, ls=1.8))
    s.append(txt(X + 82, 602, "agent tooling, tracing, and the data paths underneath.",
                 fill=INK2, size=13.5, font=SERIF, extra='font-style="italic"'))
    s.append(f'<rect x="{X + 82 + len("agent tooling, tracing, and the data paths underneath.") * 6.2:.1f}" '
             f'y="589" width="6" height="14" fill="{RED}" class="caret"/>')
    s.append(txt(X, 636, "ORIGIN", fill=DIM, size=7.6, ls=1.2))
    s.append(txt(X + 52, 636, "github.com/" + USER, fill=INK2, size=9.4))
    s.append(txt(X + 270, 636, "WEB", fill=DIM, size=7.6, ls=1.2))
    s.append(txt(X + 304, 636, d["site"], fill=INK2, size=9.4))
    s.append(txt(X + 500, 636, "MAIL", fill=DIM, size=7.6, ls=1.2))
    s.append(txt(X + 540, 636, "hasnaat.hussain.2@gmail.com", fill=INK2, size=9.4))
    s.append('</svg>')
    return "".join(s)


# ── printed link tags ────────────────────────────────────────────────────────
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


def render_pill(label, icon, index, out):
    W, H = 150, 36
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
         f'viewBox="0 0 {W} {H}" role="img" aria-label="{esc(label)}">',
         f'<rect width="{W}" height="{H}" fill="{PAPER}"/>',
         f'<rect x=".5" y=".5" width="{W-1}" height="{H-1}" fill="none" '
         f'stroke="{INK}" stroke-width="1"/>',
         txt(10, 22.5, index, fill=RED, size=8.4, weight=600, ls="1"),
         f'<g transform="translate(31 10.5) scale(.64)" fill="none" stroke="{INK}" '
         f'stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">',
         ICONS[icon], "</g>",
         txt(50, 22.5, label.upper(), fill=INK, size=8.8, weight=600, ls=1.3),
         txt(136, 22.5, "↗", fill=RED, size=10.5, weight=500),
         "</svg>"]
    (ASSETS / "links").mkdir(parents=True, exist_ok=True)
    (ASSETS / "links" / out).write_text("".join(s))


# ── contribution register ────────────────────────────────────────────────────
SNAKE_STOPS = ["#e3d8bf", "#e6bba6", "#d18f6f", "#b45a38", "#7e2a10"]
SNAKE_EMPTY = "#e3d8bf"


def render_snake(raw: str, d):
    W, H = 1200, 440
    body = raw.split("<svg", 1)[1]
    props = re.match(r'([^>]*)>(.*)</svg>\s*$', body, re.S)
    attrs, inner = props.group(1), props.group(2)
    vb = re.search(r'viewBox="([^"]+)"', attrs).group(1)
    sw = re.search(r'width="([\d.]+)"', attrs).group(1)
    sh = re.search(r'height="([\d.]+)"', attrs).group(1)
    vx, vy = (float(v) for v in vb.split()[:2])

    # recolour snk's palette: red-tinted register, ink snake with a red head
    inner = re.sub(r'--cs:[^;}]+', f'--cs:{RED}', inner)
    inner = re.sub(r'--ce:[^;}]+', f'--ce:{SNAKE_EMPTY}', inner)
    inner = re.sub(r'--cb:[^;}]+', '--cb:#00000000', inner)
    for i, c in enumerate(SNAKE_STOPS):
        inner = re.sub(rf'--c{i}:[^;}}]+', f'--c{i}:{c}', inner)

    weeks = d["weeks"][-53:]
    ncols = len(weeks)
    pitch, cell = 18, 14
    scale = pitch / 16
    gw = ncols * pitch - 4
    gx = (W - gw) / 2
    gy = 126

    s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
         f'viewBox="0 0 {W} {H}" role="img" aria-labelledby="st sd">',
         '<title id="st">Contribution register — a year eaten by a snake</title>',
         f'<desc id="sd">{d["contribs"]:,} GitHub contributions in the last year, '
         f'drawn as a printed register with an animated snake. Longest streak '
         f'{d["longest"]} days, current streak {d["current"]} days.</desc>',
         "<style>",
         ".s.s0{fill:" + RED + "}.s.s1{fill:" + INK + "}"
         ".s.s2{fill:" + INK + ";opacity:.82}.s.s3{fill:" + INK + ";opacity:.6}",
         ".c{shape-rendering:geometricPrecision}",
         ".u{display:none}",
         "@media (prefers-reduced-motion: reduce){.s{animation:none!important}}",
         "</style>",
         plate(W, H),
         masthead(W, d, "03")]

    peak_week, peak_val = max(d["weeks"][-53:], key=lambda w: w[1])
    s.append(txt(gx, 92, f'{d["contribs"]:,}', fill=INK, size=46, weight=400,
                 font=SERIF, ls="-1.4"))
    s.append(txt(gx + 138, 88, "CONTRIBUTIONS", fill=INK, size=8.4, weight=600, ls=1.8))
    s.append(txt(gx + 138, 100, "LAST 12 MONTHS", fill=DIM, size=7.6, ls=1.2))
    s.append(txt(gx + gw, 92, f"LONGEST {d['longest']}D  ·  CURRENT {d['current']}D",
                 fill=MUTED, size=8.4, anchor="end", ls="1"))

    # grid frame
    s.append(f'<rect x="{gx-7:.1f}" y="{gy-7}" width="{gw+14:.1f}" height="{7*pitch+6}" '
             f'fill="none" stroke="{RULE2}" stroke-width=".8"/>')
    last = -9
    for i, (first, _) in enumerate(weeks):
        day = dt.date.fromisoformat(first)
        prev = dt.date.fromisoformat(weeks[i - 1][0]) if i else None
        if (prev is None or day.month != prev.month) and i - last >= 3:
            s.append(txt(gx + i * pitch, 112, day.strftime("%b").upper(),
                         fill=MUTED, size=7.8, ls="1"))
            last = i
    for row, name in ((1, "MON"), (3, "WED"), (5, "FRI")):
        s.append(txt(gx - 11, gy + row * pitch + 12, name, fill=DIM, size=7.2,
                     anchor="end", ls=".8"))

    # the snake, aligned exactly to the register
    nest_x = gx - (2 - vx) * scale
    nest_y = gy - (2 - vy) * scale
    s.append(f'<svg x="{nest_x:.1f}" y="{nest_y:.1f}" '
             f'width="{float(sw) * scale:.1f}" height="{float(sh) * scale:.1f}" '
             f'viewBox="{vb}" overflow="visible">{inner}</svg>')

    # legend
    ly = 286
    s.append(txt(gx, ly, f'{d["first_day"]}  →  {d["last_day"]}', fill=MUTED, size=8.2, ls=".6"))
    x = gx + gw - 34 - (len(SNAKE_STOPS) * 15 - 5)
    for k, c in enumerate(SNAKE_STOPS):
        s.append(f'<rect x="{x + k*15}" y="{ly-9}" width="10" height="10" fill="{c}" '
                 f'stroke="{RULE2}" stroke-width=".5"/>')
    s.append(txt(x - 8, ly, "LESS", fill=MUTED, size=7.6, anchor="end", ls="1"))
    s.append(txt(gx + gw, ly, "MORE", fill=MUTED, size=7.6, anchor="end", ls="1"))

    s.append(rule(gx, 306, gx + gw, RULE))
    s.append(txt(gx, 328, "FIG. 03 — ONE CELL PER DAY. SNAKE: PLATANE/SNK. DATA: GITHUB GRAPHQL.",
                 fill=DIM, size=7.4, ls=".9"))
    s.append(txt(gx + gw, 328, f"PEAK WEEK {peak_val}", fill=DIM, size=7.4,
                 anchor="end", ls=".9"))

    # title block
    s.append(rule(10, 348, 1190, INK))
    for x in (370, 700, 990):
        s.append(vrule(x, 348, 429, INK))
    cells = [("RANGE", f'{d["first_day"]} → {d["last_day"]}'),
             ("TOTAL", f'{d["contribs"]:,} CONTRIBUTIONS'),
             ("PEAK WEEK", f'{peak_val} — WEEK OF {dt.date.fromisoformat(peak_week).strftime("%d %b %Y").upper()}'),
             ("OBSERVED", "GITHUB CONTRIBUTION CALENDAR")]
    xs_cells = (10, 370, 700, 990)
    for (label, value), x in zip(cells, xs_cells):
        s.append(txt(x + 16, 366, label, fill=DIM, size=7.2, ls=1.6))
        s.append(txt(x + 16, 386, value, fill=INK, size=8.8, weight=500))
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
  <img src="./assets/hero.svg" width="100%" alt="Field notes masthead: Hasnaat Hussain, AI/ML engineer, with the year's contributions drawn as a square-root plot." />
</picture>

<p>
  <a href="https://hasnaat.vercel.app"><img src="./assets/links/portfolio.svg" height="36" alt="Portfolio" /></a>
  <a href="https://www.linkedin.com/in/hasnaathussain"><img src="./assets/links/linkedin.svg" height="36" alt="LinkedIn" /></a>
  <a href="https://github.com/{USER}?tab=repositories"><img src="./assets/links/projects.svg" height="36" alt="Repositories" /></a>
  <a href="mailto:hasnaat.hussain.2@gmail.com"><img src="./assets/links/email.svg" height="36" alt="Email" /></a>
</p>

<img src="./assets/neofetch.svg" width="100%" alt="Operator specimen: an ASCII portrait and printed specifications. {d['contribs']:,} contributions, {d['merged']} merged upstream pull requests, {d['open']} open, {d['repos']} public repositories." />

</div>

<br />

I build and debug the layer underneath AI products: agent tooling, model integrations, and the execution paths they quietly depend on. My work starts with a reproducible failure and ends with a focused fix, a test, and one less sharp edge for the next person.

## 01 · practice

- **Agent infrastructure** — building [productionos](https://github.com/{USER}/productionos), evidence-driven guardrails for AI coding agents.
- **Upstream fixes** — {d['merged']} merged pull requests across featrs, Pydantic AI, MLflow, DataFusion, Ultralytics, Plotly.js, SQLGlot, dprint, Foundry and 1MCP.
- **Data correctness** — making [featrs](https://github.com/featrs/featrs) fail closed on the messy edges: preprocessing, imputers, time series, feature selection.

## 02 · merged upstream

| Project | Pull request | What changed |
| --- | --- | --- |
{merged_rows}

## 03 · in review

<details>
<summary><b>{d['open']} open upstream pull requests</b> · waiting on maintainers</summary>

| Project | Pull request | What it does |
| --- | --- | --- |
{open_rows}

</details>

## 04 · selected work

| Project | Why it exists |
| --- | --- |
| [productionos](https://github.com/{USER}/productionos) | Evidence-driven production engineering for AI coding agents. |
| [nn_inference](https://github.com/{USER}/nn_inference) | C++17 ONNX CPU runtime with SIMD GEMM and activation memory planning. |
| [OmniChat Showcase](https://github.com/{USER}/OmniChat-Showcase) | A CPU-first multimodal RAG assistant, documented as a sanitized case study. |
| [change-order-extractor](https://github.com/{USER}/change-order-extractor) | PDF and text extraction with source evidence, confidence scores and review decisions. |

<br />

<div align="center">

<img src="./assets/snake.svg" width="100%" alt="Contribution register: the last year drawn as a printed grid, with an ink snake and a vermilion head. {d['contribs']:,} contributions, longest streak {d['longest']} days." />

<sub>
  reproduce the failure · understand the system · leave a regression test
</sub>

<br /><br />

<sub>field notes · set in Palatino &amp; mono · drawn from live GitHub data · <a href="https://github.com/{USER}/{USER}">source</a></sub>

</div>

<!-- printed on the internet. not available in print. -->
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
    render_pill("portfolio", "globe", "01", "portfolio.svg")
    render_pill("linkedin", "linkedin", "02", "linkedin.svg")
    render_pill("repos", "github", "03", "projects.svg")
    render_pill("email", "mail", "04", "email.svg")
    if args.snake:
        raw = pathlib.Path(args.snake).read_text()
        (ASSETS / "snake.svg").write_text(render_snake(raw, d))
    (ROOT / "README.md").write_text(render_readme(d))
    print(f"built field notes for {d['name']} — {d['contribs']:,} contributions, "
          f"{d['merged']} merged, {d['open']} open")


if __name__ == "__main__":
    main()
