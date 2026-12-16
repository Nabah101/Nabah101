"""Generate the NavidOS desktop illustration (light/dark x desktop/mobile).

Usage: python3 tools/gen_desktop.py assets
Self-contained SVGs: no external fonts, images or scripts (GitHub embeds them as <img>).
"""
import sys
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
SESSION = {
    "desktop": [("whoami", ["Navid Bahrami, full-stack developer, Germany"]),
                ("cat workflow.txt", ["spec first, agents build, tests decide"])],
    "mobile": [("whoami", ["Navid Bahrami, full-stack", "developer, Germany"]),
               ("cat workflow.txt", ["spec first, agents build,", "tests decide"])],
}
FOLDERS = ["E-commerce", "Custom software", "Server security"]
STACK = [("Backend", "PHP, Python, FastAPI, PostgreSQL"),
         ("Frontend", "TypeScript, React, HTML, CSS"),
         ("Shops and CMS", "Shopware 6, WordPress"),
         ("Automation", "Docker, GitHub Actions, CI/CD")]
DOCK = ["terminal", "files", "editor", "browser", "mail"]

# Typing runs once: start, per-character step, pause before output, pause before next prompt.
T0, STEP, T_OUT_GAP, T_NEXT_GAP = 0.5, 0.08, 0.35, 0.45

STYLE = f"""
text {{ font-family: {SANS}; }}
.mono {{ font-family: {MONO}; }}
.k {{ animation: chr .01s linear both; }}
.show {{ animation: blk .01s linear both; }}
@keyframes chr {{ from {{ fill-opacity: 0; }} to {{ fill-opacity: 1; }} }}
@keyframes blk {{ from {{ opacity: 0; }} to {{ opacity: 1; }} }}
@media (prefers-reduced-motion: reduce) {{ .k, .show {{ animation: none !important; }} }}
"""

# Per-form metrics. pad = inner padding used by every window.
FORMS = {
    "desktop": dict(W=1000, bar=42, title=18, pad=24, mono=20, mono_lh=34, sans=18, sans_lh=32,
                    path=18, row=56, icon=36, mb=34, mfs=18, dock=48, dock_gap=14, dock_pad=12, radius=22),
    "mobile": dict(W=600, bar=56, title=26, pad=26, mono=26, mono_lh=40, sans=26, sans_lh=36,
                   path=24, row=74, icon=46, mb=56, mfs=26, dock=72, dock_gap=18, dock_pad=12, radius=28),
}


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


# ---------------- icons (own, generic) ----------------
def ic_folder(x, y, s, t):
    return (f'<rect x="{x:.1f}" y="{y+s*.08:.1f}" width="{s*.46:.1f}" height="{s*.3:.1f}" rx="{s*.07:.1f}" fill="{t["acc"]}" fill-opacity=".55"/>'
            f'<rect x="{x:.1f}" y="{y+s*.2:.1f}" width="{s:.1f}" height="{s*.68:.1f}" rx="{s*.1:.1f}" fill="{t["acc"]}"/>')


