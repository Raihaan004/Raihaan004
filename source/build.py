#!/usr/bin/env python3
"""Regenerates every SVG in ../assets.

    pip install fonttools brotli
    python3 build.py

Edit the text/colours below, re-run, commit the new SVGs. Fonts are subset woff2
files in ./fonts and get embedded in each SVG (GitHub blocks external fonts).
"""
import base64, math, os, re
import html as _html
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen

HERE = os.path.dirname(os.path.abspath(__file__))
FD = os.path.join(HERE, "fonts")
OUT = os.path.normpath(os.path.join(HERE, "..", "assets"))
os.makedirs(OUT, exist_ok=True)

C = dict(ink="#14100D", ink2="#1F1914", ink3="#2B231C", line="#3A3026",
         cream="#F5ECDC", soft="#D6CAB5", mute="#A79A85",
         gold="#F5A524", red="#EE5A3C", teal="#1DB5A4", pink="#F59BB0")
GOLD, RED, TEAL, PINK = C["gold"], C["red"], C["teal"], C["pink"]

# ------------------------------------------------------------------ fonts
FONTS = {
    "brico7": ("Bricolage", 700, "normal", "brico-700.woff2"),
    "brico8": ("Bricolage", 800, "normal", "brico-800.woff2"),
    "fr4": ("Fraunces", 400, "italic", "fraunces-400i.woff2"),
    "fr6": ("Fraunces", 600, "italic", "fraunces-600i.woff2"),
    "jb5": ("JBMono", 500, "normal", "jbmono-500.woff2"),
    "jb7": ("JBMono", 700, "normal", "jbmono-700.woff2"),
}
_tt = {}


def _font(k):
    if k not in _tt:
        _tt[k] = TTFont(os.path.join(FD, FONTS[k][3]))
    return _tt[k]


def tw(k, size, text):
    """Approximate rendered width of text (no kerning) - used for wrapping/layout."""
    f = _font(k)
    cmap, hmtx, upm = f.getBestCmap(), f["hmtx"], f["head"].unitsPerEm
    w = 0
    for ch in text:
        g = cmap.get(ord(ch))
        w += hmtx[g][0] if g else upm * 0.5
    return w * size / upm


def font_css(keys):
    out = ""
    for k in keys:
        fam, wt, st, fn = FONTS[k]
        b = base64.b64encode(open(os.path.join(FD, fn), "rb").read()).decode()
        out += (f"@font-face{{font-family:'{fam}';font-weight:{wt};font-style:{st};"
                f"src:url(data:font/woff2;base64,{b}) format('woff2')}}")
    return out


# ------------------------------------------------------------------ helpers
BASE = """
text{font-family:'Fraunces',Georgia,serif}
.b8{font-family:'Bricolage',sans-serif;font-weight:800}
.b7{font-family:'Bricolage',sans-serif;font-weight:700}
.f4{font-family:'Fraunces',Georgia,serif;font-style:italic;font-weight:400}
.f6{font-family:'Fraunces',Georgia,serif;font-style:italic;font-weight:600}
.m5{font-family:'JBMono',monospace;font-weight:500}
.m7{font-family:'JBMono',monospace;font-weight:700}
.fb{transform-box:fill-box;transform-origin:center}
@keyframes bob{0%,100%{transform:translateY(0)}50%{transform:translateY(-10px)}}
@keyframes bob2{0%,100%{transform:translateY(0)}50%{transform:translateY(9px)}}
@keyframes spin{to{transform:rotate(360deg)}}
@keyframes flow{from{stroke-dashoffset:1000}to{stroke-dashoffset:0}}
@keyframes dl{0%{stroke-dashoffset:1}12%{stroke-dashoffset:0}86%{stroke-dashoffset:0}100%{stroke-dashoffset:-1}}
@keyframes rise{from{opacity:0;transform:translateY(26px)}to{opacity:1;transform:none}}
@keyframes ripple{0%{transform:scale(1);opacity:.65}100%{transform:scale(2.3);opacity:0}}
@keyframes sway{0%,100%{transform:rotate(-3deg)}50%{transform:rotate(3deg)}}
@keyframes nudge{0%,100%{transform:translate(0,0)}50%{transform:translate(4px,-4px)}}
@keyframes nudgex{0%,100%{transform:translateX(0)}50%{transform:translateX(5px)}}
@keyframes hop{0%,100%{transform:translateY(0)}50%{transform:translateY(-8px)}}
@media (prefers-reduced-motion:reduce){*{animation:none!important}}
"""

_css, _seen = [], set()


def reset():
    _css.clear()
    _seen.clear()


def kf(name, body):
    if name not in _seen:
        _seen.add(name)
        _css.append(f"@keyframes {name}{{{body}}}")


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


# --- text -> outlines ---------------------------------------------------------
# SVGs shown through <img> can't rely on web fonts finishing loading (text can paint
# blank, and some browsers skip embedded fonts entirely). So every <text> is converted
# to glyph outlines here: identical rendering everywhere, zero font dependencies.
CLS = {"b8": "brico8", "b7": "brico7", "f4": "fr4", "f6": "fr6", "m5": "jb5", "m7": "jb7"}
CODE = {"brico7": "a", "brico8": "b", "fr4": "c", "fr6": "d", "jb5": "e", "jb7": "f"}
HLCOL = {"hgold": GOLD, "hteal": TEAL, "hred": RED, "hpink": PINK}
_glyphs = {}
_attr_re = re.compile(r'([\w:-]+)="([^"]*)"')
_text_re = re.compile(r"<text\b([^>]*)>(.*?)</text>", re.S)
_tspan_re = re.compile(r'<tspan class="(\w+)">(.*?)</tspan>', re.S)


def _glyph(fk, ch):
    key = (fk, ch)
    if key not in _glyphs:
        f = _font(fk)
        name = f.getBestCmap().get(ord(ch))
        if name is None:
            _glyphs[key] = (None, f["head"].unitsPerEm * 0.5)
        else:
            pen = SVGPathPen(f.getGlyphSet())
            f.getGlyphSet()[name].draw(pen)
            _glyphs[key] = (pen.getCommands() or None, f["hmtx"][name][0])
    return _glyphs[key]


