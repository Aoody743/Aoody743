#!/usr/bin/env python3
"""Build the profile README cards.

Outputs (assets/):
  hero.svg        static header (cover photo + NeoX outlines), built locally only
  dashboard.svg   every data panel in one image, refreshed daily
  social-*.svg    one clickable tile per link

Data comes from the GitHub GraphQL API. Auth: GITHUB_TOKEN (Actions) or `gh auth token` (local).
Brand icons are cached in assets/src/icons.json so daily runs need no icon CDN.
Standard library only.
"""
import base64, json, math, os, subprocess, urllib.request
from datetime import date, datetime, timedelta, timezone
from html import escape

USER = os.environ.get("PROFILE_USER", "Aoody743")
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
OUT = os.path.join(ROOT, "assets")
SRC = os.path.join(OUT, "src")

# ---- design tokens -------------------------------------------------------------
W = 840            # canvas width shared by every image
X0, X1 = 4, 836    # content edge (social tiles are inset 4px, so everything matches)
GAP = 16
PAD = 20

INK, MUTED, FAINT = "#0A1530", "#66748F", "#A3AFC6"
LINE, TILE, CARD = "#DCE4F2", "#F6F9FF", "#FFFFFF"
ACCENT, CYAN = "#2F6BFF", "#00C2E0"
HEAT = ["#EDF2FB", "#C3D5FF", "#86A9FF", "#4A7DFF", "#1F4FE0"]
LANG = ["#2F6BFF", "#00C2E0", "#7A5CFF", "#FFB020", "#FF5C8A", "#8C9BB8"]
MONO = "'JetBrains Mono','SF Mono',SFMono-Regular,ui-monospace,Menlo,Consolas,monospace"
SANS = "-apple-system,BlinkMacSystemFont,'Segoe UI','Inter',Helvetica,Arial,sans-serif"

DISPLAY_GRADE = "S+"   # cosmetic, shown as-is

# ---- content -------------------------------------------------------------------
STACK = [
    ("simple-icons:python", "Python"), ("simple-icons:cplusplus", "C++"), ("simple-icons:rust", "Rust"), ("simple-icons:typescript", "TypeScript"),
    ("simple-icons:javascript", "JavaScript"), ("simple-icons:php", "PHP"), ("simple-icons:html5", "HTML5"), ("simple-icons:swift", "Swift"),
    ("simple-icons:linux", "Linux"), ("mdi:debian", "Debian"), ("mdi:docker", "Docker"), ("simple-icons:nginx", "Nginx"),
    ("simple-icons:mysql", "MySQL"), ("simple-icons:git", "Git"), ("simple-icons:githubactions", "Actions"), ("simple-icons:visualstudiocode", "VS Code"),
    ("simple-icons:xcode", "Xcode"), ("simple-icons:apple", "macOS"), ("simple-icons:firefox", "Firefox"), ("simple-icons:figma", "Figma"),
    ("mdi:minecraft", "Minecraft"), ("simple-icons:cloudflare", "Cloudflare"), ("simple-icons:markdown", "Markdown"), ("simple-icons:youtube", "YouTube"),
]
AI = [
    ("lobe:openai", "ChatGPT", "OpenAI", "PLUS", None),
    ("lobe:claude", "Claude", "Anthropic", "PRO", "INDIRECT"),
    ("simple-icons:googlegemini", "Google AI", "Google", "PRO", None),
    ("lobe:grok", "Grok", "xAI", "PREMIUM", None),
    ("lobe:kiro", "Kiro", "AWS", "PRO", None),
]
DEVICES = [
    ("ph:laptop-thin", "simple-icons:apple", "MacBook Pro", "M1 Max · 16-inch", "LAPTOP"),
    ("ph:device-tablet-thin", "simple-icons:apple", "iPad Air", "M3 · 11-inch", "TABLET"),
    ("ph:device-mobile-thin", "simple-icons:apple", "iPhone Air", "Ultra-thin", "PHONE"),
    ("ph:camera-thin", "simple-icons:nikon", "Nikon Zf", "Full-frame mirrorless", "CAMERA"),
]
PROFILE = [
    ("alias", "Aoody · AoodyConcorde"), ("role", "High school student, designer"), ("based", "China · UTC+8"),
    ("builds", "Something new"), ("locate", "Underwater"), ("motto", "Inspire endless"),
]
SOCIAL = [
    ("x", "simple-icons:x", "X", "@AoodyConcorde"),
    ("youtube", "simple-icons:youtube", "YouTube", "@AoodyConcorde"),
    ("web", "ph:globe-bold", "Website", "aoodyconcor.de"),
    ("github", "simple-icons:github", "GitHub", "@Aoody743"),
    ("mail", "ph:envelope-simple-bold", "Mail", "743@743.world"),
]

