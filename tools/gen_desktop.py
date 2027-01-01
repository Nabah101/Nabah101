"""Generate the NavidOS desktop illustration.

Usage:
    tmp=$(mktemp -d)
    npm install --prefix "$tmp" --ignore-scripts simple-icons@14.15.0
    python3 tools/gen_desktop.py assets "$tmp/node_modules/simple-icons/icons"

This release includes the OpenAI mark. Only the original 24x24 paths are embedded.
Writes desktop-light.svg, desktop-dark.svg and mobile.svg. mobile.svg holds both
color schemes and switches internally via prefers-color-scheme, so the README never
has to combine width and color scheme in one media query (GitHub rewrites those).
Self-contained SVGs: CSS only, no external fonts, images or scripts.
"""
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

# Palette "Cobalt & Apricot"
THEMES = {
    "light": dict(base1="#EEF1FA", base2="#F7EFE8", blobA="#B7C4F4", blobB="#F5C6A5",
                  win="#FFFFFF", chrome="#F4F5F9", line="#DDE2EC", text="#1B2030", muted="#5A6275",
                  acc="#3B5BDB", acc2="#C2410C", sh1=".14", sh2=".26", glass=".72", edge=None),
    "dark": dict(base1="#0E1220", base2="#1B1527", blobA="#2A3A7A", blobB="#6A3626",
                 win="#161A26", chrome="#1D2230", line="#2C3344", text="#E7EAF3", muted="#A3ABBF",
                 acc="#8FA7FF", acc2="#FFA45C", sh1=".45", sh2=".7", glass=".6", edge="#3A4357"),
}
SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif"
MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, 'Liberation Mono', monospace"

# Terminal session per form: prompt and (command, output lines). Mobile wraps long lines.
PROMPT = {"desktop": "navid@navidos ~ $", "mobile": "navid ~ $"}
PROJECTS = ("ls ~/projects", ["brya-beauty/  courteasy/"])
SESSION = {
    "desktop": [("whoami", ["Navid Bahrami, full-stack developer, Germany"]),
                ("cat workflow.txt", ["spec first, agents build, tests decide"]),
                PROJECTS],
    "mobile": [("whoami", ["Navid Bahrami, full-stack", "developer, Germany"]),
               ("cat workflow.txt", ["spec first, agents build,", "tests decide"]),
               PROJECTS],
}
FOLDERS = ["E-commerce", "Custom software", "Server security"]
STACK = [("Backend", "PHP, Python, FastAPI, PostgreSQL"),
         ("Frontend", "TypeScript, React, Astro, HTML, CSS"),
         ("Shops and CMS", "Shopware 6, WordPress"),
         ("Automation", "Docker, GitHub Actions, Cloudflare")]
# Alt text for the README and title/aria-label inside the SVGs: one source of truth.
ALT = ("Illustration of a desktop called NavidOS. A terminal runs whoami and prints: Navid Bahrami, full-stack developer, Germany. "
       "It then runs cat workflow.txt and prints: spec first, agents build, tests decide. "
       "Finally, ls ~/projects lists brya-beauty/ and courteasy/. "
       "A file manager shows three folders: E-commerce, Custom software and Server security. "
       "A window titled Stack lists " + ". ".join(f"{k}: {v}" for k, v in STACK) + ". "
       "Learning now window with TryHackMe, PortSwigger and Burp Suite, "
       "and a dock with PhpStorm, PyCharm, Terminal, Firefox, GitHub, Docker, Claude and OpenAI.")
LEARNING = ["TryHackMe", "PortSwigger", "Burp Suite"]
DOCK = ["PhpStorm", "PyCharm", "Terminal", "Firefox", "GitHub", "Docker", "Claude", "OpenAI"]
RUNNING = {"PyCharm", "Terminal", "Firefox", "Docker"}

# Terminal loop: type the commands, hold the finished text, fade out, pause, restart.
# Start, per-character step, pause before output, pause before next prompt (seconds).
T0, STEP, T_OUT_GAP, T_NEXT_GAP = 0.5, 0.08, 0.55, 0.45
HOLD, FADE, PAUSE, BLINK = 5.0, 0.6, 0.8, 1.2  # BLINK = full on/off period of the cursor