def outline(body):
    used = {}

    def repl(m):
        a = dict(_attr_re.findall(m.group(1)))
        base = CLS[a.get("class", "f4")]
        size, ls = float(a["font-size"]), float(a.get("letter-spacing", 0))
        x, y = float(a.get("x", 0)), float(a.get("y", 0))
        content, runs, pos = m.group(2), [], 0
        for t in _tspan_re.finditer(content):
            if t.start() > pos:
                runs.append((_html.unescape(content[pos:t.start()]), base, None))
            runs.append((_html.unescape(t.group(2)), "fr6", HLCOL[t.group(1)]))
            pos = t.end()
        if pos < len(content):
            runs.append((_html.unescape(content[pos:]), base, None))
        total = 0.0
        for txt, fk, _ in runs:
            s = size / _font(fk)["head"].unitsPerEm
            total += sum(_glyph(fk, ch)[1] * s + ls for ch in txt)
        off = {"start": 0, "middle": -total / 2, "end": -total}[a.get("text-anchor", "start")]
        out, cx = [], 0.0
        for txt, fk, fill in runs:
            s = size / _font(fk)["head"].unitsPerEm
            uses, ux = [], 0.0
            for ch in txt:
                d, adv = _glyph(fk, ch)
                if d:
                    gid = f"{CODE[fk]}{ord(ch):x}"
                    used[gid] = d
                    uses.append(f'<use href="#{gid}" x="{ux:.0f}"/>')
                ux += adv + ls / s
            fa = f' fill="{fill}"' if fill else ""
            out.append(f'<g transform="translate({x + off + cx:.2f},{y:.2f}) scale({s:.5f},{-s:.5f})"{fa}>{"".join(uses)}</g>')
            cx += ux * s
        attrs = f' fill="{a.get("fill", "#000")}"'
        if "fill-opacity" in a:
            attrs += f' fill-opacity="{a["fill-opacity"]}"'
        inner = f"<g{attrs}>{''.join(out)}</g>"
        style = re.sub(r"white-space:\s*pre;?", "", a.get("style", "")).strip()
        return f'<g style="{style}">{inner}</g>' if style else inner

    body = _text_re.sub(repl, body)
    gdefs = "".join(f'<path id="{g}" d="{d}"/>' for g, d in used.items())
    return body, gdefs


def doc(W, H, fonts, body, defs="", label="", R=28):
    body, gdefs = outline(body)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
        f'viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="{esc(label)}">'
        f"<title>{esc(label)}</title>"
        f'<defs><clipPath id="clip"><rect width="{W}" height="{H}" rx="{R}"/></clipPath>{defs}{gdefs}</defs>'
        f"<style>{BASE}{''.join(_css)}</style>"
        f'<g clip-path="url(#clip)">{body}</g></svg>'
    )


def save(name, svg):
    with open(os.path.join(OUT, name), "w", encoding="utf-8") as f:
        f.write(svg)
    print(f"{name:22s}{len(svg) / 1024:7.1f} KB")


def smooth(pts):
    d = f"M{pts[0][0]:.1f} {pts[0][1]:.1f}"
    n = len(pts)
    for i in range(n - 1):
        p0 = pts[i - 1] if i > 0 else pts[i]
        p1, p2 = pts[i], pts[i + 1]
        p3 = pts[i + 2] if i + 2 < n else pts[i + 1]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        d += f"C{c1[0]:.1f} {c1[1]:.1f} {c2[0]:.1f} {c2[1]:.1f} {p2[0]:.1f} {p2[1]:.1f}"
    return d


def wave_pts(x0, x1, y, amp, period, phase=0.0, step=None, amp2=0.0, per2=None):
    step = step or period / 12
    per2 = per2 or period / 2
    pts, x = [], x0
    while x <= x1 + 0.001:
        yy = (y + amp * math.sin(2 * math.pi * x / period + phase)
              + amp2 * math.sin(2 * math.pi * x / per2 + phase * 1.7))
        pts.append((x, yy))
        x += step
    return pts


def wrap(text, fk, size, maxw):
    lines, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if cur and tw(fk, size, t) > maxw:
            lines.append(cur)
            cur = w
        else:
            cur = t
    if cur:
        lines.append(cur)
    return lines


def ribbon(W, H, y, amp, period, col, dur, phase=0.0, op=1.0, rev=False, amp2=0.0):
    pts = wave_pts(0, W + period, y, amp, period, phase, step=period / 12, amp2=amp2)
    d = smooth(pts) + f"L{W + period} {H + 6}L0 {H + 6}Z"
    a, b = ("-%dpx" % period, "0") if rev else ("0", "-%dpx" % period)
    name = f"dr{int(period)}{'r' if rev else ''}"
    kf(name, f"from{{transform:translateX({a})}}to{{transform:translateX({b})}}")
    return (f'<g style="animation:{name} {dur}s linear infinite">'
            f'<path d="{d}" fill="{col}" fill-opacity="{op}"/></g>')


def flow_lines(x0, x1, ytop, count, gap, amp, period, seed=0.0):
    cols, g = [GOLD, RED, TEAL, PINK], ""
    for i in range(count):
        y = ytop + i * gap
        pts = wave_pts(x0, x1, y, amp + (i % 4) * 7, period, seed + i * 0.42,
                       step=period / 14, amp2=amp * 0.35, per2=period / 2)
        d, col = smooth(pts), cols[i % 4]
        anim = "bob" if i % 2 else "bob2"
        g += (f'<g style="animation:{anim} {6 + i % 5}s ease-in-out {-i * 1.1:.1f}s infinite">'
              f'<path d="{d}" fill="none" stroke="{col}" stroke-opacity=".3" stroke-width="1.6"/>'
              f'<path d="{d}" pathLength="1000" fill="none" stroke="{col}" stroke-width="2.8" '
              f'stroke-linecap="round" stroke-dasharray="70 930" '
              f'style="animation:flow {9 + (i % 4) * 2}s linear {-i * 1.7:.1f}s infinite"/></g>')
    return g