def glyph(kind, cx, cy, s, t):
    w = max(2.2, s * .07)
    g = f'fill="none" stroke="{t["acc"]}" stroke-width="{w:.1f}" stroke-linecap="round" stroke-linejoin="round"'
    h = s / 2
    if kind == "terminal":
        return (f'<rect x="{cx-h*.8:.1f}" y="{cy-h*.62:.1f}" width="{h*1.6:.1f}" height="{h*1.24:.1f}" rx="{s*.1:.1f}" {g}/>'
                f'<polyline points="{cx-h*.45:.1f},{cy-h*.2:.1f} {cx-h*.15:.1f},{cy+h*.05:.1f} {cx-h*.45:.1f},{cy+h*.3:.1f}" {g}/>'
                f'<line x1="{cx:.1f}" y1="{cy+h*.3:.1f}" x2="{cx+h*.4:.1f}" y2="{cy+h*.3:.1f}" {g}/>')
    if kind == "files":
        return ic_folder(cx - h * .8, cy - h * .7, s * .8, t)
    if kind == "editor":
        return (f'<polyline points="{cx-h*.25:.1f},{cy-h*.45:.1f} {cx-h*.7:.1f},{cy:.1f} {cx-h*.25:.1f},{cy+h*.45:.1f}" {g}/>'
                f'<polyline points="{cx+h*.25:.1f},{cy-h*.45:.1f} {cx+h*.7:.1f},{cy:.1f} {cx+h*.25:.1f},{cy+h*.45:.1f}" {g}/>'
                f'<line x1="{cx+h*.1:.1f}" y1="{cy-h*.55:.1f}" x2="{cx-h*.1:.1f}" y2="{cy+h*.55:.1f}" {g}/>')
    if kind == "browser":
        return (f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{h*.68:.1f}" {g}/>'
                f'<ellipse cx="{cx:.1f}" cy="{cy:.1f}" rx="{h*.3:.1f}" ry="{h*.68:.1f}" {g}/>'
                f'<line x1="{cx-h*.68:.1f}" y1="{cy:.1f}" x2="{cx+h*.68:.1f}" y2="{cy:.1f}" {g}/>')
    if kind == "mail":
        return (f'<rect x="{cx-h*.75:.1f}" y="{cy-h*.5:.1f}" width="{h*1.5:.1f}" height="{h:.1f}" rx="{s*.06:.1f}" {g}/>'
                f'<polyline points="{cx-h*.7:.1f},{cy-h*.42:.1f} {cx:.1f},{cy+h*.12:.1f} {cx+h*.7:.1f},{cy-h*.42:.1f}" {g}/>')
    return ""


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
    p = [frame(x, y, w, h, "Terminal", t, f, "sh2")]
    line, ts = 0, T0
    for n, (cmd, out) in enumerate(session):
        # the first prompt is visible from the start; later prompts appear when their turn comes
        cls, delay = ("mono", "") if n == 0 else ("mono show", f' style="animation-delay:{ts-.2:.2f}s"')
        typed = "".join(f'<tspan class="k" style="animation-delay:{ts+i*STEP:.2f}s">{esc(c)}</tspan>' for i, c in enumerate(cmd))
        p.append(f'<text class="{cls}"{delay} x="{bx}" y="{by+line*lh:.1f}" font-size="{fs}" xml:space="preserve">'
                 f'<tspan fill="{t["acc"]}" font-weight="600">{prompt}</tspan><tspan fill="{t["text"]}"> {typed}</tspan></text>')
        t_out = ts + len(cmd) * STEP + T_OUT_GAP
        for o in out:
            line += 1
            p.append(f'<text class="mono show" style="animation-delay:{t_out:.2f}s" x="{bx}" y="{by+line*lh:.1f}" font-size="{fs}" fill="{t["text"]}" xml:space="preserve">{esc(o)}</text>')
        line += 1
        ts = t_out + T_NEXT_GAP
    p.append(f'<text class="mono show" style="animation-delay:{ts-.2:.2f}s" x="{bx}" y="{by+line*lh:.1f}" font-size="{fs}" xml:space="preserve">'
             f'<tspan fill="{t["acc"]}" font-weight="600">{prompt}</tspan><tspan fill="{t["acc2"]}"> █</tspan></text>')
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


def stack(x, y, w, t, f, two_line):
    h = h_stack(f, two_line)
    fs, lh = f["sans"], f["sans_lh"]
    bx, by = x + f["pad"], y + f["bar"] + f["pad"] + fs * .75
    p = [frame(x, y, w, h, "Stack", t, f, "sh1")]
    for i, (label, val) in enumerate(STACK):
        if two_line:
            p.append(f'<text x="{bx}" y="{by+2*i*lh+i*f["pad"]*.5:.1f}" font-size="{fs}" font-weight="600" fill="{t["text"]}">{label}</text>')
            p.append(f'<text x="{bx}" y="{by+(2*i+1)*lh+i*f["pad"]*.5:.1f}" font-size="{fs}" fill="{t["muted"]}">{val}</text>')
        else:
            p.append(f'<text x="{bx}" y="{by+i*lh:.1f}" font-size="{fs}" xml:space="preserve"><tspan font-weight="600" fill="{t["text"]}">{label}:</tspan><tspan fill="{t["muted"]}"> {val}</tspan></text>')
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


