"""Generate the NavidOS "Skyline" activity SVGs from the contribution calendar.

Every week of the last 52 is one plot: trees for 0 contributions, a small house for 1-4,
a high-rise for 5 or more. Every lit window is exactly one contribution.

Usage:
  GITHUB_TOKEN=... python3 -B tools/gen_activity.py <login> <out_dir>
  python3 -B tools/gen_activity.py --input calendar.json <out_dir>    (offline)
  python3 -B tools/gen_activity.py --weeks 0,200,400,... <out_dir>   (test data, 52 values)

Writes activity-light.svg, activity-dark.svg and activity-mobile.svg (both color schemes,
switched inside the SVG). Standard library only, deterministic output: the same data always
produces byte-identical files. On an API error or missing/incomplete weeks nothing is written
and the script exits with status 1, so the previous images stay in place.
"""
import json
import math
import os
import random
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from gen_desktop import SANS, THEMES as DESKTOP  # noqa: E402  (window chrome shared with the desktop image)

WEEKS = 52
QUERY = """query($login: String!) { user(login: $login) { contributionsCollection {
  contributionCalendar { totalContributions weeks { contributionDays { contributionCount } } } } } }"""
ALT = ("Skyline illustration of my GitHub contributions over the last 12 months: one plot per week, "
       "trees for weeks without contributions, small houses for one to four, high-rises for five or more. "
       "Every lit window is one contribution.")

# Scene palettes (from the sketch); window chrome comes from the desktop palette.
SCENE = {
    "dark": dict(s0="#0B1022", s1="#1C1B3A", s2="#5A2F3C", glow="#FF9A55", go=.55,
                 b=["#1B2340", "#222B4D", "#182039"], edge="#34406B", win="#FFC27A", off="#2C3760",
                 ground="#0A0E1B", tree="#1D3A3B", tree2="#17302F", hill="#161C36", stars=True,
                 moon="#F3E9DA", roof="#7A4250", plane="#A9B2CF"),
    "light": dict(s0="#C9D6FF", s1="#E9E3F7", s2="#FFD9B8", glow="#FF9A55", go=.6,
                  b=["#4A63C9", "#5A73D8", "#3F56B5"], edge="#6F86E2", win="#FFE2A6", off="#7288DE",
                  ground="#33407A", tree="#4E8C7F", tree2="#3F786D", hill="#B9C4EE", stars=False,
                  moon="#FFF6E6", roof="#C4633F", plane="#4A5474"),
}
FORMS = {
    "desktop": dict(W=1000, H=380, bar=42, title=18, m=26, big=25, small=20, ground=34, radius=22),
    "mobile": dict(W=600, H=460, bar=56, title=26, m=18, big=31, small=25, ground=34, radius=28),
}
NC = 4                   # window columns per high-rise
MAX_PH = 6.3             # max window row pitch
TOP_RESERVE = 20         # space above the tallest roof for antenna / roof box
LIGHTS_ON = (.2, 2.6)    # first delay and spread (s): lights switch on left to right in ~3 s
TWINKLE_MAX = 10         # only a few windows flicker
PLANE_CYCLE = 40         # s; the plane crosses in the first quarter, then the sky is quiet


def fail(msg):
    print(f"error: {msg}", file=sys.stderr)
    sys.exit(1)


def fetch(login, token):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json",
                 "User-Agent": "profile-activity-svg"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
        fail(f"GitHub API request failed: {e}")


def parse(payload):
    """Return (total, weekly sums of the last 52 weeks). A year with zero contributions is valid."""
    if not isinstance(payload, dict) or payload.get("errors"):
        fail(f"GitHub API returned errors: {payload.get('errors') if isinstance(payload, dict) else payload}")
    try:
        cal = payload["data"]["user"]["contributionsCollection"]["contributionCalendar"]
        total = int(cal["totalContributions"])
        weeks = [sum(int(d["contributionCount"]) for d in w["contributionDays"]) for w in cal["weeks"]]
    except (KeyError, TypeError, ValueError):
        fail("unexpected response shape")
    if len(weeks) < WEEKS or total < 0 or min(weeks) < 0:
        fail(f"missing or incomplete data (weeks={len(weeks)}, total={total})")
    return total, weeks[-WEEKS:]


def label(total):
    """Rounded down to full hundreds (the image refreshes only daily): 1158 -> '1,100+'."""
    return f"{total // 100 * 100:,}+" if total >= 100 else str(total)


def rows_for(n):
    return math.ceil(n / NC) + (2 if n > 40 else 1)