def asterisk(r, col, sw=6, spokes=3):
    s = ""
    for k in range(spokes):
        a = math.pi * k / spokes + math.pi / 2
        dx, dy = r * math.cos(a), r * math.sin(a)
        s += f'<line x1="{-dx:.1f}" y1="{-dy:.1f}" x2="{dx:.1f}" y2="{dy:.1f}"/>'
    return (f'<g fill="none" stroke="{col}" stroke-width="{sw}" stroke-linecap="round">{s}</g>')


def spiral(r0, r1, turns, col, sw=4, dur=10, delay=0):
    n, pts = int(turns * 12), []
    for i in range(n + 1):
        t = i / n
        a, r = t * turns * 2 * math.pi, r0 + (r1 - r0) * t
        pts.append((r * math.cos(a), r * math.sin(a)))
    return (f'<path d="{smooth(pts)}" pathLength="1" stroke-dasharray="1" fill="none" stroke="{col}" '
            f'stroke-width="{sw}" stroke-linecap="round" style="animation:dl {dur}s ease-in-out {delay}s infinite"/>')


def zigzag(w, h, n, col, sw=4, dur=9, delay=0):
    pts = [(i * w / n, (h if i % 2 else 0)) for i in range(n + 1)]
    d = "M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in pts)
    return (f'<path d="{d}" pathLength="1" stroke-dasharray="1" fill="none" stroke="{col}" '
            f'stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round" '
            f'style="animation:dl {dur}s ease-in-out {delay}s infinite"/>')


def confetti(kind, col, size=9):
    if kind == "dot":
        return f'<circle r="{size * .7}" fill="{col}"/>'
    if kind == "ring":
        return f'<circle r="{size * .8}" fill="none" stroke="{col}" stroke-width="3"/>'
    if kind == "plus":
        return (f'<path d="M{-size} 0H{size}M0 {-size}V{size}" stroke="{col}" stroke-width="4" '
                f'stroke-linecap="round" fill="none"/>')
    return f'<rect x="{-size * .7}" y="{-size * .7}" width="{size * 1.4}" height="{size * 1.4}" rx="2" fill="{col}"/>'


def head(num, title, col, x=70, y=150, size=72, note=None, note_pos=None, note_col=None):
    w = tw("brico8", size, title) - 2 * len(title)
    s = (f'<text x="{x}" y="{y - size - 6}" class="m7" font-size="20" fill="{col}" letter-spacing="3">{num}</text>'
         f'<text x="{x}" y="{y}" class="b8" font-size="{size}" fill="{C["cream"]}" letter-spacing="-2">{esc(title)}</text>')
    pts = wave_pts(x, x + w, y + 24, 4.5, 34, step=8.5)
    s += (f'<path d="{smooth(pts)}" pathLength="1" stroke-dasharray="1" fill="none" stroke="{col}" '
          f'stroke-width="5" stroke-linecap="round" style="animation:dl 8s ease-in-out .2s infinite"/>')
    if note:
        nx, ny = note_pos or (x + w + 40, y - 18)
        s += (f'<g transform="translate({nx},{ny}) rotate(-5)"><text class="f4" font-size="26" '
              f'fill="{note_col or PINK}">{esc(note)}</text></g>')
    return s, w


GRAIN = ('<filter id="grain" x="0" y="0" width="100%" height="100%"><feTurbulence type="fractalNoise" '
         'baseFrequency=".85" numOctaves="2" seed="7" stitchTiles="stitch"/>'
         '<feColorMatrix type="saturate" values="0"/></filter>')
DOTS = (f'<pattern id="dots" width="26" height="26" patternUnits="userSpaceOnUse">'
        f'<circle cx="2" cy="2" r="1.2" fill="{C["line"]}"/></pattern>')