def menubar(W, f, t):
    h, fs = f["mb"], f["mfs"]
    items = "".join(f'<text x="{h*.55+fs*7.4+i*fs*4.2:.1f}" y="{h/2+fs*.35:.1f}" font-size="{fs}" fill="{t["muted"]}">{m}</text>'
                    for i, m in enumerate(["Files", "View", "Help"]))
    r = W - h * .6
    search = (f'<circle cx="{r-3:.1f}" cy="{h/2-2:.1f}" r="{fs*.36:.1f}" fill="none" stroke="{t["muted"]}" stroke-width="1.8"/>'
              f'<line x1="{r+fs*.22:.1f}" y1="{h/2+fs*.2:.1f}" x2="{r+fs*.45:.1f}" y2="{h/2+fs*.43:.1f}" stroke="{t["muted"]}" stroke-width="1.8" stroke-linecap="round"/>')
    return (f'<rect width="{W}" height="{h}" fill="{t["win"]}" fill-opacity="{t["glass"]}"/>'
            + logo(h * .35, h * .22, h * .56, t)
            + f'<text x="{h*.55+fs*1.4:.1f}" y="{h/2+fs*.35:.1f}" font-size="{fs}" font-weight="700" fill="{t["text"]}">NavidOS</text>'
            + items + search)


def dock(cx, y, t, f):
    s, gap, pad = f["dock"], f["dock_gap"], f["dock_pad"]
    w = len(DOCK) * s + (len(DOCK) - 1) * gap + 2 * pad
    x0 = cx - w / 2
    p = [f'<g filter="url(#sh1)"><rect x="{x0:.1f}" y="{y:.1f}" width="{w}" height="{s+2*pad}" rx="{(s+2*pad)*.34:.1f}" fill="{t["win"]}" fill-opacity="{t["glass"]}"/></g>']
    for i, k in enumerate(DOCK):
        ix = x0 + pad + i * (s + gap)
        p.append(f'<rect x="{ix:.1f}" y="{y+pad:.1f}" width="{s}" height="{s}" rx="{s*.26:.1f}" fill="{t["win"]}" stroke="{t["line"]}"/>')
        p.append(glyph(k, ix + s / 2, y + pad + s / 2, s * .62, t))
    return "".join(p), s + 2 * pad


# ---------------- compositions ----------------
def compose(form, t):
    f = FORMS[form]
    W = f["W"]
    if form == "desktop":
        # back to front: Files, Stack, Terminal. The terminal only covers the empty
        # right edge of Files (folder names end well before x=300).
        fx, fy, fw = 36, 150, 330
        tx, ty, tw = 300, 96, 600
        sx, sw = 420, 470
        th = h_terminal(f, SESSION[form])
        sy = ty + th + 26
        win_f, _ = files(fx, fy, fw, t, f)
        win_s, sh = stack(sx, sy, sw, t, f, False)
        win_t, _ = terminal(tx, ty, tw, t, f, form)
        dock_y = sy + sh + 28
        _, dh = dock(W / 2, dock_y, t, f)
        H = dock_y + dh + 24
        body = win_f + win_s + win_t + dock(W / 2, dock_y, t, f)[0]
    else:
        m, gap = 24, 26
        w = W - 2 * m
        y = f["mb"] + gap
        win_t, th = terminal(m, y, w, t, f, form)
        y += th + gap
        win_f, fh = files(m, y, w, t, f)
        y += fh + gap
        win_s, sh = stack(m, y, w, t, f, True)
        y += sh + gap + 6
        win_d, dh = dock(W / 2, y, t, f)
        H = y + dh + 26
        body = win_t + win_f + win_s + win_d
    title = "NavidOS desktop: Navid Bahrami, full-stack developer, Germany"
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H:.0f}" width="{W}" height="{H:.0f}" role="img" aria-label="{title}">'
            f'<title>{title}</title><style>{STYLE}</style>{defs(t, W, H, f["radius"])}'
            f'<g clip-path="url(#round)">{wallpaper(W, H, t)}{menubar(W, f, t)}{body}</g></svg>\n')


def main(out):
    d = Path(out)
    d.mkdir(parents=True, exist_ok=True)
    for form in FORMS:
        for theme, t in THEMES.items():
            (d / f"{form}-{theme}.svg").write_text(compose(form, t))


if __name__ == "__main__":
    main(sys.argv[1])