# ---- data ----------------------------------------------------------------------
QUERY = """
query($login:String!){ user(login:$login){
  createdAt followers{totalCount} pullRequests{totalCount} issues{totalCount}
  repositories(ownerAffiliations:OWNER,isFork:false,privacy:PUBLIC,first:100){
    totalCount nodes{ stargazerCount languages(first:6,orderBy:{field:SIZE,direction:DESC}){ edges{size node{name}} } } }
  contributionsCollection{ totalCommitContributions
    contributionCalendar{ totalContributions weeks{ contributionDays{ date contributionCount } } } }
}}"""


def token():
    return os.environ.get("GITHUB_TOKEN") or subprocess.check_output(["gh", "auth", "token"], text=True).strip()


def fetch():
    body = json.dumps({"query": QUERY, "variables": {"login": USER}}).encode()
    req = urllib.request.Request("https://api.github.com/graphql", body,
                                 {"Authorization": f"bearer {token()}", "Content-Type": "application/json"})
    res = json.load(urllib.request.urlopen(req, timeout=30))
    if "errors" in res:
        raise SystemExit(f"GraphQL error: {res['errors']}")
    return res["data"]["user"]


# ---- icons ---------------------------------------------------------------------
# key = "<iconify-prefix>:<name>" (api.iconify.design) or "lobe:<name>" (lobehub AI logos).
# Fetched once, then cached in assets/src/icons.json so daily runs never hit an icon CDN.
LOBE = "https://cdn.jsdelivr.net/npm/@lobehub/icons-static-svg@1/icons/{}.svg"
_cache_path = os.path.join(SRC, "icons.json")
_cache = json.load(open(_cache_path)) if os.path.exists(_cache_path) else {}


def icon_src(key):
    if key not in _cache:
        import re
        prefix, name = key.split(":", 1)
        url = LOBE.format(name) if prefix == "lobe" else f"https://api.iconify.design/{prefix}/{name}.svg"
        req = urllib.request.Request(url, headers={"User-Agent": "profile-cards/1.0"})
        txt = urllib.request.urlopen(req, timeout=20).read().decode()
        vb = re.search(r'viewBox="([^"]+)"', txt).group(1)
        inner = re.sub(r"<title>.*?</title>", "", re.sub(r"^.*?<svg[^>]*>|</svg>\s*$", "", txt, flags=re.S))
        rule = re.search(r'<svg[^>]*fill-rule="([^"]+)"', txt)
        _cache[key] = {"viewBox": vb, "body": inner, "rule": rule.group(1) if rule else "nonzero"}
    return _cache[key]


def icon(key, x, y, size, color=INK):
    i = icon_src(key)
    return (f'<svg x="{x:.1f}" y="{y:.1f}" width="{size}" height="{size}" viewBox="{i["viewBox"]}" '
            f'fill="{color}" color="{color}" fill-rule="{i.get("rule", "nonzero")}">{i["body"]}</svg>')


# ---- primitives ----------------------------------------------------------------
def t(x, y, s, size=11, fill=INK, font=MONO, weight=400, anchor="start", ls=0, extra=""):
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-family="{font}" font-size="{size}" font-weight="{weight}" '
            f'fill="{fill}" text-anchor="{anchor}" letter-spacing="{ls}"{extra}>{escape(str(s))}</text>')


def brackets(x, y, w, h, color=ACCENT, n=12, sw=2):
    return (f'<path d="M{x} {y+n}V{y}H{x+n}M{x+w-n} {y+h}H{x+w}V{y+h-n}" fill="none" stroke="{color}" '
            f'stroke-width="{sw}"/>')