# ------------------------------------------------------------------ banner
def banner():
    reset()
    W, H = 1200, 480
    fonts = font_css(["brico8", "fr4", "fr6", "jb7"])
    nm, size, ls = "Raihaan", 196, -6
    nw = tw("brico8", size, nm) + ls * len(nm)
    nx, ny = 58, 292
    defs = ('<linearGradient id="lm" x1="0" x2="1" y1="0" y2="0"><stop offset=".28" stop-color="#fff" stop-opacity="0"/>'
            '<stop offset=".64" stop-color="#fff" stop-opacity=".55"/><stop offset="1" stop-color="#fff" stop-opacity="1"/></linearGradient>'
            f'<mask id="lmask"><rect width="{W}" height="{H}" fill="url(#lm)"/></mask>' + GRAIN)
    b = [f'<rect width="{W}" height="{H}" fill="{C["ink"]}"/>']
    b.append(f'<g mask="url(#lmask)">{flow_lines(-40, W + 40, 56, 11, 28, 24, 760)}</g>')

    # doodles on the right
    b.append(f'<g transform="translate(1116,60)"><g class="fb" style="animation:spin 26s linear infinite">{asterisk(38, GOLD, 6)}</g></g>')
    b.append(f'<g transform="translate(1108,318)">{spiral(4, 40, 3, PINK, 4, 11, .6)}</g>')
    b.append(f'<g transform="translate(884,388)">{zigzag(78, 16, 7, TEAL, 4, 9, 1.2)}</g>')
    conf = [(985, 52, "dot", TEAL, 0), (1160, 205, "plus", GOLD, 1.4), (938, 186, "sq", PINK, .6),
            (1162, 410, "ring", RED, 2.2), (868, 92, "plus", TEAL, 3), (1035, 232, "dot", RED, 1.1),
            (1010, 372, "sq", GOLD, 2.6)]
    for x, y, k, col, dl in conf:
        b.append(f'<g transform="translate({x},{y})"><g style="animation:hop {5 + dl:.1f}s ease-in-out {-dl}s infinite">{confetti(k, col)}</g></g>')

    # paper-cut ribbons
    b.append(ribbon(W, H, 434, 14, 600, PINK, 38, 0.0))
    b.append(ribbon(W, H, 446, 12, 400, GOLD, 26, 1.0))
    b.append(ribbon(W, H, 458, 10, 300, RED, 19, 2.1))
    b.append(ribbon(W, H, 470, 8, 240, TEAL, 14, 3.0, rev=True))

    # greeting + name
    b.append(f'<text x="62" y="112" class="f6" font-size="46" fill="{GOLD}" style="animation:rise .8s cubic-bezier(.2,.8,.2,1) .05s both">hi, I’m</text>')
    b.append(f'<g style="animation:rise 1s cubic-bezier(.2,.8,.2,1) .15s both"><text x="{nx}" y="{ny}" class="b8" '
             f'font-size="{size}" fill="{C["cream"]}" letter-spacing="{ls}">{nm}</text></g>')
    u1 = smooth([(nx + 4, ny + 32), (nx + nw * .18, ny + 23), (nx + nw * .4, ny + 33),
                 (nx + nw * .62, ny + 22), (nx + nw * .83, ny + 31), (nx + nw + 4, ny + 22)])
    u2 = smooth([(nx + nw * .1, ny + 48), (nx + nw * .33, ny + 41), (nx + nw * .58, ny + 50), (nx + nw * .8, ny + 42)])
    b.append(f'<path d="{u1}" pathLength="1" stroke-dasharray="1" fill="none" stroke="{GOLD}" stroke-width="11" '
             f'stroke-linecap="round" style="animation:dl 12s cubic-bezier(.6,0,.2,1) .7s infinite"/>')
    b.append(f'<path d="{u2}" pathLength="1" stroke-dasharray="1" fill="none" stroke="{RED}" stroke-width="5" '
             f'stroke-linecap="round" style="animation:dl 12s cubic-bezier(.6,0,.2,1) 1.1s infinite"/>')

    # handwritten note + arrow
    ex, ey = nx + nw + 16, 214
    b.append(f'<g transform="translate({nx + nw + 40},146) rotate(-5)"><text class="f4" font-size="27" fill="{PINK}" '
             f'style="animation:rise .8s ease-out 1.4s both">final-year CSE, Chennai</text></g>')
    arrow = (f"M{ex + 56:.1f} 172C{ex + 58:.1f} 204 {ex + 34:.1f} 222 {ex + 2:.1f} {ey + 6:.1f}"
             f"M{ex + 2:.1f} {ey + 6:.1f}l15 -3M{ex + 2:.1f} {ey + 6:.1f}l7 -14")
    b.append(f'<path d="{arrow}" pathLength="1" stroke-dasharray="1" fill="none" stroke="{PINK}" stroke-width="3.2" '
             f'stroke-linecap="round" stroke-linejoin="round" style="animation:dl 12s ease-in-out 1.6s infinite"/>')

    # rotating roles
    b.append(f'<text x="62" y="378" class="f4" font-size="38" fill="{C["soft"]}">i build</text>')
    roles = [("AI & ML systems", GOLD), ("full-stack products", TEAL), ("embedded software", PINK), ("developer tools", RED)]
    kf("swap", "0%{opacity:0;transform:translateY(14px)}4%{opacity:1;transform:translateY(0)}"
               "22%{opacity:1;transform:translateY(0)}26%{opacity:0;transform:translateY(-14px)}"
               "100%{opacity:0;transform:translateY(-14px)}")
    for i, (t, col) in enumerate(roles):
        w = tw("jb7", 24, t) + 46
        b.append(f'<g transform="translate(176,378)"><g style="opacity:{1 if i == 0 else 0};animation:swap 12s linear {i * 3}s infinite">'
                 f'<rect x="0" y="-36" width="{w:.0f}" height="54" rx="27" fill="{C["ink3"]}" stroke="{col}" stroke-width="2.5"/>'
                 f'<text x="23" y="0" class="m7" font-size="24" fill="{col}">{esc(t)}</text></g></g>')

    b.append(f'<rect width="{W}" height="{H}" filter="url(#grain)" opacity=".07"/>')
    return doc(W, H, fonts, "".join(b), defs, "Raihaan, final-year computer science student in Chennai. I build AI and ML systems, full-stack products, embedded software and developer tools.")


# ------------------------------------------------------------------ about
def rich_lines(segs, fk, bk, size, maxw):
    chars = [(ch, s) for t, s in segs for ch in t]
    toks, cur = [], []
    for ch, s in chars:
        if ch == " ":
            if cur:
                toks.append(cur)
                cur = []
        else:
            cur.append((ch, s))
    if cur:
        toks.append(cur)

    def runs(tok):
        out = []
        for ch, s in tok:
            if out and out[-1][1] == s:
                out[-1][0] += ch
            else:
                out.append([ch, s])
        return out

    space = tw(fk, size, " ")
    lines, line, w = [], [], 0
    for tok in toks:
        r = runs(tok)
        tkw = sum(tw(bk if s else fk, size, t) for t, s in r)
        if line and w + space + tkw > maxw:
            lines.append(line)
            line, w = [r], tkw
        else:
            w += (space if line else 0) + tkw
            line.append(r)
    if line:
        lines.append(line)
    return lines


BIO = [("Final-year ", None), ("Computer Science and Engineering", "gold"),
       (" student with experience in Software Engineering, Artificial Intelligence, Machine Learning, "
        "and cloud-based application development. Completed ", None),
       ("2 industry internships", "teal"), (", built ", None), ("10+ projects", "red"),
       (", participated in ", None), ("5+ hackathons", "pink"),
       (" with multiple winning positions, and contributed to research in ", None),
       ("Explainable AI (XAI)", "gold"),
       (". Skilled at developing intelligent applications, automation systems, and scalable software "
        "solutions that solve real-world problems while leading technical initiatives and collaborating "
        "in fast-paced environments.", None)]
