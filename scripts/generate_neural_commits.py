#!/usr/bin/env python3
"""Generate assets/neural-commits.svg from a public GitHub contribution graph.

Usage:
    python scripts/generate_neural_commits.py <github-username> [output.svg] [--html saved_page.html]

No API token needed: it reads the public contribution calendar that GitHub
serves for every profile. If anything fails, the old SVG is left untouched.
"""
import datetime as dt
import html
import re
import sys
import urllib.request
from xml.sax.saxutils import escape

# ── palette (matches the portfolio site) ───────────────────────────────────
CARD, STROKE = "#0c1127", "#1c2548"
L = ["#141a33", "#3f3590", "#6d4fe0", "#3b82f6", "#22d3ee"]  # level 0..4
DUR = 10.0  # seconds per loop
MONO = "'JetBrains Mono','SFMono-Regular',Consolas,'Liberation Mono',monospace"
SANS = "-apple-system,'Segoe UI',Helvetica,Arial,sans-serif"


def fetch(user: str) -> str:
    req = urllib.request.Request(
        f"https://github.com/users/{user}/contributions",
        headers={"User-Agent": "Mozilla/5.0 (neural-commits generator)"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")


def parse(page: str):
    """Return a date-sorted list of (date, count, level)."""
    tips = {}
    for m in re.finditer(r"<tool-tip\b([^>]*)>([^<]*)</tool-tip>", page):
        fid = re.search(r'for="([^"]+)"', m.group(1))
        if fid:
            tips[fid.group(1)] = html.unescape(m.group(2))
    days = []
    for m in re.finditer(r"<td\b([^>]*)>", page):
        a = m.group(1)
        d = re.search(r'data-date="(\d{4}-\d{2}-\d{2})"', a)
        lv = re.search(r'data-level="(\d)"', a)
        if not (d and lv):
            continue
        i = re.search(r'id="([^"]+)"', a)
        n = re.match(r"\s*(\d+)\s+contribution", tips.get(i.group(1), "") if i else "")
        days.append((d.group(1), int(n.group(1)) if n else 0, int(lv.group(1))))
    days.sort()
    if len(days) < 7:
        raise RuntimeError("could not parse contribution calendar")
    return days


def build(user: str, days) -> str:
    first = dt.date.fromisoformat(days[0][0])
    offset = (first.weekday() + 1) % 7  # GitHub weeks start on Sunday
    weeks = (offset + len(days) + 6) // 7
    x0, y0, W = 36.0, 144.0, 728.0
    pitch = W / weeks
    cell = pitch * 0.78

    total = sum(c for _, c, _ in days)
    active = [(i, d) for i, d in enumerate(days) if d[1] > 0]
    peak = max((c for _, c, _ in days), default=0)
    best = cur = 0
    for _, c, _ in days:
        cur = cur + 1 if c else 0
        best = max(best, cur)

    def pos(i):
        col, row = divmod(i + offset, 7)
        return col, row, x0 + col * pitch, y0 + row * pitch

    cells, used_levels = [], set()
    for i, (d, c, lv) in enumerate(days):
        col, row, x, y = pos(i)
        t = escape(f"{d}: {c}")
        if lv == 0:
            cells.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{cell:.1f}" height="{cell:.1f}" rx="2" fill="{L[0]}"><title>{t}</title></rect>')
        else:
            used_levels.add(lv)
            delay = max(0.0, (col * pitch - 1) * 6.0 / 728.0)
            cells.append(f'<rect class="c l{lv}" x="{x:.1f}" y="{y:.1f}" width="{cell:.1f}" height="{cell:.1f}" rx="2" style="animation-delay:{delay:.2f}s"><title>{t}</title></rect>')

    # synapse: strongest days, in chronological order
    top = sorted(active, key=lambda p: -p[1][1])[:14]
    top.sort()
    pts = []
    for i, _ in top:
        _, _, x, y = pos(i)
        pts.append((x + cell / 2, y + cell / 2))
    syn = ""
    slen = 1400
    if len(pts) >= 2:
        length = sum(((a[0]-b[0])**2 + (a[1]-b[1])**2) ** 0.5 for a, b in zip(pts, pts[1:])) + 20
        path = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        slen = int(length)
        syn = f'<path class="syn" d="{path}" style="stroke-dasharray:{slen} {slen + 4000};stroke-dashoffset:{slen}"/>'
        syn += "".join(f'<circle class="node" cx="{x:.1f}" cy="{y:.1f}" r="2.6" opacity="0"/>' for x, y in pts)
    elif pts:
        syn = f'<circle class="node" cx="{pts[0][0]:.1f}" cy="{pts[0][1]:.1f}" r="2.6" opacity="0"/>'

    lvl_css = "".join(
        f"@keyframes l{n}{{0%{{fill:{L[0]}}}2.5%{{fill:#fff}}6.25%,85%{{fill:{L[n]}}}100%{{fill:{L[0]}}}}}.l{n}{{fill:{L[n]};animation-name:l{n}}}"
        for n in sorted(used_levels)
    )
    s = lambda n, w: w if n == 1 else w + "S"
    run = f"TRAINING… READING {len(active)} ACTIVE {s(len(active),'DAY')}" if active else "TRAINING… WAITING FOR THE FIRST COMMIT"
    done = (f"✓ TRAINED · BEST STREAK {best} {s(best,'DAY')} · PEAK {peak} IN A DAY" if active else "✓ READY · 0 ACTIVE DAYS YET")
    H = 320
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="800" height="{H}" viewBox="0 0 800 {H}" role="img" aria-label="Neural Commits: a model training on {total} GitHub contributions from the last year, {len(active)} active days">
<style>
.k{{font:700 11px {MONO};letter-spacing:2px;fill:#a78bfa}}
.h{{font:700 22px {SANS};fill:#f4f6ff}}
.b{{font:400 14px {SANS};fill:#97a0c8}}
.m{{font:600 11px {MONO};letter-spacing:1px;fill:#6b7399}}
.ok{{fill:#22d3ee}}.ibox{{fill:#161b3d;stroke:#2a2f66}}.ico{{fill:none;stroke:#8b5cf6;stroke-width:1.6;stroke-linecap:round}}
.c{{animation:{DUR}s linear infinite both}}
.beam{{animation:beam {DUR}s linear infinite}}
.bar{{transform-box:fill-box;transform-origin:left;animation:bar {DUR}s linear infinite}}
.syn{{stroke:#8b5cf6;stroke-width:1.2;fill:none;animation:syn {DUR}s ease-out infinite}}
.node{{fill:#22d3ee;animation:node {DUR}s ease-out infinite}}
.done{{animation:done {DUR}s linear infinite}}.run{{animation:run {DUR}s linear infinite}}
.pulse{{animation:pulse 2.4s ease-in-out infinite}}
@keyframes pulse{{0%,100%{{opacity:.35}}50%{{opacity:1}}}}
@keyframes beam{{0%{{transform:translateX(0);opacity:1}}60%{{transform:translateX(728px);opacity:1}}60.1%,100%{{opacity:0;transform:translateX(728px)}}}}
@keyframes bar{{0%{{transform:scaleX(0)}}60%,85%{{transform:scaleX(1)}}100%{{transform:scaleX(0)}}}}
@keyframes syn{{0%,60%{{stroke-dashoffset:{slen};opacity:0}}61%{{opacity:.7}}78%{{stroke-dashoffset:0;opacity:.7}}85%,100%{{stroke-dashoffset:0;opacity:0}}}}
@keyframes node{{0%,60%{{opacity:0}}66%{{opacity:1}}72%,82%{{opacity:.85}}85%,100%{{opacity:0}}}}
@keyframes run{{0%,59.9%{{opacity:1}}60%,100%{{opacity:0}}}}
@keyframes done{{0%,59.9%{{opacity:0}}60%,85%{{opacity:1}}100%{{opacity:0}}}}
{lvl_css}
@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}.beam,.run{{display:none}}.syn{{stroke-dashoffset:0!important;opacity:.7}}.node{{opacity:.85}}}}
</style>
<defs>
<linearGradient id="bar" x1="0" x2="1"><stop offset="0" stop-color="#8b5cf6"/><stop offset=".6" stop-color="#3b82f6"/><stop offset="1" stop-color="#22d3ee" stop-opacity="0"/></linearGradient>
<linearGradient id="g" x1="0" x2="1"><stop offset="0" stop-color="#8b5cf6" stop-opacity="0"/><stop offset=".8" stop-color="#8b5cf6" stop-opacity=".35"/><stop offset="1" stop-color="#22d3ee" stop-opacity=".9"/></linearGradient>
<clipPath id="grid"><rect x="{x0:.0f}" y="0" width="{W:.0f}" height="{H}"/></clipPath>
</defs>
<rect x="8" y="8" width="784" height="{H-16}" rx="12" fill="{CARD}" stroke="{STROKE}"/>
<rect x="9" y="9" width="260" height="2" rx="1" fill="url(#bar)"/>
<g transform="translate(36,28)"><rect class="ibox" width="40" height="40" rx="10"/><circle cx="12" cy="13" r="2.4" fill="#8b5cf6"/><circle cx="28" cy="13" r="2.4" fill="#8b5cf6"/><circle class="pulse" cx="20" cy="28" r="2.8" fill="#22d3ee"/><path class="ico" d="M12 13 L20 28 L28 13 M12 13 H28"/></g>
<text x="92" y="44" class="k">MODEL.TRAIN(COMMITS=@{escape(user.upper())})</text>
<text x="92" y="66" class="h">Neural Commits</text>
<text x="764" y="44" class="m" text-anchor="end">{weeks} WEEKS · {total} CONTRIBUTIONS</text>
<text x="36" y="102" class="b">A tiny model trains on my GitHub year: a beam sweeps the grid, active days fire, and my</text>
<text x="36" y="122" class="b">strongest days link into a synapse. Refreshed daily.</text>
{chr(10).join(cells)}
{syn}
<g clip-path="url(#grid)"><g class="beam"><rect x="6" y="138" width="32" height="{7*pitch+2:.1f}" fill="url(#g)"/><rect x="37" y="138" width="1.5" height="{7*pitch+2:.1f}" fill="#c4b5fd"/></g></g>
<rect x="{x0:.0f}" y="262" width="{W:.0f}" height="4" rx="2" fill="#1c2548"/>
<rect class="bar" x="{x0:.0f}" y="262" width="{W:.0f}" height="4" rx="2" fill="url(#bar)"/>
<text x="36" y="288" class="m run">{escape(run)}</text>
<text x="36" y="288" class="m done"><tspan class="ok">{escape(done[:1])}</tspan>{escape(done[1:])}</text>
<text x="764" y="288" class="m" text-anchor="end">NEXT EPOCH: TOMORROW</text>
</svg>
'''


def main():
    args = sys.argv[1:]
    html_file = None
    if "--html" in args:
        k = args.index("--html"); html_file = args[k + 1]; del args[k:k + 2]
    if not args:
        sys.exit(__doc__)
    user = args[0]
    out = args[1] if len(args) > 1 else "assets/neural-commits.svg"
    page = open(html_file, encoding="utf-8").read() if html_file else fetch(user)
    svg = build(user, parse(page))
    with open(out, "w", encoding="utf-8") as f:
        f.write(svg)
    print(f"wrote {out} ({len(svg)//1024} KB)")


if __name__ == "__main__":
    main()