def build_timeline(session):
    """Reveal times for every animated piece of the terminal, plus the cycle length."""
    ts, steps = T0, []
    for n, (cmd, _) in enumerate(session):
        t_out = ts + len(cmd) * STEP + T_OUT_GAP
        steps.append(dict(prompt=None if n == 0 else ts - .2,
                          chars=[ts + i * STEP for i in range(len(cmd))], out=t_out))
        ts = t_out + T_NEXT_GAP
    end = ts - .2
    return dict(steps=steps, end=end, fade=end + HOLD, gone=end + HOLD + FADE,
                cycle=end + HOLD + FADE + PAUSE)


assert [c for c, _ in SESSION["desktop"]] == [c for c, _ in SESSION["mobile"]]
TL = build_timeline(SESSION["desktop"])
REVEALS = sorted({t for s in TL["steps"] for t in s["chars"] + [s["out"]] + ([s["prompt"]] if s["prompt"] else [])} | {TL["end"]})


def rv(t):
    """CSS class that reveals an element at time t of every cycle."""
    return f"rv{REVEALS.index(t)}"


def pct(t):
    return t / TL["cycle"] * 100


def build_style():
    c, e = TL["cycle"], .01
    css = [f"text {{ font-family: {SANS}; }}", f".mono {{ font-family: {MONO}; }}",
           ".th-dark { display: none; }",
           "@media (prefers-color-scheme: dark) { .th-light { display: none; } .th-dark { display: inline; } }"]
    for i, t in enumerate(REVEALS):
        p = pct(t)
        css.append(f"@keyframes rv{i} {{ 0%, {p-e:.3f}% {{ fill-opacity: 0; }} {p:.3f}%, 100% {{ fill-opacity: 1; }} }}")
        css.append(f".rv{i} {{ animation: rv{i} {c:.2f}s linear infinite; }}")
    # cursor: hidden until the last prompt, then a calm blink while the text holds
    frames, t, on = [f"0%, {pct(TL['end'])-e:.3f}% {{ fill-opacity: 0; }}"], TL["end"], True
    while t < TL["fade"]:
        nxt = min(t + BLINK / 2, TL["fade"])
        frames.append(f"{pct(t):.3f}%, {pct(nxt)-e:.3f}% {{ fill-opacity: {1 if on else 0}; }}")
        t, on = nxt, not on
    frames.append(f"{pct(TL['fade']):.3f}%, 100% {{ fill-opacity: 1; }}")
    css.append(f"@keyframes cur {{ {' '.join(frames)} }}")
    css.append(f".cur {{ animation: cur {c:.2f}s linear infinite; }}")
    # whole terminal text: visible, fade out after the hold, stay hidden during the pause
    css.append(f"@keyframes cyc {{ 0%, {pct(TL['fade']):.3f}% {{ opacity: 1; }} {pct(TL['gone']):.3f}%, 100% {{ opacity: 0; }} }}")
    css.append(f".cyc {{ animation: cyc {c:.2f}s linear infinite; }}")
    css.append("@media (prefers-reduced-motion: reduce) { .cyc, .cyc * { animation: none !important; } }")
    return "\n".join(css)


STYLE = build_style()

# Per-form metrics. pad = inner padding used by every window.
FORMS = {
    "desktop": dict(W=1000, bar=42, title=18, pad=24, mono=20, mono_lh=34, sans=18, sans_lh=48,
                    path=18, row=56, icon=36, mb=34, mfs=18, menu_x=152, menu_step=76,
                    dock=48, dock_gap=8, dock_pad=12, radius=22),
    "mobile": dict(W=600, bar=56, title=26, pad=26, mono=26, mono_lh=40, sans=26, sans_lh=36,
                   path=24, row=74, icon=46, mb=56, mfs=26, menu_x=196, menu_step=82,
                   dock=59, dock_gap=8, dock_pad=12, radius=28),
}


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


# ---------------- icons ----------------
def ic_folder(x, y, s, t):
    return (f'<rect x="{x:.1f}" y="{y+s*.08:.1f}" width="{s*.46:.1f}" height="{s*.3:.1f}" rx="{s*.07:.1f}" fill="{t["acc"]}" fill-opacity=".55"/>'
            f'<rect x="{x:.1f}" y="{y+s*.2:.1f}" width="{s:.1f}" height="{s*.68:.1f}" rx="{s*.1:.1f}" fill="{t["acc"]}"/>')


def load_icons(directory):
    paths = {}
    for name in LEARNING + DOCK:
        if name == "Terminal":
            continue
        slug = name.lower().replace(" ", "")
        root = ET.parse(directory / f"{slug}.svg").getroot()
        paths[name] = root.find("{http://www.w3.org/2000/svg}path").attrib["d"]
    return paths