BIO_TEXT = "".join(t for t, _ in BIO)


def number(text, size, cx, base, ink, rid, delay):
    """Odometer-style number: digits roll up from 0, other glyphs stay put."""
    pitch = 100
    cols = [(ch, tw("brico8", size, ch) - 1) for ch in text]
    total = sum(w for _, w in cols)
    x, out, defs = cx - total / 2, "", (f'<clipPath id="cl{rid}"><rect x="-20" y="{base - 70}" width="200" height="90"/></clipPath>')
    for ch, w in cols:
        mid = x + w / 2
        if ch.isdigit():
            steps = int(ch) if ch != "0" else 10
            N = steps * pitch
            kf(f"rl{steps}", f"0%{{transform:translateY(0);opacity:0}}"
                             f"4%{{transform:translateY(0);opacity:1;animation-timing-function:cubic-bezier(.2,.9,.2,1)}}"
                             f"26%{{transform:translateY(-{N}px)}}86%{{transform:translateY(-{N}px);opacity:1}}"
                             f"94%{{transform:translateY(-{N}px);opacity:0}}100%{{transform:translateY(-{N}px);opacity:0}}")
            digs = "".join(f'<text x="{mid:.1f}" y="{base + k * pitch}" text-anchor="middle" class="b8" '
                           f'font-size="{size}" fill="{ink}">{k % 10}</text>' for k in range(steps + 1))
            out += (f'<g clip-path="url(#cl{rid})"><g style="transform:translateY(-{N}px);'
                    f'animation:rl{steps} 10s linear {delay}s infinite">{digs}</g></g>')
        else:
            out += (f'<text x="{mid:.1f}" y="{base}" text-anchor="middle" class="b8" font-size="{size}" fill="{ink}">'
                    f'{esc(ch)}</text>')
        x += w
    return out, defs


def ticket(i, x, y, rot, col, text, l1, l2, delay, size=72):
    shape = ("M18 0H132A18 18 0 0 1 150 18V91A9 9 0 0 0 150 109V152A18 18 0 0 1 132 170H18A18 18 0 0 1 0 152"
             "V109A9 9 0 0 0 0 91V18A18 18 0 0 1 18 0Z")
    num, d = number(text, size, 75, 86, C["ink"], f"t{i}", delay)
    g = (f'<g transform="translate({x},{y}) rotate({rot} 75 85)"><g style="animation:{"bob" if i % 2 else "bob2"} {6 + i}s ease-in-out {-i * 1.3}s infinite">'
         f'<path d="{shape}" fill="{col}"/><path d="M16 100H134" stroke="{C["ink"]}" stroke-opacity=".4" stroke-width="2" stroke-dasharray="4 6"/>'
         f'<text x="16" y="29" class="m7" font-size="14" fill="{C["ink"]}" fill-opacity=".6" letter-spacing="1">No.0{i + 1}</text>'
         f'{num}'
         f'<text x="16" y="132" class="m7" font-size="15.5" fill="{C["ink"]}" letter-spacing="1">{l1}</text>'
         f'<text x="16" y="151" class="m5" font-size="14.5" fill="{C["ink"]}" fill-opacity=".75" letter-spacing=".5">{l2}</text>'
         f"</g></g>")
    return g, d


def about():
    reset()
    W, H = 1200, 692
    fonts = font_css(["brico8", "fr4", "fr6", "jb5", "jb7"])
    b = [f'<rect width="{W}" height="{H}" fill="{C["ink"]}"/>', f'<rect width="{W}" height="{H}" fill="url(#dots)" opacity=".75"/>']
    h, hw = head("01", "who i am", GOLD, note="the short version", note_pos=(520, 124))
    b.append(h)
    b.append(f'<g transform="translate(962,64)"><g class="fb" style="animation:spin 30s linear infinite">{asterisk(26, TEAL, 5)}</g></g>')

    size, lh = 25, 40
    lines = rich_lines(BIO, "fr4", "fr6", size, 690)
    t = ""
    for i, line in enumerate(lines):
        spans = []
        for tok in line:
            spans.append("".join(
                f'<tspan class="h{s}">{esc(txt)}</tspan>' if s else esc(txt) for txt, s in tok))
        t += f'<text x="70" y="{232 + i * lh}" class="f4" font-size="{size}" fill="{C["soft"]}" style="white-space:pre">{" ".join(spans)}</text>'
    b.append(t)
    hl = "".join(f".h{n}{{font-weight:600;fill:{c}}}" for n, c in [("gold", GOLD), ("teal", TEAL), ("red", RED), ("pink", PINK)])
    _css.append(hl)

    tk = [("2", "INDUSTRY", "INTERNSHIPS", GOLD, -2.5), ("10+", "PROJECTS", "BUILT", RED, 2),
          ("5+", "HACKATHONS", "MULTIPLE WINS", TEAL, 1.5), ("XAI", "RESEARCH", "CONTRIBUTOR", PINK, -1.5)]
    pos = [(808, 214), (980, 224), (808, 410), (980, 420)]
    defs = DOTS
    for i, ((txt, l1, l2, col, rot), (x, y)) in enumerate(zip(tk, pos)):
        g, d = ticket(i, x, y, rot, col, txt, l1, l2, i * .5, 72 if txt != "XAI" else 64)
        b.append(g)
        defs += d
    b.append(ribbon(W, H, 660, 6, 600, PINK, 40, 0.3))
    b.append(ribbon(W, H, 669, 5, 400, GOLD, 28, 1.2))
    b.append(ribbon(W, H, 677, 4, 300, RED, 21, 2.0))
    b.append(ribbon(W, H, 685, 3, 240, TEAL, 16, 3.1, rev=True))
    return doc(W, H, fonts, "".join(b), defs, "About Raihaan: " + BIO_TEXT)