def crescent(cx, cy, R, s):
    """Crescent moon as one path: outer circle minus an offset inner circle."""
    r, dx, dy = R * .92, -R * .42, -R * .26          # inner circle: slightly smaller, up-left
    d = math.hypot(dx, dy)
    a = (R * R - r * r + d * d) / (2 * d)
    h = math.sqrt(R * R - a * a)
    ux, uy = dx / d, dy / d
    px, py = cx + a * ux, cy + a * uy
    i1 = (px - h * uy, py + h * ux)
    i2 = (px + h * uy, py - h * ux)
    return (f'<path d="M{i1[0]:.2f} {i1[1]:.2f} A{R} {R} 0 1 1 {i2[0]:.2f} {i2[1]:.2f} '
            f'A{r:.2f} {r:.2f} 0 1 0 {i1[0]:.2f} {i1[1]:.2f} Z" fill="{s}"/>')


def css(W):
    return (f"text {{ font-family: {SANS}; }}"
            ".th-dark { display: none; }"
            "@media (prefers-color-scheme: dark) { .th-light { display: none; } .th-dark { display: inline; } }"
            "@keyframes on { from { opacity: 0; } to { opacity: 1; } } .l { animation: on .5s ease-out both; }"
            "@keyframes tw { 0%, 88%, 100% { opacity: 0; } 92%, 96% { opacity: .8; } } .t { animation: tw 9s ease-in-out infinite; }"
            f"@keyframes fly {{ 0% {{ transform: translate(-40px, 0); }} 25%, 100% {{ transform: translate({W+60}px, -40px); }} }}"
            f".p {{ animation: fly {PLANE_CYCLE}s linear 5s infinite both; }}"
            "@keyframes bl { 50% { opacity: .15; } } .pb { animation: bl 1.2s steps(1) infinite; }"
            "@media (prefers-reduced-motion: reduce) { .l, .t, .p, .pb { animation: none !important; } .p { display: none; } }")