def glyph(name, cx, cy, size, t, icons):
    transform = f'translate({cx-size/2:.1f} {cy-size/2:.1f}) scale({size/24:.6f})'
    if name == "Terminal":
        return (f'<g transform="{transform}" fill="none" stroke="{t["acc"]}" stroke-width="1.8" '
                'stroke-linecap="round" stroke-linejoin="round">'
                '<rect x="1" y="3" width="22" height="18" rx="3"/>'
                '<path d="M5.5 9l4 3.5-4 3.5M12.5 16h5.5"/></g>')
    return f'<path transform="{transform}" fill="{t["acc"]}" d="{icons[name]}"/>'


def logo(x, y, s, t):
    return (f'<rect x="{x:.1f}" y="{y:.1f}" width="{s*.7:.1f}" height="{s*.7:.1f}" rx="{s*.18:.1f}" fill="{t["acc"]}"/>'
            f'<rect x="{x+s*.3:.1f}" y="{y+s*.3:.1f}" width="{s*.7:.1f}" height="{s*.7:.1f}" rx="{s*.18:.1f}" fill="{t["acc2"]}" fill-opacity=".9"/>')


# ---------------- window content heights ----------------
def h_terminal(f, session):
    lines = sum(1 + len(out) for _, out in session) + 1
    return f["bar"] + 2 * f["pad"] + f["mono"] * .75 + (lines - 1) * f["mono_lh"] + f["mono"] * .25


def h_files(f):
    return f["bar"] + f["pad"] + f["path"] * .75 + f["pad"] * .5 + 3 * f["row"] + f["pad"] * .5


def h_stack(f, two_line):
    n = len(STACK) * (2 if two_line else 1)
    extra = (len(STACK) - 1) * f["pad"] * .5 if two_line else 0
    return f["bar"] + 2 * f["pad"] + f["sans"] * .75 + (n - 1) * f["sans_lh"] + f["sans"] * .25 + extra


# ---------------- window frame and contents ----------------
def frame(x, y, w, h, title, t, f, shadow):
    bar, r = f["bar"], 16
    edge = (f'<rect x="{x+.5}" y="{y+.5:.1f}" width="{w-1}" height="{h-1:.1f}" rx="{r-.5}" fill="none" stroke="{t["edge"]}" stroke-width="1"/>'
            if t["edge"] else "")
    ctl = "".join(f'<circle cx="{x+w-f["pad"]-i*bar*.42:.1f}" cy="{y+bar/2:.1f}" r="{bar*.12:.1f}" fill="none" stroke="{t["muted"]}" stroke-width="1.6"/>'
                  for i in range(3))
    return (f'<g filter="url(#{shadow})"><rect x="{x}" y="{y:.1f}" width="{w}" height="{h:.1f}" rx="{r}" fill="{t["win"]}"/></g>'
            f'<path d="M{x} {y+bar:.1f} V{y+r:.1f} a{r} {r} 0 0 1 {r} -{r} H{x+w-r} a{r} {r} 0 0 1 {r} {r} V{y+bar:.1f} Z" fill="{t["chrome"]}"/>'
            f'<line x1="{x}" y1="{y+bar:.1f}" x2="{x+w}" y2="{y+bar:.1f}" stroke="{t["line"]}"/>'
            f'<text x="{x+w/2:.1f}" y="{y+bar/2+f["title"]*.35:.1f}" font-size="{f["title"]}" font-weight="600" fill="{t["muted"]}" text-anchor="middle">{title}</text>'
            + edge + ctl)