# ------------------------------------------------------------------ trail
def trail():
    reset()
    W, H = 1200, 744
    fonts = font_css(["brico7", "brico8", "fr4", "fr6", "jb5", "jb7"])
    nodes = [(180, 496), (400, 356), (620, 496), (840, 356), (1020, 496)]
    data = [
        ("FINAL YEAR", "Computer Science & Engineering", "Rajalakshmi Institute of Technology, Anna University, Chennai", GOLD),
        ("INTERNSHIP", "AI on Azure", "Microsoft × Edunet Foundation", RED),
        ("INTERNSHIP", "AI Software Engineer", "Drivvize", TEAL),
        ("HACKATHONS", "5+ hackathons", "multiple winning positions", PINK),
        ("RESEARCH", "Explainable AI", "XHEP: XGBoost + SHAP for home energy prediction", GOLD),
    ]
    pts = [(-30, 590)] + nodes + [(1230, 590)]
    d = f"M{pts[0][0]} {pts[0][1]}"
    for a, c in zip(pts, pts[1:]):
        mx = (a[0] + c[0]) / 2
        d += f"C{mx} {a[1]} {mx} {c[1]} {c[0]} {c[1]}"
    defs = (DOTS + f'<linearGradient id="road" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="{W}" y2="0">'
            f'<stop offset="0" stop-color="{GOLD}"/><stop offset=".35" stop-color="{RED}"/>'
            f'<stop offset=".68" stop-color="{TEAL}"/><stop offset="1" stop-color="{PINK}"/></linearGradient>')
    b = [f'<rect width="{W}" height="{H}" fill="{C["ink"]}"/>', f'<rect width="{W}" height="{H}" fill="url(#dots)" opacity=".75"/>']
    h, _ = head("02", "the trail", RED, note="follow the line", note_pos=(440, 126), note_col=GOLD)
    b.append(h)
    # faint contours
    for k in range(5):
        p = smooth(wave_pts(-20, W + 20, 215 + k * 95, 30, 900, k * .9, step=90, amp2=10))
        b.append(f'<path d="{p}" fill="none" stroke="{C["line"]}" stroke-width="1.4" opacity=".55"/>')
    b.append(f'<path id="route" d="{d}" fill="none" stroke="{C["ink3"]}" stroke-width="28" stroke-linecap="round"/>')
    b.append(f'<path d="{d}" fill="none" stroke="url(#road)" stroke-width="10" stroke-linecap="round"/>')
    b.append(f'<path d="{d}" pathLength="1000" fill="none" stroke="#fff" stroke-opacity=".85" stroke-width="3" stroke-linecap="round" '
             f'stroke-dasharray="26 974" style="animation:flow 7s linear infinite"/>')
    b.append(f'<path d="{d}" pathLength="1000" fill="none" stroke="#fff" stroke-opacity=".6" stroke-width="3" stroke-linecap="round" '
             f'stroke-dasharray="14 986" style="animation:flow 11s linear -4s infinite"/>')
    for k, off in enumerate([0, -6, -12]):
        b.append(f'<circle r="7.5" fill="{C["cream"]}" stroke="{C["ink"]}" stroke-width="3"><animateMotion dur="18s" begin="{off}s" '
                 f'repeatCount="indefinite" rotate="auto"><mpath href="#route" xlink:href="#route"/></animateMotion></circle>')

    for i, ((x, y), (tag, title, sub, col)) in enumerate(zip(nodes, data)):
        up = y < 400
        tl = wrap(title, "brico7", 25, 250)
        sl = wrap(sub, "fr4", 20, 250)
        hgt = 14 + 12 + 30 * len(tl) + 6 + 25 * len(sl)
        top = (y - 48 - hgt) if up else (y + 52)
        cy = top + 12
        txt = f'<text x="{x}" y="{cy:.0f}" text-anchor="middle" class="m7" font-size="15" fill="{col}" letter-spacing="2">{tag}</text>'
        cy += 12 + 24
        for ln in tl:
            txt += f'<text x="{x}" y="{cy:.0f}" text-anchor="middle" class="b7" font-size="25" fill="{C["cream"]}">{esc(ln)}</text>'
            cy += 30
        cy += 2
        for ln in sl:
            txt += f'<text x="{x}" y="{cy:.0f}" text-anchor="middle" class="f4" font-size="20" fill="{C["mute"]}">{esc(ln)}</text>'
            cy += 25
        b.append(txt)
        b.append(f'<g transform="translate({x},{y})"><circle r="24" fill="none" stroke="{col}" stroke-width="2.5" class="fb" '
                 f'style="animation:ripple 3.6s ease-out {i * .7}s infinite"/>'
                 f'<circle r="25" fill="{C["ink"]}" stroke="{col}" stroke-width="5"/>'
                 f'<text y="5.5" text-anchor="middle" class="m7" font-size="16" fill="{col}">0{i + 1}</text></g>')
    return doc(W, H, fonts, "".join(b), defs, "Experience trail: final-year CSE at Rajalakshmi Institute of Technology, "
               "AI on Azure internship (Microsoft x Edunet Foundation), AI Software Engineer intern at Drivvize, "
               "5+ hackathons with multiple wins, and Explainable AI research (XHEP).")