def panel(x, y, w, h, idx, title, meta=""):
    o = f'<rect x="{x+.5}" y="{y+.5}" width="{w-1}" height="{h-1}" fill="{CARD}" stroke="{LINE}"/>'
    o += brackets(x, y, w, h)
    o += t(x + PAD, y + 26, idx, 11, ACCENT, weight=700, ls=1)
    o += f'<rect x="{x+PAD+24}" y="{y+18}" width="1" height="11" fill="{LINE}"/>'
    o += t(x + PAD + 34, y + 26, title, 11, INK, weight=600, ls=2.2)
    if meta:
        o += t(x + w - PAD, y + 26, meta, 10, MUTED, anchor="end", ls=1)
    o += f'<line x1="{x+PAD}" x2="{x+w-PAD}" y1="{y+42.5}" y2="{y+42.5}" stroke="{LINE}"/>'
    return o


HEAD = 58  # panel header height incl. gap above content


def tile(x, y, w, h, fill=TILE, accent=True):
    o = f'<rect x="{x+.5:.1f}" y="{y+.5:.1f}" width="{w-1:.1f}" height="{h-1:.1f}" fill="{fill}" stroke="{LINE}"/>'
    if accent:
        o += f'<path d="M{x:.1f} {y+7:.1f}V{y:.1f}H{x+7:.1f}" fill="none" stroke="{ACCENT}" stroke-width="1.5"/>'
    return o


def cols(n, x, w, gap=8):
    cw = (w - gap * (n - 1)) / n
    return [(x + i * (cw + gap), cw) for i in range(n)]


def chip(x, y, label, solid=True):
    w = 12 + 6.6 * len(label)
    if solid:
        return (f'<rect x="{x:.1f}" y="{y}" width="{w:.1f}" height="18" fill="{ACCENT}"/>'
                + t(x + w / 2, y + 12.6, label, 9.5, "#FFFFFF", weight=700, anchor="middle", ls=1.2), w)
    return (f'<rect x="{x+.5:.1f}" y="{y+.5}" width="{w-1:.1f}" height="17" fill="none" stroke="{FAINT}"/>'
            + t(x + w / 2, y + 12.6, label, 9.5, MUTED, anchor="middle", ls=1.2), w)


def doc(w, h, body, label):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
            f'role="img" aria-label="{escape(label)}">{body}</svg>')


# ---- sections --------------------------------------------------------------------
IW = X1 - X0          # panel width
CX, CW = X0 + PAD, IW - 2 * PAD   # content x / width