def terminal(x, y, w, t, f, form):
    session, prompt = SESSION[form], esc(PROMPT[form])
    h = h_terminal(f, session)
    fs, lh = f["mono"], f["mono_lh"]
    bx, by = x + f["pad"], y + f["bar"] + f["pad"] + fs * .75
    p = [frame(x, y, w, h, "Terminal", t, f, "sh2"), '<g class="cyc">']
    line = 0
    for (cmd, out), step in zip(session, TL["steps"]):
        # the first prompt is visible at the start of every cycle; later prompts appear in turn
        cls = "mono" if step["prompt"] is None else f'mono {rv(step["prompt"])}'
        typed = "".join(f'<tspan class="{rv(ct)}">{esc(c)}</tspan>' for c, ct in zip(cmd, step["chars"]))
        p.append(f'<text class="{cls}" x="{bx}" y="{by+line*lh:.1f}" font-size="{fs}" xml:space="preserve">'
                 f'<tspan fill="{t["acc"]}" font-weight="600">{prompt}</tspan><tspan fill="{t["text"]}"> {typed}</tspan></text>')
        for o in out:
            line += 1
            p.append(f'<text class="mono {rv(step["out"])}" x="{bx}" y="{by+line*lh:.1f}" font-size="{fs}" fill="{t["text"]}" xml:space="preserve">{esc(o)}</text>')
        line += 1
    # Keep the cursor independent of text decoding and font glyph coverage.
    baseline = by + line * lh
    cell = fs * .6
    cursor_x = bx + (len(PROMPT[form]) + 1) * cell
    p.append(f'<text class="mono {rv(TL["end"])}" x="{bx}" y="{baseline:.1f}" font-size="{fs}" '
             f'fill="{t["acc"]}" font-weight="600">{prompt}</text>'
             f'<rect class="cur" x="{cursor_x:.1f}" y="{baseline-fs*.8:.1f}" '
             f'width="{cell:.1f}" height="{fs}" fill="{t["acc2"]}"/>')
    p.append("</g>")
    return "".join(p), h


def files(x, y, w, t, f):
    h = h_files(f)
    pad = f["pad"]
    p = [frame(x, y, w, h, "Files", t, f, "sh1"),
         f'<text class="mono" x="{x+pad}" y="{y+f["bar"]+pad+f["path"]*.75:.1f}" font-size="{f["path"]}" fill="{t["muted"]}">~/work</text>']
    y0 = y + f["bar"] + pad + f["path"] * .75 + pad * .5
    for i, name in enumerate(FOLDERS):
        ry = y0 + i * f["row"]
        if i:
            p.append(f'<line x1="{x+pad}" y1="{ry:.1f}" x2="{x+w-pad}" y2="{ry:.1f}" stroke="{t["line"]}"/>')
        p.append(ic_folder(x + pad, ry + (f["row"] - f["icon"]) / 2, f["icon"], t))
        p.append(f'<text x="{x+pad+f["icon"]+14}" y="{ry+f["row"]/2+f["sans"]*.36:.1f}" font-size="{f["sans"]}" font-weight="500" fill="{t["text"]}">{name}</text>')
    return "".join(p), h


def stack(x, y, w, t, f, two_line, height=None):
    content_h = h_stack(f, two_line)
    h = height if height is not None else content_h
    fs, lh = f["sans"], f["sans_lh"]
    bx, by = x + f["pad"], y + f["bar"] + f["pad"] + fs * .75
    by += (h - content_h) / 2
    p = [frame(x, y, w, h, "Stack", t, f, "sh1")]
    for i, (label, val) in enumerate(STACK):
        if two_line:
            p.append(f'<text x="{bx}" y="{by+2*i*lh+i*f["pad"]*.5:.1f}" font-size="{fs}" font-weight="600" fill="{t["text"]}">{label}</text>')
            p.append(f'<text x="{bx}" y="{by+(2*i+1)*lh+i*f["pad"]*.5:.1f}" font-size="{fs}" fill="{t["muted"]}">{val}</text>')
        else:
            p.append(f'<text x="{bx}" y="{by+i*lh:.1f}" font-size="{fs}" xml:space="preserve"><tspan font-weight="600" fill="{t["text"]}">{label}:</tspan><tspan fill="{t["muted"]}"> {val}</tspan></text>')
    return "".join(p), h


def learning(x, y, w, t, f, icons, mobile, min_height=0):
    unit = 1.5 if mobile else 1
    small = 24 if mobile else 14
    content_h = f["bar"] + 204 * unit
    h = max(content_h, min_height)
    p = [frame(x, y, w, h, "Learning now", t, f, "sh1")]
    top = y + f["bar"] + (h - content_h) / 2
    for i, name in enumerate(LEARNING):
        active = name == "TryHackMe"
        cx = x + w * (i + .5) / len(LEARNING)
        cy = top + 68 * unit
        size = (96 if active else 80) * unit
        color = t["acc"] if active else t["line"]
        fill = f'fill="{color}" fill-opacity=".09"' if active else f'fill="{t["chrome"]}"'
        p.append(f'<rect x="{cx-size/2:.1f}" y="{cy-size/2:.1f}" width="{size}" height="{size}" '
                 f'rx="{size*.24:.1f}" {fill} stroke="{color}" stroke-width="{unit}"/>')
        p.append(glyph(name, cx, cy, (76 if active else 52) * unit, t, icons))
        p.append(f'<text x="{cx:.1f}" y="{top+139*unit}" text-anchor="middle" font-size="{16*unit}" '
                 f'font-weight="{600 if active else 500}" fill="{t["text"]}">{name}</text>')
        if name == "PortSwigger":
            for j, line in enumerate(["Web Security", "Academy"]):
                p.append(f'<text x="{cx:.1f}" y="{top+(163+j*19)*unit}" text-anchor="middle" '
                         f'font-size="{small}" fill="{t["muted"]}">{line}</text>')
    return "".join(p), h