# ------------------------------------------------------------------ toolbox
def toolbox():
    reset()
    W, H = 1200, 610
    fonts = font_css(["brico8", "fr4", "jb5", "jb7"])
    rows = [
        ("intelligence", ["Python", "Machine Learning", "Artificial Intelligence", "Explainable AI", "XGBoost", "SHAP", "Microsoft Azure", "Cloud Apps"], GOLD, 46, False),
        ("the build stack", ["FastAPI", "Next.js", "SQLite", "Tauri", "PyInstaller", "tree-sitter", "JWT Auth", "REST APIs"], TEAL, 58, True),
        ("close to the metal", ["C", "C++", "Embedded C", "DWARF / PDB", "pyelftools", "ELF", "WSL2", "Debugging"], RED, 40, False),
    ]
    defs = (DOTS + '<linearGradient id="em" x1="0" x2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/>'
            '<stop offset=".07" stop-color="#fff" stop-opacity="1"/><stop offset=".93" stop-color="#fff" stop-opacity="1"/>'
            f'<stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient><mask id="emask"><rect width="{W}" height="{H}" fill="url(#em)"/></mask>')
    b = [f'<rect width="{W}" height="{H}" fill="{C["ink"]}"/>', f'<rect width="{W}" height="{H}" fill="url(#dots)" opacity=".75"/>']
    h, _ = head("03", "the toolbox", TEAL, note="what I reach for", note_pos=(560, 126), note_col=PINK)
    b.append(h)
    b.append(f'<g transform="translate(1100,86)"><g class="fb" style="animation:spin 28s linear infinite">{asterisk(30, GOLD, 5)}</g></g>')
    ys = [292, 412, 532]
    for (label, items, col, dur, rev), cy in zip(rows, ys):
        b.append(f'<text x="70" y="{cy - 46}" class="f4" font-size="25" fill="{C["mute"]}">{esc(label)}</text>')
        x, chips = 0, ""
        for k, t in enumerate(items):
            w = tw("jb5", 20, t) + 54
            solid = k % 3 == 1
            chips += (f'<g transform="translate({x:.0f},0)"><rect y="-27" width="{w:.0f}" height="54" rx="27" '
                      f'fill="{col if solid else C["ink3"]}" stroke="{col}" stroke-width="2.5"/>'
                      f'<text x="{w / 2:.0f}" y="7" text-anchor="middle" class="m5" font-size="20" '
                      f'fill="{C["ink"] if solid else C["cream"]}">{esc(t)}</text></g>')
            x += w + 14
        setw = x
        reps = math.ceil((W + setw) / setw) + 1
        allc = "".join(f'<g transform="translate({r * setw:.0f},0)">{chips}</g>' for r in range(reps))
        name = f"mq{int(setw)}{'r' if rev else ''}"
        a, c = (f"-{setw:.0f}px", "0") if rev else ("0", f"-{setw:.0f}px")
        kf(name, f"from{{transform:translateX({a})}}to{{transform:translateX({c})}}")
        b.append(f'<g mask="url(#emask)"><g transform="translate(0,{cy})"><g style="animation:{name} {dur}s linear infinite">{allc}</g></g></g>')
    return doc(W, H, fonts, "".join(b), defs, "Toolbox: Python, machine learning, explainable AI, XGBoost, SHAP, Microsoft Azure, "
               "FastAPI, Next.js, SQLite, Tauri, tree-sitter, C, C++, Embedded C, DWARF and PDB debugging, WSL2.")


# ------------------------------------------------------------------ projects
def projects_head():
    reset()
    W, H = 1200, 196
    fonts = font_css(["brico8", "fr4", "jb7"])
    b = [f'<rect width="{W}" height="{H}" fill="{C["ink"]}"/>', f'<rect width="{W}" height="{H}" fill="url(#dots)" opacity=".75"/>']
    h, _ = head("04", "things i’ve built", PINK, y=140, note="tap a card, it opens the repo", note_pos=(620, 112), note_col=GOLD)
    b.append(h)
    b.append(f'<g transform="translate(1110,70)">{spiral(3, 30, 3, TEAL, 4, 9, .2)}</g>')
    return doc(W, H, fonts, "".join(b), DOTS, "Things I’ve built")


def card(fname, idx, cat, title, sub, desc, tags, col):
    reset()
    W, H = 600, 380
    fonts = font_css(["brico8", "fr4", "fr6", "jb5", "jb7"])
    defs = DOTS
    b = [f'<rect width="{W}" height="{H}" fill="{C["ink2"]}"/>', f'<rect width="{W}" height="{H}" fill="url(#dots)" opacity=".6"/>']
    b.append(f'<text x="340" y="330" class="b8" font-size="230" fill="{col}" fill-opacity=".05" letter-spacing="-8">{idx}</text>')
    label = f"{idx} · {cat}"
    lw = tw("jb7", 15, label) + 30 + len(label) * 1.2
    b.append(f'<g transform="translate(34,30)"><rect width="{lw:.0f}" height="30" rx="15" fill="{col}"/>'
             f'<text x="{lw / 2:.0f}" y="20" text-anchor="middle" class="m7" font-size="15" fill="{C["ink"]}" letter-spacing="1.2">{label}</text></g>')
    b.append(f'<g transform="translate(546,46)"><circle r="23" fill="none" stroke="{col}" stroke-width="2.5"/>'
             f'<g style="animation:nudge 2.4s ease-in-out infinite"><path d="M-8 8L8 -8M-8 -8H8V8" stroke="{col}" stroke-width="3.2" '
             f'stroke-linecap="round" stroke-linejoin="round" fill="none"/></g></g>')
    ts = 40
    while tw("brico8", ts, title) - ts * .03 * len(title) > 530:
        ts -= 2
    b.append(f'<text x="34" y="124" class="b8" font-size="{ts}" fill="{C["cream"]}" letter-spacing="-1">{esc(title)}</text>')
    b.append(f'<text x="34" y="158" class="f6" font-size="23" fill="{col}">{esc(sub)}</text>')
    for i, ln in enumerate(wrap(desc, "fr4", 20, 530)):
        b.append(f'<text x="34" y="{200 + i * 28}" class="f4" font-size="20" fill="{C["soft"]}">{esc(ln)}</text>')
    x = 34
    for t in tags:
        w = tw("jb5", 15.5, t) + 28
        b.append(f'<g transform="translate({x:.0f},308)"><rect width="{w:.0f}" height="28" rx="14" fill="none" stroke="{col}" stroke-opacity=".75" stroke-width="1.8"/>'
                 f'<text x="{w / 2:.0f}" y="19" text-anchor="middle" class="m5" font-size="15.5" fill="{C["cream"]}">{esc(t)}</text></g>')
        x += w + 10
    b.append(ribbon(W, H, 361, 6, 300, col, 16, 0.5, op=.55))
    b.append(ribbon(W, H, 369, 5, 200, col, 11, 1.8, op=1, rev=True))
    save(fname, doc(W, H, fonts, "".join(b), defs, f"{title}: {desc}", R=26))