def scene(theme, form, total, weeks, sfx=""):
    t, c, f = SCENE[theme], DESKTOP[theme], FORMS[form]
    W, H, m = f["W"], f["H"], f["m"]
    top, G = f["bar"], H - f["ground"]
    rnd = random.Random(7)                       # fixed seed: same data -> same file
    o = []
    a = o.append
    # text block and the height limit derived from it
    t1 = top + f["big"] * 1.45
    t2 = t1 + f["small"] * 1.35
    text_bottom = t2 + f["small"] * .3
    cap = text_bottom + 18                       # no roof or antenna may come closer to the text
    cw = (W - 2 * m) / WEEKS
    pitch = cw * .84 / NC
    rmax = max((rows_for(n) for n in weeks if n >= 5), default=1)
    ph = min(MAX_PH, (G - cap - TOP_RESERVE - 6) / rmax)
    ids = {k: k + sfx for k in ("c", "s", "g", "w")}
    a(f'<defs><clipPath id="{ids["c"]}"><rect width="{W}" height="{H}" rx="{f["radius"]}"/></clipPath>'
      f'<linearGradient id="{ids["s"]}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{t["s0"]}"/>'
      f'<stop offset=".6" stop-color="{t["s1"]}"/><stop offset="1" stop-color="{t["s2"]}"/></linearGradient>'
      f'<radialGradient id="{ids["g"]}"><stop offset="0" stop-color="{t["glow"]}" stop-opacity="{t["go"]}"/>'
      f'<stop offset="1" stop-color="{t["glow"]}" stop-opacity="0"/></radialGradient>'
      # one tile = one lit window; buildings are drawn in their own coordinate system so the tiles line up
      f'<pattern id="{ids["w"]}" width="{pitch:.3f}" height="{ph:.3f}" patternUnits="userSpaceOnUse">'
      f'<rect width="{pitch*.58:.3f}" height="{ph*.56:.3f}" fill="{t["win"]}"/></pattern></defs>')
    a(f'<g clip-path="url(#{ids["c"]})"><rect width="{W}" height="{H}" fill="url(#{ids["s"]})"/>')
    a(f'<ellipse cx="{W*.86:.0f}" cy="{G}" rx="{W*.42:.0f}" ry="{H*.75:.0f}" fill="url(#{ids["g"]})"/>')
    if t["stars"]:
        for _ in range(W // 11):
            x, y = rnd.uniform(0, W), rnd.uniform(top + 6, G - 90)
            if y < cap and x < W * (.45 if form == "desktop" else 1):
                continue                          # keep the text area clean
            a(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{rnd.choice([.7, .9, 1.3])}" fill="#fff" opacity="{rnd.uniform(.25, .8):.2f}"/>')
    mx, my = W * (.6 if form == "desktop" else .86), (top + text_bottom) / 2 + (0 if form == "desktop" else 4)
    if t["stars"]:
        a(crescent(mx, my, 19, t["moon"]))
    else:
        a(f'<circle cx="{mx:.0f}" cy="{my:.1f}" r="19" fill="{t["moon"]}" opacity=".95"/>')
    a(f'<path d="M0 {G} V{G-34} Q{W*.14:.0f} {G-84} {W*.3:.0f} {G-38} T{W*.62:.0f} {G-44} T{W} {G-30} V{G} Z" fill="{t["hill"]}"/>')
    py = cap + 22                                # plane flies just below the text
    a(f'<g class="p"><path d="M0 {py:.0f} l16 -3" stroke="{t["plane"]}" stroke-width="2" stroke-linecap="round"/>'
      f'<circle class="pb" cx="0" cy="{py:.0f}" r="1.8" fill="#FF6B5E"/></g>')

    lit_total = sum(weeks)
    twinkle_every = max(1, lit_total // TWINKLE_MAX) if lit_total else 0
    seen = 0
    for i, n in enumerate(weeks):
        x = m + i * cw
        delay = LIGHTS_ON[0] + i * LIGHTS_ON[1] / WEEKS
        if n == 0:
            for k in range(2):
                hh, col = rnd.uniform(15, 27), rnd.choice([t["tree"], t["tree2"]])
                tx = x + cw * (.3 + .42 * k)
                a(f'<rect x="{tx-.9:.1f}" y="{G-hh*.35:.1f}" width="1.8" height="{hh*.35:.1f}" fill="{t["tree2"]}"/>'
                  f'<path d="M{tx:.1f} {G-hh:.1f} l{hh*.3:.1f} {hh*.72:.1f} h{-hh*.6:.1f} z" fill="{col}"/>')
            continue
        col = t["b"][i % 3]
        if n < 5:
            w, hh = cw * .78, 11
            y = G - hh
            a(f'<rect x="{x:.1f}" y="{y}" width="{w:.1f}" height="{hh}" fill="{col}"/>'
              f'<path d="M{x-1.5:.1f} {y} L{x+w/2:.1f} {y-8} L{x+w+1.5:.1f} {y} z" fill="{t["roof"]}"/>'
              f'<g class="l" style="animation-delay:{delay:.2f}s" fill="{t["win"]}">'
              + "".join(f'<rect x="{x+1.8+k*(w-2)/3:.1f}" y="{y+3.6:.1f}" width="2.6" height="3.8"/>' for k in range(n))
              + "</g>")
            seen += n
            continue
        rows = rows_for(n)
        w, hh = cw * .9, rows * ph + 6
        y = G - hh
        cells = [(cx_, ry) for ry in range(rows) for cx_ in range(NC)]
        dark = set(rnd.sample(cells, len(cells) - n))     # everything else is lit: exactly n lights
        a(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{hh:.1f}" fill="{col}"/>'
          f'<rect x="{x:.1f}" y="{y:.1f}" width="1.2" height="{hh:.1f}" fill="{t["edge"]}"/>')
        if n > 100:
            a(f'<path d="M{x+w/2:.1f} {y:.1f} v-14" stroke="{t["edge"]}" stroke-width="1.4"/>'
              f'<circle cx="{x+w/2:.1f}" cy="{y-15:.1f}" r="1.7" fill="#FF6B5E"/>')
        elif n > 60:
            a(f'<rect x="{x+w*.25:.1f}" y="{y-6:.1f}" width="{w*.5:.1f}" height="6" fill="{col}"/>')
        ox, oy = x + w * .09, y + 5
        ww, wh = pitch * .58, ph * .56
        # lit windows: one pattern-filled block, then the few dark windows painted over it
        a(f'<g class="l" style="animation-delay:{delay:.2f}s"><g transform="translate({ox:.2f} {oy:.2f})">'
          f'<rect width="{NC*pitch:.2f}" height="{rows*ph:.2f}" fill="url(#{ids["w"]})"/>')
        twinkles = []
        for cell in cells:
            if cell in dark:
                continue
            seen += 1
            if twinkle_every and seen % twinkle_every == 0 and len(twinkles) < TWINKLE_MAX:
                twinkles.append(cell)
        if dark:
            a(f'<path fill="{t["off"]}" d="' + "".join(f"M{cx_*pitch:.2f} {ry*ph:.2f}h{ww:.2f}v{wh:.2f}h-{ww:.2f}z" for cx_, ry in sorted(dark)) + '"/>')
        for k, (cx_, ry) in enumerate(twinkles):  # a calm flicker on a handful of windows
            a(f'<rect class="t" style="animation-delay:-{(k*2.3)%9:.1f}s" x="{cx_*pitch:.2f}" y="{ry*ph:.2f}" '
              f'width="{ww:.2f}" height="{wh:.2f}" fill="{t["off"]}" opacity="0"/>')
        a("</g></g>")
    a(f'<rect y="{G}" width="{W}" height="{H-G}" fill="{t["ground"]}"/>')
    # window chrome like the desktop image
    a(f'<rect width="{W}" height="{top}" fill="{c["chrome"]}" opacity=".92"/>'
      f'<line x1="0" y1="{top}" x2="{W}" y2="{top}" stroke="{c["line"]}"/>'
      f'<text x="{W/2}" y="{top/2+f["title"]*.35:.1f}" font-size="{f["title"]}" font-weight="600" text-anchor="middle" fill="{c["muted"]}">Skyline</text>')
    for k in range(3):
        a(f'<circle cx="{W-24-k*top*.42:.1f}" cy="{top/2}" r="{top*.12:.1f}" fill="none" stroke="{c["muted"]}" stroke-width="1.6"/>')
    a(f'<text x="{m+4}" y="{t1:.1f}" font-size="{f["big"]}" font-weight="700" fill="{c["text"]}">{label(total)} contributions</text>'
      f'<text x="{m+4}" y="{t2:.1f}" font-size="{f["small"]}" fill="{c["muted"]}">in the last year. Every light is one.</text>')
    if c["edge"]:
        a(f'<rect x=".5" y=".5" width="{W-1}" height="{H-1}" rx="{f["radius"]-.5}" fill="none" stroke="{c["edge"]}"/>')
    a("</g>")
    assert seen == lit_total, (seen, lit_total)
    return W, H, "".join(o), dict(cap=cap, tallest=min([G - rows_for(n) * ph - 6 - (TOP_RESERVE if n > 60 else 0) for n in weeks if n >= 5], default=G), ph=ph)


def svg(W, H, content):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
            f'role="img" aria-label="{ALT}"><title>{ALT}</title><style>{css(W)}</style>{content}</svg>\n')


def render(total, weeks):
    files, info = {}, {}
    for theme in ("light", "dark"):
        W, H, inner, info[theme] = scene(theme, "desktop", total, weeks)
        files[f"activity-{theme}.svg"] = svg(W, H, inner)
    groups = []
    for theme in ("light", "dark"):
        W, H, inner, info["mobile-" + theme] = scene(theme, "mobile", total, weeks, sfx=theme[0])
        groups.append(f'<g class="th-{theme}">{inner}</g>')
    files["activity-mobile.svg"] = svg(W, H, "".join(groups))
    return files, info


def main(argv):
    if len(argv) == 3 and argv[0] == "--input":
        total, weeks = parse(json.loads(Path(argv[1]).read_text()))
    elif len(argv) == 3 and argv[0] == "--weeks":
        weeks = [int(v) for v in argv[1].split(",")]
        if len(weeks) != WEEKS:
            fail(f"--weeks needs {WEEKS} values")
        total = sum(weeks)
    elif len(argv) == 2:
        token = os.environ.get("GITHUB_TOKEN") or fail("GITHUB_TOKEN is not set")
        total, weeks = parse(fetch(argv[0], token))
    else:
        fail("usage: see module docstring")
    out = Path(argv[-1])
    files, info = render(total, weeks)          # render everything before touching the output directory
    out.mkdir(parents=True, exist_ok=True)
    for name, content in files.items():
        with tempfile.NamedTemporaryFile("w", dir=out, delete=False, suffix=".tmp") as tmp:
            tmp.write(content)
        os.replace(tmp.name, out / name)
    sizes = {n: len(c.encode()) for n, c in files.items()}
    print(json.dumps({"total": total, "shown": label(total), "lights": sum(weeks), "peak": max(weeks),
                      "sizes": sizes, "layout": {k: {kk: round(vv, 1) for kk, vv in v.items()} for k, v in info.items()}}))


if __name__ == "__main__":
    main(sys.argv[1:])