# ---------------- desktop chrome ----------------
def defs(t, W, H, radius):
    return ("<defs>"
            f'<clipPath id="round"><rect width="{W}" height="{H:.0f}" rx="{radius}"/></clipPath>'
            f'<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{t["base1"]}"/><stop offset="1" stop-color="{t["base2"]}"/></linearGradient>'
            f'<radialGradient id="ba"><stop offset="0" stop-color="{t["blobA"]}" stop-opacity=".9"/><stop offset="1" stop-color="{t["blobA"]}" stop-opacity="0"/></radialGradient>'
            f'<radialGradient id="bb"><stop offset="0" stop-color="{t["blobB"]}" stop-opacity=".85"/><stop offset="1" stop-color="{t["blobB"]}" stop-opacity="0"/></radialGradient>'
            f'<filter id="sh1" x="-15%" y="-15%" width="130%" height="150%"><feDropShadow dx="0" dy="8" stdDeviation="12" flood-color="#0B1020" flood-opacity="{t["sh1"]}"/></filter>'
            f'<filter id="sh2" x="-15%" y="-20%" width="130%" height="170%"><feDropShadow dx="0" dy="18" stdDeviation="22" flood-color="#0B1020" flood-opacity="{t["sh2"]}"/></filter>'
            "</defs>")


def wallpaper(W, H, t):
    return (f'<rect width="{W}" height="{H:.0f}" fill="url(#bg)"/>'
            f'<ellipse cx="{W*.18:.0f}" cy="{H*.85:.0f}" rx="{W*.55:.0f}" ry="{H*.45:.0f}" fill="url(#ba)"/>'
            f'<ellipse cx="{W*.92:.0f}" cy="{H*.12:.0f}" rx="{W*.5:.0f}" ry="{H*.4:.0f}" fill="url(#bb)"/>'
            f'<path d="M0 {H*.72:.0f} C {W*.3:.0f} {H*.55:.0f}, {W*.6:.0f} {H*.95:.0f}, {W} {H*.7:.0f}" fill="none" stroke="{t["win"]}" stroke-opacity=".5" stroke-width="2"/>'
            f'<path d="M0 {H*.78:.0f} C {W*.35:.0f} {H*.62:.0f}, {W*.62:.0f} {H*1.0:.0f}, {W} {H*.77:.0f}" fill="none" stroke="{t["win"]}" stroke-opacity=".3" stroke-width="2"/>')


def status_icons(W, h, fs, t):
    # Search, Wi-Fi and battery, scaled together with the menu text.
    scale = fs / 18
    return (f'<g transform="translate({W-h*.35-92*scale:.1f} {h/2}) scale({scale:.5f})" '
            f'fill="none" stroke="{t["muted"]}" stroke-width="1.8" stroke-linecap="round">'
            '<circle cx="7" cy="-1.5" r="6.3"/><path d="M11.5 3l4.5 4.5"/>'
            '<path d="M34 -3.5q9 -8 18 0M37 -0.2q6 -5.3 12 0M40 3q3 -2.6 6 0"/>'
            f'<circle cx="43" cy="6" r="1.5" fill="{t["muted"]}" stroke="none"/>'
            '<rect x="67" y="-6" width="21" height="12" rx="3" stroke-width="1.5"/>'
            f'<rect x="69.5" y="-3.5" width="13" height="7" rx="1" fill="{t["muted"]}" stroke="none"/>'
            '<path d="M91 -1.5v3"/></g>')


def menubar(W, f, t):
    h, fs = f["mb"], f["mfs"]
    items = "".join(f'<text x="{f["menu_x"]+i*f["menu_step"]}" y="{h/2+fs*.35:.1f}" font-size="{fs}" fill="{t["muted"]}">{m}</text>'
                    for i, m in enumerate(["Files", "View", "Help"]))
    return (f'<rect width="{W}" height="{h}" fill="{t["win"]}" fill-opacity="{t["glass"]}"/>'
            + logo(h * .35, h * .22, h * .56, t)
            + f'<text x="{h*.55+fs*1.4:.1f}" y="{h/2+fs*.35:.1f}" font-size="{fs}" font-weight="700" fill="{t["text"]}">NavidOS</text>'
            + items + status_icons(W, h, fs, t))