# ------------------------------------------------------------------ contact / footer / buttons
def contact():
    reset()
    W, H = 1200, 380
    fonts = font_css(["brico8", "fr4", "fr6", "jb7"])
    defs = ('<linearGradient id="lm" x1="0" x2="1"><stop offset=".45" stop-color="#fff" stop-opacity="0"/>'
            f'<stop offset="1" stop-color="#fff" stop-opacity="1"/></linearGradient><mask id="lmask"><rect width="{W}" height="{H}" fill="url(#lm)"/></mask>' + DOTS)
    b = [f'<rect width="{W}" height="{H}" fill="{C["ink"]}"/>', f'<rect width="{W}" height="{H}" fill="url(#dots)" opacity=".75"/>']
    b.append(f'<g mask="url(#lmask)">{flow_lines(-40, W + 40, 40, 9, 34, 22, 700, 1.3)}</g>')
    h, _ = head("05", "say hello", GOLD)
    b.append(h)
    msg = ("Got a project, a hackathon team to fill, or an idea that needs building? "
           "I’d love to hear about it.")
    for i, ln in enumerate(wrap(msg, "fr4", 34, 640)):
        b.append(f'<text x="70" y="{238 + i * 48}" class="f4" font-size="34" fill="{C["soft"]}">{esc(ln)}</text>')
    b.append(f'<g transform="translate(1040,262)"><g class="fb" style="animation:spin 22s linear infinite">{asterisk(44, GOLD, 7)}</g></g>')
    b.append(f'<g transform="translate(1110,120)">{spiral(4, 34, 3, PINK, 4, 10, .5)}</g>')
    return doc(W, H, fonts, "".join(b), defs, "Say hello: reach out about a project, a hackathon team or an idea that needs building.")


def footer():
    reset()
    W, H = 1200, 230
    fonts = font_css(["brico8", "fr4", "fr6", "jb5"])
    b = [f'<rect width="{W}" height="{H}" fill="{C["ink"]}"/>']
    b.append(f'<text x="70" y="96" class="f6" font-size="46" fill="{C["cream"]}">thanks for stopping by.</text>')
    b.append(f'<text x="72" y="134" class="m5" font-size="18" fill="{C["mute"]}" letter-spacing="2.5">BUILT WITH CARE IN CHENNAI</text>')
    b.append(f'<g transform="translate(1100,80)"><g class="fb" style="animation:spin 24s linear infinite">{asterisk(30, TEAL, 5)}</g></g>')
    b.append(ribbon(W, H, 160, 14, 600, PINK, 38, 0.0))
    b.append(ribbon(W, H, 175, 12, 400, GOLD, 26, 1.0))
    b.append(ribbon(W, H, 190, 10, 300, RED, 19, 2.1))
    b.append(ribbon(W, H, 205, 8, 240, TEAL, 14, 3.0, rev=True))
    return doc(W, H, fonts, "".join(b), "", "Thanks for stopping by. Built with care in Chennai.")


def button(fname, label, col):
    reset()
    fonts = font_css(["jb7"])
    W, H = int(tw("jb7", 20, label) + 100), 60
    b = (f'<rect x="1.5" y="1.5" width="{W - 3}" height="{H - 3}" rx="28.5" fill="{C["ink"]}" stroke="{col}" stroke-width="3"/>'
         f'<text x="28" y="37" class="m7" font-size="20" fill="{C["cream"]}">{esc(label)}</text>'
         f'<circle cx="{W - 34}" cy="30" r="15" fill="{col}"/>'
         f'<g transform="translate({W - 34},30)"><g style="animation:nudgex 1.8s ease-in-out infinite">'
         f'<path d="M-6 0H6M1 -5L6 0L1 5" stroke="{C["ink"]}" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" fill="none"/></g></g>')
    save(fname, doc(W, H, fonts, b, "", f"{label} link", R=30))


if __name__ == "__main__":
    save("banner.svg", banner())
    save("about.svg", about())
    save("trail.svg", trail())
    save("toolbox.svg", toolbox())
    save("h-projects.svg", projects_head())
    card("card-xhep.svg", "01", "RESEARCH", "XHEP", "Explainable Home Energy Predictor",
         "Predicts smart-home energy use with XGBoost, then turns SHAP explanations into plain recommendations people can act on. Built on the REFIT dataset.",
         ["XGBoost", "SHAP", "REFIT"], GOLD)
    card("card-crash.svg", "02", "DEV TOOL", "Crash Debugger", "Crash backtracking for C, C++ and Embedded C",
         "Resolves crashes across platforms. Deterministic DWARF/PDB parsing maps raw addresses to source lines, then an AI layer explains what went wrong.",
         ["pyelftools", "FastAPI", "WSL2"], RED)
    card("card-diagram.svg", "03", "DEV TOOL", "Architecture Diagram Tool", "Offline, deterministic, multi-language",
         "Parses code with tree-sitter, sorts it into architectural layers with a rule engine, and flags circular dependencies, layering violations and god classes.",
         ["tree-sitter", "Next.js", "Tauri"], TEAL)
    card("card-requirements.svg", "04", "DEV TOOL", "Requirements Generator", "Offline, rule-based, no LLMs",
         "Reads engineering documents and sorts requirement statements into Functionality, Mechanism, Performance and Fault Management with a keyword-scoring engine.",
         ["FastAPI", "SQLite", "Tauri"], PINK)
    save("contact.svg", contact())
    save("footer.svg", footer())
    button("btn-email.svg", "Email me", GOLD)
    button("btn-linkedin.svg", "LinkedIn", TEAL)
    button("btn-portfolio.svg", "Portfolio", PINK)