def sec_stats(y, d):
    h = HEAD + 160 + PAD
    o = panel(X0, y, IW, h, "01", "SYS.STATS", "GITHUB · PUBLIC")
    top = y + HEAD
    # rank gauge
    rw = 196
    o += tile(CX, top, rw, 160)
    gx, gy, r = CX + rw / 2, top + 70, 44
    circ = 2 * math.pi * r
    o += f'<circle cx="{gx}" cy="{gy}" r="{r}" fill="none" stroke="{LINE}" stroke-width="6"/>'
    o += (f'<circle cx="{gx}" cy="{gy}" r="{r}" fill="none" stroke="{ACCENT}" stroke-width="6" '
          f'stroke-dasharray="{circ*.99:.1f} {circ:.1f}" transform="rotate(-90 {gx} {gy})"/>')
    for k in range(24):
        a = k / 24 * 2 * math.pi
        x1, y1 = gx + (r + 8) * math.cos(a), gy + (r + 8) * math.sin(a)
        x2, y2 = gx + (r + 11) * math.cos(a), gy + (r + 11) * math.sin(a)
        o += f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{FAINT}" stroke-width="1"/>'
    o += t(gx, gy + 12, DISPLAY_GRADE, 34, INK, SANS, 700, "middle", -1)
    o += t(gx, top + 146, "RANK · TOP 1%", 9.5, MUTED, anchor="middle", ls=1.6)
    # metrics
    mx, mw = CX + rw + 8, CW - rw - 8
    items = [("COMMITS · 1Y", d["commits"]), ("PULL REQUESTS", d["prs"]), ("STARS EARNED", d["stars"]),
             ("PUBLIC REPOS", d["repos"]), ("FOLLOWERS", d["followers"]), ("ISSUES", d["issues"])]
    for i, (lab, val) in enumerate(items):
        (x, w) = cols(3, mx, mw)[i % 3]
        ty = top + (i // 3) * 84
        o += tile(x, ty, w, 76, accent=False)
        o += f'<rect x="{x:.1f}" y="{ty}" width="2" height="76" fill="{ACCENT}"/>'
        o += t(x + 18, ty + 42, f"{val:,}", 28, INK, SANS, 650, ls=-.5)
        o += t(x + 18, ty + 62, lab, 9.5, MUTED, ls=1.6)
    return o, h


def sec_stack(y):
    rows = math.ceil(len(STACK) / 8)
    th = 84
    h = HEAD + rows * th + (rows - 1) * 8 + PAD
    o = panel(X0, y, IW, h, "02", "TECH.STACK", f"{len(STACK)} MODULES")
    for i, (key, label) in enumerate(STACK):
        x, w = cols(8, CX, CW)[i % 8]
        ty = y + HEAD + (i // 8) * (th + 8)
        o += tile(x, ty, w, th)
        o += icon(key, x + w / 2 - 14, ty + 16, 28)
        o += t(x + w / 2, ty + th - 14, label, 10, INK, anchor="middle")
    return o, h


def sec_ai(y):
    th = 136
    h = HEAD + th + PAD
    o = panel(X0, y, IW, h, "03", "AI.SUBSCRIPTIONS", f"{len(AI)} ACTIVE")
    for (key, name, vendor, plan, note), (x, w) in zip(AI, cols(len(AI), CX, CW)):
        ty = y + HEAD
        o += tile(x, ty, w, th)
        o += icon(key, x + 18, ty + 18, 30)
        o += f'<circle cx="{x+w-18:.1f}" cy="{ty+20}" r="3" fill="{CYAN}"/>'
        o += t(x + 18, ty + 74, name, 16, INK, SANS, 650)
        o += t(x + 18, ty + 90, vendor.upper(), 9, MUTED, ls=1.6)
        c, cw_ = chip(x + 18, ty + th - 30, plan)
        o += c
        if note:
            o += chip(x + 18 + cw_ + 6, ty + th - 30, note, solid=False)[0]
    return o, h


def sec_devices(y):
    th = 148
    h = HEAD + th + PAD
    o = panel(X0, y, IW, h, "04", "HARDWARE", f"{len(DEVICES)} DEVICES")
    for (dev, brand, name, spec, kind), (x, w) in zip(DEVICES, cols(len(DEVICES), CX, CW)):
        ty = y + HEAD
        o += tile(x, ty, w, th)
        o += t(x + 18, ty + 24, kind, 9, MUTED, ls=1.8)
        bs = 14 if "apple" in brand else 30
        o += icon(brand, x + w - 16 - bs, ty + 24 - (bs * .78 if bs == 14 else bs * .62), bs, FAINT)
        o += icon(dev, x + 12, ty + 30, 60, INK)
        o += f'<line x1="{x+18:.1f}" x2="{x+w-18:.1f}" y1="{ty+94.5}" y2="{ty+94.5}" stroke="{LINE}"/>'
        o += t(x + 18, ty + 118, name, 16, INK, SANS, 650)
        o += t(x + 18, ty + 136, spec, 10.5, ACCENT, ls=.4)
    return o, h


def streaks(days):
    days = sorted(days, key=lambda d: d["date"])
    longest = cur = 0
    for d in days:
        cur = cur + 1 if d["contributionCount"] else 0
        longest = max(longest, cur)
    current, i = 0, len(days) - 1
    if i >= 0 and days[i]["contributionCount"] == 0:
        i -= 1  # today may still be empty
    while i >= 0 and days[i]["contributionCount"]:
        current += 1
        i -= 1
    return current, longest


def sec_activity(y, d):
    weeks = d["weeks"]
    days = [x for wk in weeks for x in wk["contributionDays"]]
    cur, longest = streaks(days)
    best = max(days, key=lambda x: x["contributionCount"])
    active = sum(1 for x in days if x["contributionCount"])
    left = 30
    pitch = (CW - left) / len(weeks)
    cell = pitch - 3
    grid_h = 7 * pitch
    h = HEAD + 64 + 14 + 18 + grid_h + 34 + PAD
    o = panel(X0, y, IW, h, "05", "ACTIVITY", "LAST 365 DAYS")
    top = y + HEAD
    summary = [("CONTRIBUTIONS", f'{d["total"]:,}'), ("CURRENT STREAK", f"{cur} d"),
               ("LONGEST STREAK", f"{longest} d"), ("ACTIVE DAYS", f"{active}")]
    for (lab, val), (x, w) in zip(summary, cols(4, CX, CW)):
        o += tile(x, top, w, 64, accent=False)
        o += t(x + 16, top + 32, val, 22, INK, SANS, 650, ls=-.3)
        o += t(x + 16, top + 50, lab, 9, MUTED, ls=1.6)
    gy = top + 64 + 14 + 18
    gx = CX + left
    starts, last_m = [], None
    for i, wk in enumerate(weeks):
        m = date.fromisoformat(wk["contributionDays"][-1]["date"]).month
        if m != last_m:
            starts.append((i, m))
            last_m = m
    for j, (i, m) in enumerate(starts):
        nxt = starts[j + 1][0] if j + 1 < len(starts) else len(weeks)
        if nxt - i >= 3:
            o += t(gx + i * pitch, gy - 8, date(2000, m, 1).strftime("%b").upper(), 9, MUTED, ls=1)
    for r, lab in ((1, "MON"), (3, "WED"), (5, "FRI")):
        o += t(CX, gy + r * pitch + cell - 1.5, lab, 8.5, FAINT, ls=.6)
    mx = max(x["contributionCount"] for x in days) or 1
    for i, wk in enumerate(weeks):
        for dd in wk["contributionDays"]:
            n = dd["contributionCount"]
            lv = 0 if n == 0 else min(4, 1 + int(3.999 * n / mx))
            row = date.fromisoformat(dd["date"]).isoweekday() % 7
            o += (f'<rect x="{gx+i*pitch:.1f}" y="{gy+row*pitch:.1f}" width="{cell:.1f}" height="{cell:.1f}" '
                  f'fill="{HEAT[lv]}"/>')
    ly = gy + grid_h + 20
    o += t(CX, ly, f'PEAK {best["contributionCount"]} ON {best["date"]}', 9, MUTED, ls=1.2)
    lx = X1 - PAD - 5 * 14 - 36
    o += t(lx - 8, ly, "LESS", 9, MUTED, anchor="end", ls=1.2)
    for k, c in enumerate(HEAT):
        o += f'<rect x="{lx+k*14}" y="{ly-9}" width="10" height="10" fill="{c}"/>'
    o += t(lx + 5 * 14 + 4, ly, "MORE", 9, MUTED, ls=1.2)
    return o, h


def sec_split(y, d):
    gap = GAP
    pw = (IW - gap) / 2
    rows = 6
    h = HEAD + 12 + 22 + rows * 26 + PAD - 6
    # languages
    tot = d["langs"]
    top_l = sorted(tot.items(), key=lambda kv: -kv[1])[:6]
    s = sum(v for _, v in top_l) or 1
    o = panel(X0, y, pw, h, "06", "LANGUAGES", "BY BYTES")
    lx, lw = X0 + PAD, pw - 2 * PAD
    by = y + HEAD
    acc = 0
    for i, (name, v) in enumerate(top_l):
        seg = lw * v / s
        o += f'<rect x="{lx+acc:.1f}" y="{by}" width="{max(seg-2,1):.1f}" height="12" fill="{LANG[i]}"/>'
        acc += seg
    for i, (name, v) in enumerate(top_l):
        ry = by + 12 + 30 + i * 26
        o += f'<rect x="{lx}" y="{ry-8}" width="8" height="8" fill="{LANG[i]}"/>'
        o += t(lx + 16, ry, name, 11, INK)
        bx, bw = lx + 136, lw - 136 - 48
        o += f'<rect x="{bx}" y="{ry-6}" width="{bw:.1f}" height="4" fill="{TILE}" stroke="{LINE}" stroke-width=".5"/>'
        o += f'<rect x="{bx}" y="{ry-6}" width="{bw*v/top_l[0][1]:.1f}" height="4" fill="{LANG[i]}"/>'
        o += t(lx + lw, ry, f"{100*v/s:.1f}%", 11, MUTED, anchor="end")
    # profile
    px = X0 + pw + gap
    o += panel(px, y, pw, h, "07", "PROFILE.DAT", f"SINCE {d['since']}")
    kx, kw = px + PAD, pw - 2 * PAD
    for i, (k, v) in enumerate(PROFILE):
        ry = by + 14 + i * 31.6
        o += t(kx, ry, k.upper(), 9.5, ACCENT, ls=1.6)
        o += t(kx + 76, ry, v, 12, INK, SANS, 500)
        o += (f'<line x1="{kx}" x2="{kx+kw}" y1="{ry+9.5}" y2="{ry+9.5}" stroke="{LINE}" '
              f'stroke-dasharray="2 3"/>')
    return o, h


def dashboard(d):
    y, parts = 0, []
    for fn in (lambda y: sec_stats(y, d), sec_stack, sec_ai, sec_devices,
               lambda y: sec_activity(y, d), lambda y: sec_split(y, d)):
        o, h = fn(y)
        parts.append(o)
        y += h + GAP
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    parts.append(f'<circle cx="{X0+4}" cy="{y+6}" r="3" fill="{CYAN}"/>')
    parts.append(t(X0 + 14, y + 9.5, f"AUTO-SYNCED DAILY · LAST RUN {stamp}", 9.5, MUTED, ls=1.4))
    parts.append(t(X1, y + 9.5, f"github.com/{USER}", 9.5, FAINT, anchor="end", ls=1))
    return doc(W, y + 16, "".join(parts), f"{USER} GitHub dashboard")


# ---- NeoX outlines (hero only) ---------------------------------------------------
# The hero is static, so it is built locally where NeoX is installed. Text is turned into
# plain vector outlines: no font file is shipped, and GitHub shows the exact typeface.
FONT_DIR = os.path.expanduser("~/Library/Fonts")
NEOX = {"display": "NeoXDisplay1.4-Bold.ttf", "text": "NeoXText1.4-Medium.ttf", "light": "NeoXText1.4-Regular.ttf"}
_fonts = {}


def have_neox():
    return all(os.path.exists(os.path.join(FONT_DIR, f)) for f in NEOX.values())


def outline(text, face, size, x, y, fill="#FFFFFF", ls=0.0, anchor="start", opacity=1.0):
    from fontTools.ttLib import TTFont
    from fontTools.pens.svgPathPen import SVGPathPen
    from fontTools.pens.transformPen import TransformPen
    if face not in _fonts:
        _fonts[face] = TTFont(os.path.join(FONT_DIR, NEOX[face]))
    f = _fonts[face]
    cmap, gs, hmtx = f.getBestCmap(), f.getGlyphSet(), f["hmtx"]
    k = size / f["head"].unitsPerEm
    names = [cmap.get(ord(c), ".notdef") for c in text]
    width = sum(hmtx[n][0] * k for n in names) + ls * (len(names) - 1)
    cx = x - width if anchor == "end" else x - width / 2 if anchor == "middle" else x
    pen = SVGPathPen(gs)
    for n in names:
        gs[n].draw(TransformPen(pen, (k, 0, 0, -k, cx, y)))
        cx += hmtx[n][0] * k + ls
    op = f' fill-opacity="{opacity}"' if opacity < 1 else ""
    return f'<path d="{pen.getCommands()}" fill="{fill}"{op}/>'


def hero():
    h = 300
    img = base64.b64encode(open(os.path.join(SRC, "cover.jpg"), "rb").read()).decode()
    n = 14
    clip = f"M{X0} 0H{X1-n}L{X1} {n}V{h}H{X0+n}L{X0} {h-n}Z"
    o = ('<defs>'
         f'<clipPath id="c"><path d="{clip}"/></clipPath>'
         '<linearGradient id="g" x1="0" x2="1" y1="0" y2="0">'
         '<stop offset="0" stop-color="#050A22" stop-opacity=".9"/>'
         '<stop offset=".55" stop-color="#050A22" stop-opacity=".35"/>'
         '<stop offset="1" stop-color="#050A22" stop-opacity="0"/></linearGradient>'
         '<linearGradient id="b" x1="0" x2="0" y1="0" y2="1">'
         '<stop offset="0" stop-color="#050A22" stop-opacity="0"/>'
         '<stop offset="1" stop-color="#050A22" stop-opacity=".8"/></linearGradient>'
         '<pattern id="p" width="24" height="24" patternUnits="userSpaceOnUse">'
         '<path d="M24 0H0V24" fill="none" stroke="#FFFFFF" stroke-opacity=".07"/></pattern>'
         '</defs>')
    o += '<g clip-path="url(#c)">'
    o += (f'<image href="data:image/jpeg;base64,{img}" x="{X0}" y="-150" width="{IW}" height="{IW*1140/2032:.0f}" '
          'preserveAspectRatio="xMidYMid slice"/>')
    o += f'<rect x="{X0}" y="0" width="{IW}" height="{h}" fill="url(#g)"/>'
    o += f'<rect x="{X0}" y="{h-110}" width="{IW}" height="110" fill="url(#b)"/>'
    o += f'<rect x="{X0}" y="0" width="{IW}" height="{h}" fill="url(#p)"/>'
    o += '</g>'
    o += brackets(X0, 0, IW, h, "#FFFFFF", 16, 2)
    # top bar
    o += outline("743 WORLD", "text", 12, X0 + 28, 36, ls=2.6)
    o += outline("PROFILE", "light", 12, X0 + 128, 36, ls=2.6, opacity=.6)
    o += (f'<circle cx="{X1-136}" cy="31.5" r="3.5" fill="{CYAN}">'
          '<animate attributeName="opacity" values="1;.3;1" dur="2s" repeatCount="indefinite"/></circle>')
    o += outline("SYS ONLINE", "text", 12, X1 - 28, 36, ls=2.6, anchor="end")
    # title
    o += outline("Inspire Endless", "display", 64, X0 + 26, 152, ls=-1.2)
    o += (f'<rect x="{X0+28+ 0}" y="172" width="44" height="3" fill="{CYAN}"/>')
    o += outline("HIGH SCHOOL STUDENT  \u00b7  DESIGNER", "text", 12.5, X0 + 86, 178, ls=2.4, opacity=.85)
    # meta row
    meta = [("BASED IN", "China"), ("BUILDS", "Something new"), ("LOCATE", "Underwater")]
    sx, sw = X0 + 28, (IW - 56) / 3
    o += f'<line x1="{sx}" x2="{X1-28}" y1="228.5" y2="228.5" stroke="#FFFFFF" stroke-opacity=".25"/>'
    for i, (k, v) in enumerate(meta):
        x = sx + i * sw
        if i:
            o += f'<line x1="{x-16:.1f}" x2="{x-16:.1f}" y1="244" y2="278" stroke="#FFFFFF" stroke-opacity=".2"/>'
        o += outline(k, "text", 9.5, x, 254, ls=2.2, opacity=.6)
        o += outline(v, "text", 18, x, 277, ls=.1)
    return doc(W, h, o, "743 World Profile. Inspire Endless.")


def social_tile(key, name, handle):
    w, h = 168, 60
    x0, w0 = 4, 160
    o = f'<rect x="{x0+.5}" y=".5" width="{w0-1}" height="{h-1}" fill="{CARD}" stroke="{LINE}"/>'
    o += brackets(x0, 0, w0, h, ACCENT, 8, 1.5)
    o += icon(key, x0 + 16, 19, 22)
    o += t(x0 + 50, 26, name.upper(), 9, MUTED, ls=1.6)
    o += t(x0 + 50, 43, handle, 11, INK, SANS, 600)
    o += icon("ph:arrow-up-right-bold", x0 + w0 - 22, 9, 12, FAINT)
    return doc(w, h, o, f"{name} {handle}")


# ---- main ----------------------------------------------------------------------
def collect(u):
    repos = u["repositories"]["nodes"]
    cc = u["contributionsCollection"]
    langs = {}
    for r in repos:
        for e in r["languages"]["edges"]:
            langs[e["node"]["name"]] = langs.get(e["node"]["name"], 0) + e["size"]
    return {"commits": cc["totalCommitContributions"], "prs": u["pullRequests"]["totalCount"],
            "issues": u["issues"]["totalCount"], "stars": sum(r["stargazerCount"] for r in repos),
            "followers": u["followers"]["totalCount"], "repos": u["repositories"]["totalCount"],
            "total": cc["contributionCalendar"]["totalContributions"], "weeks": cc["contributionCalendar"]["weeks"],
            "langs": langs, "since": u["createdAt"][:4]}


def write(name, body):
    path = os.path.join(OUT, name)
    old = open(path, encoding="utf-8").read() if os.path.exists(path) else None
    if old != body:
        with open(path, "w", encoding="utf-8") as f:
            f.write(body)


def main():
    os.makedirs(SRC, exist_ok=True)
    d = collect(fetch())
    if have_neox():
        write("hero.svg", hero())   # static; CI keeps the committed copy
    write("dashboard.svg", dashboard(d))
    for slug, key, name, handle in SOCIAL:
        write(f"social-{slug}.svg", social_tile(key, name, handle))
    with open(_cache_path, "w") as f:
        json.dump(_cache, f, indent=0, sort_keys=True)
    print("ok", {k: d[k] for k in ("commits", "stars", "total")})


if __name__ == "__main__":
    main()