def dock_width(f):
    return len(DOCK) * f["dock"] + (len(DOCK) - 1) * f["dock_gap"] + 2 * f["dock_pad"]


def dock(cx, y, t, f, icons):
    s, gap, pad = f["dock"], f["dock_gap"], f["dock_pad"]
    w = dock_width(f)
    x0 = cx - w / 2
    p = [f'<g filter="url(#sh1)"><rect x="{x0:.1f}" y="{y:.1f}" width="{w}" height="{s+2*pad}" rx="{(s+2*pad)*.24:.1f}" fill="{t["win"]}" fill-opacity="{t["glass"]}"/></g>']
    for i, k in enumerate(DOCK):
        ix = x0 + pad + i * (s + gap)
        p.append(f'<rect x="{ix:.1f}" y="{y+pad:.1f}" width="{s}" height="{s}" rx="{s*.26:.1f}" fill="{t["win"]}" stroke="{t["line"]}"/>')
        p.append(glyph(k, ix + s / 2, y + pad + s / 2, s * .62, t, icons))
        if k in RUNNING:
            p.append(f'<circle cx="{ix+s/2:.1f}" cy="{y+s+1.5*pad:.1f}" r="{s*.05:.1f}" fill="{t["acc"]}"/>')
    return "".join(p), s + 2 * pad


# ---------------- compositions ----------------
def compose(form, t, icons):
    f = FORMS[form]
    W = f["W"]
    if form == "desktop":
        m, gap = 24, 24
        ty, tw = f["mb"] + m, 576
        win_t, th = terminal(m, ty, tw, t, f, form)
        lx = m + tw + gap
        win_l, lh = learning(lx, ty, W - m - lx, t, f, icons, False, min_height=th)
        fy, fw = ty + max(th, lh) + gap, 408
        win_f, fh = files(m, fy, fw, t, f)
        sx = m + fw + gap
        win_s, _ = stack(sx, fy, W - m - sx, t, f, False, height=fh)
        dock_y = fy + fh + gap
        win_d, dh = dock(W / 2, dock_y, t, f, icons)
        H = dock_y + dh + gap
        body = win_f + win_s + win_l + win_t + win_d
    else:
        m, gap = 24, 26
        w = W - 2 * m
        y = f["mb"] + gap
        win_t, th = terminal(m, y, w, t, f, form)
        y += th + gap
        win_f, fh = files(m, y, w, t, f)
        y += fh + gap
        win_s, sh = stack(m, y, w, t, f, True)
        y += sh + gap
        win_l, lh = learning(m, y, w, t, f, icons, True)
        y += lh + gap
        win_d, dh = dock(W / 2, y, t, f, icons)
        H = y + dh + 26
        body = win_t + win_f + win_s + win_l + win_d
    inner = f'{defs(t, W, H, f["radius"])}<g clip-path="url(#round)">{wallpaper(W, H, t)}{menubar(W, f, t)}{body}</g>'
    return W, H, inner


IDS = r"round|bg|ba|bb|sh1|sh2"


def suffix_ids(s, sfx):
    """Make element ids unique when both themes live in one file."""
    s = re.sub(rf'id="({IDS})"', rf'id="\1-{sfx}"', s)
    return re.sub(rf'url\(#({IDS})\)', rf'url(#\1-{sfx})', s)


def svg(W, H, content):
    title = ALT
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H:.0f}" width="{W}" height="{H:.0f}" role="img" aria-label="{title}">'
            f'<title>{title}</title><style>{STYLE}</style>{content}</svg>\n')


def main(out, icon_dir):
    icons = load_icons(Path(icon_dir))
    d = Path(out)
    d.mkdir(parents=True, exist_ok=True)
    for theme, t in THEMES.items():
        W, H, inner = compose("desktop", t, icons)
        (d / f"desktop-{theme}.svg").write_text(svg(W, H, inner))
    # mobile: one file, light by default, dark via prefers-color-scheme inside the SVG
    groups = []
    for theme, t in THEMES.items():
        W, H, inner = compose("mobile", t, icons)
        groups.append(f'<g class="th-{theme}">{suffix_ids(inner, theme[0])}</g>')
    (d / "mobile.svg").write_text(svg(W, H, "".join(groups)))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
