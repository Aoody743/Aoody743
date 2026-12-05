#!/usr/bin/env python3
"""Build the profile README images.

    python3 scripts/generate.py            # family from PROFILE_FAMILY, default "tech"

Writes, for each theme of the family (light + dark):
    assets/hero-<family>.svg               header with the cover photo
    assets/dashboard-<theme>.svg           every data panel in one image
    assets/social-<slug>-<theme>.svg       one clickable tile per link

All text is NeoX, drawn as vector outlines. Outlines come from the installed fonts when present
and are cached in assets/src/neox.json, so CI can redraw without the font files.
Icons come from Iconify / lobehub and are cached in assets/src/icons.json.
Data comes from the GitHub GraphQL API (GITHUB_TOKEN, or `gh auth token` locally).
Standard library only (fontTools is needed only to rebuild the glyph cache).
"""
import base64, json, math, os, re, subprocess, urllib.request
from datetime import date, datetime, timezone
from html import escape

USER = os.environ.get("PROFILE_USER", "Aoody743")
FAMILY = os.environ.get("PROFILE_FAMILY", "all")   # "tech", "nature" or "all"
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
OUT = os.path.join(ROOT, "assets")
SRC = os.path.join(OUT, "src")

W, X0, X1 = 840, 4, 836
IW = X1 - X0
PAD, GAP = 20, 14
CX, CW = X0 + PAD, IW - 2 * PAD

# ---- themes ----------------------------------------------------------------------
THEMES = {
    "tech-light": dict(
        family="tech", card="#FFFFFF", tile="#F5F8FE", line="#DCE4F1", ink="#0A1530", muted="#5D6B87",
        faint="#A3AEC3", accent="#2F6BFF", accent2="#00B4D8", on="#FFFFFF",
        heat=["#EBF0F8", "#C3D5FF", "#86A9FF", "#4A7DFF", "#1F4FE0"],
        lang=["#2F6BFF", "#00B4D8", "#7A5CFF", "#FFB020", "#FF5C8A", "#8C9BB8"]),
    "tech-dark": dict(
        family="tech", card="#0C1322", tile="#111A2C", line="#21304A", ink="#E9EFFB", muted="#8794AF",
        faint="#4B5A77", accent="#5B8CFF", accent2="#2DD4EE", on="#06101F",
        heat=["#141E32", "#1C3A7C", "#2A57C4", "#4280FF", "#9BBCFF"],
        lang=["#5B8CFF", "#2DD4EE", "#9C84FF", "#FFC04D", "#FF7AA2", "#7E8DAA"]),
    "nature-light": dict(
        family="nature", card="#FBFAF4", tile="#F2F0E4", line="#E2DDCA", ink="#1E2A21", muted="#69735F",
        faint="#AAAE98", accent="#3E7A55", accent2="#2D8796", on="#FBFAF4",
        heat=["#EDEBDF", "#CFE0BF", "#9AC394", "#5B9C6B", "#2C6A45"],
        lang=["#3E7A55", "#2D8796", "#B5833B", "#7C9A4A", "#C0674B", "#8E9688"]),
    "nature-dark": dict(
        family="nature", card="#121913", tile="#182119", line="#283428", ink="#E6ECE2", muted="#94A08D",
        faint="#566256", accent="#86C496", accent2="#6CC2CC", on="#0F1610",
        heat=["#182119", "#22412E", "#2D6343", "#4C9466", "#93D6A5"],
        lang=["#86C496", "#6CC2CC", "#E0B26A", "#B4CF7C", "#E58F72", "#8B978A"]),
}
T = THEMES["tech-light"]

# ---- content -----------------------------------------------------------------------
STACK = [
    ("simple-icons:python", "Python"), ("simple-icons:swift", "Swift"), ("simple-icons:cplusplus", "C++"),
    ("simple-icons:rust", "Rust"), ("simple-icons:typescript", "TypeScript"), ("simple-icons:javascript", "JavaScript"),
    ("simple-icons:html5", "HTML5"), ("simple-icons:php", "PHP"),
    ("simple-icons:linux", "Linux"), ("mdi:docker", "Docker"), ("simple-icons:nginx", "Nginx"),
    ("simple-icons:mysql", "MySQL"), ("simple-icons:git", "Git"), ("simple-icons:visualstudiocode", "VS Code"),
    ("simple-icons:xcode", "Xcode"), ("simple-icons:figma", "Figma"),
    ("lobe:codex", "Codex"), ("lobe:claudecode", "Claude Code"), ("simple-icons:cursor", "Cursor"),
    ("lobe:antigravity", "Antigravity"), ("lobe:muse", "Muse"), ("knock:thesvg-color:typora", "Typora"),
    ("mdi:minecraft", "Minecraft"), ("simple-icons:cloudflare", "Cloudflare"),
]
AI = [
    ("lobe:openai", "ChatGPT", "OpenAI", ["PLUS"]),
    ("lobe:claude", "Claude", "Anthropic", ["PRO", "~INDIRECT"]),
    ("simple-icons:googlegemini", "Google AI", "Google", ["PRO", "~PAID"]),
    ("lobe:grok", "Grok", "SpaceXAI", ["PREMIUM"]),
    ("lobe:kiro", "Kiro", "AWS", ["PRO"]),
]
DEVICES = [
    ("macbook", "simple-icons:apple", "MacBook Pro", "M1 Max · 16-inch", "Laptop"),
    ("ipad", "simple-icons:apple", "iPad Air", "M3 · 11-inch", "Tablet"),
    ("iphone", "simple-icons:apple", "iPhone Air", "5.6 mm thin", "Phone"),
    ("watch", "simple-icons:oppo", "OPPO Watch X", "Round AMOLED", "Watch"),
    ("buds", "text:CMF", "CMF Buds Pro 2", "Smart Dial case", "Audio"),
    ("camera", "simple-icons:nikon", "Nikon Zf", "Full-frame mirrorless", "Camera"),
]
PROFILE = [
    ("alias", "Aoody · AoodyConcorde"), ("role", "High school student, designer"), ("based", "China · UTC+8"),
    ("builds", "Something new"), ("locate", "Underwater"), ("motto", "Inspire endless"),
]
CALLSIGN = "BG7OWW"
SOCIAL = [
    ("x", "simple-icons:x", "X", "@AoodyConcorde"),
    ("youtube", "simple-icons:youtube", "YouTube", "@AoodyConcorde"),
    ("web", "ph:globe-bold", "Website", "aoodyconcor.de"),
    ("github", "simple-icons:github", "GitHub", "@Aoody743"),
    ("mail", "ph:envelope-simple-bold", "Mail", "743@743.world"),
]
SECTIONS = {  # id: (tech title, nature title, nature icon)
    "stats": ("SYS.STATS", "Stats", "ph:chart-line-up"),
    "stack": ("TECH.STACK", "Toolkit", "ph:wrench"),
    "ai": ("AI.SUBSCRIPTIONS", "AI companions", "ph:sparkle"),
    "gear": ("HARDWARE", "Everyday gear", "ph:backpack"),
    "lic": ("LICENSES", "Licenses", "ph:waves"),
    "act": ("ACTIVITY", "Activity", "ph:plant"),
    "lang": ("LANGUAGES", "Languages", "ph:leaf"),
    "about": ("PROFILE.DAT", "About", "ph:flower-lotus"),
}

# ---- data ----------------------------------------------------------------------------
QUERY = """
query($login:String!){ user(login:$login){
  createdAt followers{totalCount} pullRequests{totalCount} issues{totalCount}
  repositories(ownerAffiliations:OWNER,isFork:false,privacy:PUBLIC,first:100){
    totalCount nodes{ stargazerCount languages(first:6,orderBy:{field:SIZE,direction:DESC}){ edges{size node{name}} } } }
  contributionsCollection{ totalCommitContributions totalPullRequestReviewContributions
    contributionCalendar{ totalContributions weeks{ contributionDays{ date contributionCount } } } }
}}"""


def fetch():
    tok = os.environ.get("GITHUB_TOKEN") or subprocess.check_output(["gh", "auth", "token"], text=True).strip()
    body = json.dumps({"query": QUERY, "variables": {"login": USER}}).encode()
    req = urllib.request.Request("https://api.github.com/graphql", body,
                                 {"Authorization": f"bearer {tok}", "Content-Type": "application/json"})
    res = json.load(urllib.request.urlopen(req, timeout=30))
    if "errors" in res:
        raise SystemExit(f"GraphQL error: {res['errors']}")
    u = res["data"]["user"]
    repos, cc = u["repositories"]["nodes"], u["contributionsCollection"]
    langs = {}
    for r in repos:
        for e in r["languages"]["edges"]:
            langs[e["node"]["name"]] = langs.get(e["node"]["name"], 0) + e["size"]
    return {"commits": cc["totalCommitContributions"], "prs": u["pullRequests"]["totalCount"],
            "issues": u["issues"]["totalCount"],
            "reviews": cc["totalPullRequestReviewContributions"],
            "stars": sum(r["stargazerCount"] for r in repos),
            "followers": u["followers"]["totalCount"], "repos": u["repositories"]["totalCount"],
            "total": cc["contributionCalendar"]["totalContributions"],
            "weeks": cc["contributionCalendar"]["weeks"], "langs": langs, "since": u["createdAt"][:4]}


# ---- profile grade -----------------------------------------------------------------------
# Letter grade from the stats fetch() already returns. Same integers always
# produce the same letter. Nothing here is pinned to S, A+, or any other mark.
#
# Each input is scored with a saturating CDF at value/median, then combined as a
# weighted mean. score is that mean times 100 (higher is better, in [0, 100)).
# percentile is 100 - score (lower is better). The letter is the first row whose
# cutoff is greater than or equal to the percentile:
#
#   percentile <=  1     S     (score >= 99)
#   percentile <= 12.5   A+    (score >= 87.5)
#   percentile <= 25     A     (score >= 75)
#   percentile <= 37.5   A-    (score >= 62.5)
#   percentile <= 50     B+    (score >= 50)
#   percentile <= 62.5   B     (score >= 37.5)
#   percentile <= 75     B-    (score >= 25)
#   percentile <= 87.5   C+    (score >= 12.5)
#   otherwise            C
#
# Inputs, windows, medians, weights, and curves:
#   commits    past year (totalCommitContributions)            median 250  weight 2  exponential
#   prs        all-time pull requests                          median  50  weight 3  exponential
#   issues     all-time issues                                 median  25  weight 1  exponential
#   reviews    past year (totalPullRequestReviewContributions) median   2  weight 1  exponential
#   stars      sum of stars on public non-fork repos           median  50  weight 4  log-normal
#   followers  all-time followers                              median  10  weight 1  log-normal
#
# exponential CDF: 1 - 2**(-x). log-normal CDF: x / (1 + x). Both are 0.5 at the
# median (x = 1), so every input exactly at its median scores 50.0 and grades B+.
# All zeros score 0 and grade C. Public repos are drawn on the card and are not
# an input. Weights and cutoffs match the published github-readme-stats rank
# (anuraghazra/github-readme-stats, calculateRank) so these letters mean the
# same thing; the circle is filled to score/100, which is 100 minus the percentile.

def _exp_cdf(x):
    return 1 - 2 ** -x


def _lognorm_cdf(x):
    return x / (1 + x)


_GRADE_INPUTS = (
    ("commits", 250, 2, _exp_cdf),
    ("prs", 50, 3, _exp_cdf),
    ("issues", 25, 1, _exp_cdf),
    ("reviews", 2, 1, _exp_cdf),
    ("stars", 50, 4, _lognorm_cdf),
    ("followers", 10, 1, _lognorm_cdf),
)
_GRADE_CUTOFFS = (1, 12.5, 25, 37.5, 50, 62.5, 75, 87.5, 100)
_GRADE_LETTERS = ("S", "A+", "A", "A-", "B+", "B", "B-", "C+", "C")


def profile_grade(stats):
    """Letter, score, and percentile for one stats dict. See the block above."""
    total_w = sum(weight for _, _, weight, _ in _GRADE_INPUTS)
    acc = 0.0
    for key, median, weight, cdf in _GRADE_INPUTS:
        acc += weight * cdf(stats[key] / median)
    score = 100 * acc / total_w
    percentile = 100 - score
    letter = _GRADE_LETTERS[-1]
    for cutoff, level in zip(_GRADE_CUTOFFS, _GRADE_LETTERS):
        if percentile <= cutoff:
            letter = level
            break
    return {"grade": letter, "score": score, "percentile": percentile}


def _check_grade_scale():
    """Lock the documented anchors so a later edit cannot silently move the scale."""
    medians = {"commits": 250, "prs": 50, "issues": 25, "reviews": 2, "stars": 50, "followers": 10}
    mid = profile_grade(medians)
    assert mid["grade"] == "B+" and abs(mid["score"] - 50) < 1e-9, mid
    empty = profile_grade({k: 0 for k in medians})
    assert empty["grade"] == "C" and empty["score"] == 0, empty
    # The log-normal curve saturates slowly, so S (percentile <= 1) needs every
    # input well past its median. It is reachable; it is not a constant.
    topped = profile_grade({k: median * 80 for k, median, _, _ in _GRADE_INPUTS})
    assert topped["grade"] == "S" and topped["percentile"] <= 1, topped


# ---- NeoX glyph outlines ---------------------------------------------------------------
FONT_DIR = os.path.expanduser("~/Library/Fonts")
FACES = {"display": "NeoXDisplay1.4-Bold", "reg": "NeoXText1.4-Regular", "med": "NeoXText1.4-Medium",
         "bold": "NeoXText1.4-Bold", "mono": "NeoXMono1.4-Regular"}
CHARS = [chr(c) for c in range(32, 127)] + list("·’—°")
GLYPH_CACHE = os.path.join(SRC, "neox.json")


def build_glyph_cache():
    from fontTools.ttLib import TTFont
    from fontTools.pens.svgPathPen import SVGPathPen
    from fontTools.pens.transformPen import TransformPen
    data = {}
    for face, fname in FACES.items():
        f = TTFont(os.path.join(FONT_DIR, fname + ".ttf"))
        cmap, gs, hmtx = f.getBestCmap(), f.getGlyphSet(), f["hmtx"]
        g2c = {}
        glyphs = {}
        for ch in CHARS:
            gn = cmap.get(ord(ch))
            if not gn:
                continue
            pen = SVGPathPen(gs, ntos=lambda v: ("%.0f" % v))
            gs[gn].draw(TransformPen(pen, (1, 0, 0, -1, 0, 0)))
            glyphs[ch] = [hmtx[gn][0], pen.getCommands()]
            g2c.setdefault(gn, []).append(ch)
        kern = {}
        if "GPOS" in f:
            gpos = f["GPOS"].table
            idx = set()
            for fr in gpos.FeatureList.FeatureRecord:
                if fr.FeatureTag == "kern":
                    idx |= set(fr.Feature.LookupListIndex)
            for li in sorted(idx):
                lk = gpos.LookupList.Lookup[li]
                subs = lk.SubTable
                if lk.LookupType == 9:
                    subs = [s.ExtSubTable for s in subs]
                for st in subs:
                    if getattr(st, "LookupType", 2) != 2 and lk.LookupType != 9:
                        continue
                    if not hasattr(st, "Format"):
                        continue
                    cov = st.Coverage.glyphs
                    if st.Format == 1:
                        for i, first in enumerate(cov):
                            for pvr in st.PairSet[i].PairValueRecord:
                                v = getattr(pvr.Value1, "XAdvance", 0) or 0
                                for a in g2c.get(first, []):
                                    for b in g2c.get(pvr.SecondGlyph, []):
                                        kern.setdefault(a + b, v)
                    elif st.Format == 2:
                        c1, c2 = st.ClassDef1.classDefs, st.ClassDef2.classDefs
                        for first in cov:
                            r1 = st.Class1Record[c1.get(first, 0)]
                            for gn2, chs2 in g2c.items():
                                v = getattr(r1.Class2Record[c2.get(gn2, 0)].Value1, "XAdvance", 0) or 0
                                if v:
                                    for a in g2c.get(first, []):
                                        for b in chs2:
                                            kern.setdefault(a + b, v)
        data[face] = {"upm": f["head"].unitsPerEm, "glyphs": glyphs, "kern": kern}
    with open(GLYPH_CACHE, "w") as fh:
        json.dump(data, fh, separators=(",", ":"))
    return data


def load_glyphs():
    if all(os.path.exists(os.path.join(FONT_DIR, f + ".ttf")) for f in FACES.values()):
        try:
            return build_glyph_cache()
        except ImportError:
            pass
    return json.load(open(GLYPH_CACHE))


GLY = None


class Doc:
    """Collects body markup plus the glyph and icon defs it references."""

    def __init__(self):
        self.parts, self.used = [], {}

    def __iadd__(self, s):
        self.parts.append(s)
        return self

    def glyph_id(self, face, ch):
        key = f"{face}{ord(ch)}"
        if key not in self.used:
            self.used[key] = GLY[face]["glyphs"][ch][1]
        return key

    def render(self, w, h, label, extra_defs=""):
        defs = "".join(f'<path id="{k}" d="{d}"/>' for k, d in self.used.items() if d)
        return (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
                f'width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{escape(label)}">'
                f'<defs>{defs}{extra_defs}</defs>{"".join(self.parts)}</svg>')


def resolve(face, ch):
    """Face that actually has this glyph (NeoX Mono lacks a few symbols)."""
    if ch in GLY[face]["glyphs"]:
        return face, ch
    for f in ("med", "reg"):
        if ch in GLY[f]["glyphs"]:
            return f, ch
    return face, " "


def measure(s, size, face="reg", ls=0.0):
    g = GLY[face]
    k = size / g["upm"]
    wsum = 0
    for i, ch in enumerate(s):
        f2, c2 = resolve(face, ch)
        adv = GLY[f2]["glyphs"][c2][0]
        wsum += adv
        if i + 1 < len(s):
            wsum += g["kern"].get(ch + s[i + 1], 0)
    return wsum * k + ls * max(len(s) - 1, 0)


def text(doc, x, y, s, size=11, face="reg", fill=None, anchor="start", ls=0.0, opacity=1.0):
    fill = fill or T["ink"]
    s = str(s)
    g = GLY[face]
    k = size / g["upm"]
    wdt = measure(s, size, face, ls)
    cx = x - wdt if anchor == "end" else x - wdt / 2 if anchor == "middle" else x
    uses = []
    for i, ch in enumerate(s):
        f2, c2 = resolve(face, ch)
        gl = GLY[f2]["glyphs"][c2]
        if gl[1]:
            uses.append(f'<use xlink:href="#{doc.glyph_id(f2, c2)}" x="{cx/k:.0f}" y="0"/>')
        cx += gl[0] * k + ls
        if i + 1 < len(s):
            cx += g["kern"].get(ch + s[i + 1], 0) * k
    op = f' fill-opacity="{opacity}"' if opacity < 1 else ""
    return f'<g fill="{fill}"{op} transform="translate(0 {y:.1f}) scale({k:.5f})">{"".join(uses)}</g>'


# ---- icons -------------------------------------------------------------------------------
LOBE = "https://cdn.jsdelivr.net/npm/@lobehub/icons-static-svg@1/icons/{}.svg"
ICON_CACHE = os.path.join(SRC, "icons.json")
_icons = json.load(open(ICON_CACHE)) if os.path.exists(ICON_CACHE) else {}


def icon_src(key):
    if key not in _icons:
        knock = key.startswith("knock:")
        k = key[6:] if knock else key
        prefix, name = k.split(":", 1)
        url = LOBE.format(name) if prefix == "lobe" else f"https://api.iconify.design/{prefix}/{name}.svg"
        txt = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "profile-cards/1.0"}),
                                     timeout=20).read().decode()
        vb = re.search(r'viewBox="([^"]+)"', txt).group(1)
        rule = re.search(r'<svg[^>]*fill-rule="([^"]+)"', txt)
        body = re.sub(r"<title>.*?</title>", "", re.sub(r"^.*?<svg[^>]*>|</svg>\s*$", "", txt, flags=re.S))
        if knock:  # colour logo -> first shape in ink, the rest knocked out in the tile colour
            body = re.sub(r'\sfill="[^"]*"', "", body)
            n = [0]

            def tag(m):
                n[0] += 1
                return m.group(0) if n[0] == 1 else m.group(0).replace("<path", '<path fill="__KNOCK__"')
            body = re.sub(r"<path", lambda m: tag(m), body)
        _icons[key] = {"viewBox": vb, "body": body, "rule": rule.group(1) if rule else "nonzero"}
    return _icons[key]


def icon(key, x, y, size, color=None, knock=None):
    color = color or T["ink"]
    i = icon_src(key)
    body = i["body"].replace("__KNOCK__", knock or T["tile"])
    return (f'<svg x="{x:.1f}" y="{y:.1f}" width="{size:.1f}" height="{size:.1f}" viewBox="{i["viewBox"]}" '
            f'fill="{color}" color="{color}" fill-rule="{i["rule"]}">{body}</svg>')


def icon_line(key, x, y, size, color=None, px=1.4, opacity=1.0):
    """Stroke icon with its line weight set to `px` screen pixels, to match the drawn devices."""
    color = color or T["ink"]
    i = icon_src(key)
    vbw = float(i["viewBox"].split()[2])
    sw = px * vbw / size
    body = re.sub(r'stroke-width="[^"]*"', f'stroke-width="{sw:.2f}"', i["body"])
    if "stroke-width" not in body:
        body = f'<g stroke-width="{sw:.2f}">{body}</g>'
    op = f' opacity="{opacity}"' if opacity < 1 else ""
    return (f'<svg x="{x:.1f}" y="{y:.1f}" width="{size:.1f}" height="{size:.1f}" viewBox="{i["viewBox"]}" '
            f'fill="none" color="{color}"{op}>{body}</svg>')


# ---- device line art (112 x 64 box) ---------------------------------------------------------
def device(name, x, y):
    ink, acc, fa = T["ink"], T["accent"], T["faint"]
    s = f'fill="none" stroke="{ink}" stroke-width="1.4" stroke-linejoin="round" stroke-linecap="round"'
    thin = f'fill="none" stroke="{fa}" stroke-width="1"'
    if name == "macbook":
        a = (f'<rect x="15" y="2" width="82" height="51" rx="3.5" {s}/>'
             f'<rect x="18.5" y="5.5" width="75" height="44" rx="1.2" {thin}/>'
             f'<rect x="50.5" y="5.5" width="11" height="2.6" rx="1.2" fill="{ink}"/>'
             f'<path d="M4 54.5h104l-1.6 3.4a3 3 0 0 1-2.7 1.6H8.3a3 3 0 0 1-2.7-1.6Z" {s}/>'
             f'<path d="M48 54.5v.6a1.6 1.6 0 0 0 1.6 1.6h12.8a1.6 1.6 0 0 0 1.6-1.6v-.6" {thin}/>'
             f'<path d="M24 45l12-12M30 45l18-18" stroke="{acc}" stroke-opacity=".35" stroke-width="1"/>')
    elif name == "ipad":
        a = (f'<rect x="14" y="1.5" width="84" height="61" rx="6" {s}/>'
             f'<rect x="19" y="6.5" width="74" height="51" rx="2.2" {thin}/>'
             f'<circle cx="56" cy="4" r=".9" fill="{ink}"/>'
             f'<path d="M98 14v7" stroke="{ink}" stroke-width="2" stroke-linecap="round"/>'
             f'<path d="M27 49l14-14M34 49l20-20" stroke="{acc}" stroke-opacity=".35" stroke-width="1"/>')
    elif name == "iphone":  # back view, camera plateau
        a = (f'<rect x="41" y="1" width="30" height="62" rx="6.5" {s}/>'
             f'<rect x="43.5" y="4" width="25" height="11" rx="5.5" {s}/>'
             f'<circle cx="49.5" cy="9.5" r="3.4" {s}/><circle cx="49.5" cy="9.5" r="1.3" fill="{acc}"/>'
             f'<circle cx="57.5" cy="9.5" r="1" fill="{ink}"/><circle cx="63" cy="9.5" r="1.5" {thin}/>'
             f'<path d="M71.2 18v8M40.8 16v4M40.8 23v6" stroke="{ink}" stroke-width="1.6" stroke-linecap="round"/>'
             f'<path d="M53.5 37.5c0-2.6 1.6-3.6 2.5-3.6s1 .5 1.6.5 1.2-.6 2.2-.4" {thin}/>')
    else:  # watch / buds / camera: real icons at the same line weight, centred in the box
        key = {"watch": "solar:watch-round-linear", "buds": "uix:earbuds-case-open",
               "camera": "iconoven:film-camera"}[name]
        return icon_line(key, x + 22, y - 4, 70, ink, 1.4)
    return f'<g transform="translate({x:.1f} {y:.1f})">{a}</g>'


# ---- primitives ------------------------------------------------------------------------------
def nature():
    return T["family"] == "nature"


def rect(x, y, w, h, fill, stroke=None, r=0, extra=""):
    st = f' stroke="{stroke}"' if stroke else ""
    return f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{r}" fill="{fill}"{st}{extra}/>'


def brackets(x, y, w, h, color, n=12, sw=2):
    return (f'<path d="M{x} {y+n}V{y}H{x+n}M{x+w-n} {y+h}H{x+w}V{y+h-n}" fill="none" stroke="{color}" '
            f'stroke-width="{sw}"/>')


def contours(x, y, w, h, seed, color):
    """Soft topographic lines, clipped to the panel (nature theme decoration)."""
    o = ""
    cx, cy = x + w * (0.82 if seed % 2 else 0.12), y + h * (0.2 if seed % 3 else 0.85)
    for i in range(1, 7):
        r = 26 * i
        pts = []
        for k in range(0, 361, 15):
            a = math.radians(k)
            rr = r * (1 + 0.12 * math.sin(3 * a + seed + i * .4) + 0.06 * math.cos(5 * a + seed))
            pts.append((cx + rr * math.cos(a), cy + rr * 0.72 * math.sin(a)))
        d = "M" + " L".join(f"{px:.1f} {py:.1f}" for px, py in pts) + "Z"
        o += f'<path d="{d}" fill="none" stroke="{color}" stroke-opacity="{.5 - i*.06:.2f}" stroke-width="1"/>'
    return o


_clip = [0]


def panel(doc, x, y, w, h, idx, sec, meta=""):
    tech_t, nat_t, nat_icon = SECTIONS[sec]
    if nature():
        _clip[0] += 1
        cid = f"pc{_clip[0]}"
        doc += f'<clipPath id="{cid}"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="20"/></clipPath>'
        doc += rect(x + .5, y + .5, w - 1, h - 1, T["card"], T["line"], 20)
        doc += f'<g clip-path="url(#{cid})">{contours(x, y, w, h, int(idx), T["line"])}</g>'
        doc += rect(x + PAD, y + 15, 24, 24, T["tile"], None, 12)
        doc += icon(nat_icon, x + PAD + 5, y + 20, 14, T["accent"])
        doc += text(doc, x + PAD + 34, y + 32, nat_t, 14, "med")
        if meta:
            doc += text(doc, x + w - PAD, y + 31, meta, 10.5, "reg", T["muted"], "end")
        return
    doc += rect(x + .5, y + .5, w - 1, h - 1, T["card"], T["line"])
    doc += brackets(x, y, w, h, T["accent"])
    doc += text(doc, x + PAD, y + 27, idx, 10.5, "mono", T["accent"], ls=.6)
    doc += rect(x + PAD + 23, y + 18, 1, 11, T["line"])
    doc += text(doc, x + PAD + 32, y + 27, tech_t, 11, "med", ls=1.6)
    if meta:
        doc += text(doc, x + w - PAD, y + 27, meta.upper(), 9.5, "mono", T["muted"], "end", ls=.6)
    doc += f'<line x1="{x+PAD}" x2="{x+w-PAD}" y1="{y+42.5}" y2="{y+42.5}" stroke="{T["line"]}"/>'


HEAD = 58


def tile(x, y, w, h, accent=True):
    if nature():
        return rect(x, y, w, h, T["tile"], None, 14)
    o = rect(x + .5, y + .5, w - 1, h - 1, T["tile"], T["line"])
    if accent:
        o += f'<path d="M{x:.1f} {y+7:.1f}V{y:.1f}H{x+7:.1f}" fill="none" stroke="{T["accent"]}" stroke-width="1.5"/>'
    return o


def cols(n, x, w, gap=8):
    cw = (w - gap * (n - 1)) / n
    return [(x + i * (cw + gap), cw) for i in range(n)]


def label(doc, x, y, s, fill=None, anchor="start", size=9.5):
    """Small caption: mono caps in tech, sentence case in nature."""
    if nature():
        return text(doc, x, y, s, size + 1.5, "reg", fill or T["muted"], anchor)
    return text(doc, x, y, s.upper(), size, "mono", fill or T["muted"], anchor, ls=.5)


def chip(doc, x, y, s, solid=True):
    size = 9
    if nature():
        tw = measure(s.capitalize(), 10, "med")
        w = tw + 16
        if solid:
            o = rect(x, y, w, 20, T["accent"], None, 10) + text(doc, x + w / 2, y + 13.8, s.capitalize(), 10, "med", T["on"], "middle")
        else:
            o = rect(x + .5, y + .5, w - 1, 19, "none", T["faint"], 9.5) + text(doc, x + w / 2, y + 13.8, s.capitalize(), 10, "med", T["muted"], "middle")
        return o, w
    tw = measure(s, size, "mono", .9)
    w = tw + 12
    if solid:
        o = rect(x, y, w, 18, T["accent"]) + text(doc, x + 6, y + 12.4, s, size, "mono", T["on"], ls=.9)
    else:
        o = rect(x + .5, y + .5, w - 1, 17, "none", T["faint"]) + text(doc, x + 6, y + 12.4, s, size, "mono", T["muted"], ls=.9)
    return o, w


# ---- sections -----------------------------------------------------------------------------------
def sec_stats(doc, y, d):
    h = HEAD + 160 + PAD
    panel(doc, X0, y, IW, h, "01", "stats", "GitHub · public")
    top = y + HEAD
    rw = 196
    doc += tile(CX, top, rw, 160)
    gx, gy, r = CX + rw / 2, top + 70, 44
    circ = 2 * math.pi * r
    doc += f'<circle cx="{gx}" cy="{gy}" r="{r}" fill="none" stroke="{T["line"]}" stroke-width="6"/>'
    cap = ' stroke-linecap="round"' if nature() else ""
    frac = d["score"] / 100
    doc += (f'<circle cx="{gx}" cy="{gy}" r="{r}" fill="none" stroke="{T["accent"]}" stroke-width="6"{cap} '
            f'stroke-dasharray="{circ*frac:.1f} {circ:.1f}" transform="rotate(-90 {gx} {gy})"/>')
    if not nature():
        for k in range(24):
            a = k / 24 * 2 * math.pi
            doc += (f'<line x1="{gx+(r+8)*math.cos(a):.1f}" y1="{gy+(r+8)*math.sin(a):.1f}" '
                    f'x2="{gx+(r+11)*math.cos(a):.1f}" y2="{gy+(r+11)*math.sin(a):.1f}" stroke="{T["faint"]}"/>')
    doc += text(doc, gx, gy + 12, d["grade"], 34, "display", anchor="middle")
    doc += label(doc, gx, top + 146, f"Score · {d['score']:.1f}", anchor="middle")
    mx, mw = CX + rw + 8, CW - rw - 8
    items = [("Commits · 1Y", d["commits"]), ("Pull requests", d["prs"]), ("Stars earned", d["stars"]),
             ("Public repos", d["repos"]), ("Followers", d["followers"]), ("Issues", d["issues"])]
    for i, (lab, val) in enumerate(items):
        x, w = cols(3, mx, mw)[i % 3]
        ty = top + (i // 3) * 84
        doc += tile(x, ty, w, 76, accent=False)
        if not nature():
            doc += rect(x, ty, 2, 76, T["accent"])
        doc += text(doc, x + 18, ty + 42, f"{val:,}", 27, "bold")
        doc += label(doc, x + 18, ty + 61, lab)
    return h


def sec_stack(doc, y):
    rows, th = math.ceil(len(STACK) / 8), 84
    h = HEAD + rows * th + (rows - 1) * 8 + PAD
    panel(doc, X0, y, IW, h, "02", "stack", f"{len(STACK)} modules")
    for i, (key, name) in enumerate(STACK):
        x, w = cols(8, CX, CW)[i % 8]
        ty = y + HEAD + (i // 8) * (th + 8)
        doc += tile(x, ty, w, th)
        doc += icon(key, x + w / 2 - 14, ty + 16, 28, knock=T["tile"])
        doc += text(doc, x + w / 2, ty + th - 14, name, 10, "med", anchor="middle")
    return h


def sec_ai(doc, y):
    th = 136
    h = HEAD + th + PAD
    panel(doc, X0, y, IW, h, "03", "ai", f"{len(AI)} active")
    for (key, name, vendor, chips), (x, w) in zip(AI, cols(len(AI), CX, CW)):
        ty = y + HEAD
        doc += tile(x, ty, w, th)
        doc += icon(key, x + 18, ty + 18, 30)
        doc += f'<circle cx="{x+w-18:.1f}" cy="{ty+21}" r="3" fill="{T["accent2"]}"/>'
        doc += text(doc, x + 18, ty + 76, name, 16, "med")
        doc += label(doc, x + 18, ty + 92, vendor)
        cx_ = x + 18
        for c in chips:
            o, cw_ = chip(doc, cx_, ty + th - 32, c.lstrip("~"), solid=not c.startswith("~"))
            doc += o
            cx_ += cw_ + 5
    return h


def sec_gear(doc, y):
    th = 112
    h = HEAD + 2 * th + 8 + PAD
    panel(doc, X0, y, IW, h, "04", "gear", f"{len(DEVICES)} devices")
    for i, (art, brand, name, spec, kind) in enumerate(DEVICES):
        x, w = cols(3, CX, CW)[i % 3]
        ty = y + HEAD + (i // 3) * (th + 8)
        doc += tile(x, ty, w, th)
        doc += device(art, x + 12, ty + 24)
        tx = x + 136
        doc += label(doc, tx, ty + 34, kind)
        doc += text(doc, tx, ty + 60, name, 14.5 if len(name) < 13 else 13.5, "med")
        doc += text(doc, tx, ty + 79, spec, 11, "med", T["accent"])
        if brand.startswith("text:"):
            doc += text(doc, x + w - 14, ty + 24, brand[5:], 11, "display", T["faint"], "end", ls=.4)
        else:
            bs = {"simple-icons:apple": 13, "simple-icons:oppo": 30, "simple-icons:nikon": 34}[brand]
            doc += icon(brand, x + w - 14 - bs, ty + 24 - bs * (0.85 if bs < 20 else 0.62), bs, T["faint"])
    return h


MORSE = {"A": ".-", "B": "-...", "C": "-.-.", "D": "-..", "E": ".", "F": "..-.", "G": "--.", "H": "....",
         "I": "..", "J": ".---", "K": "-.-", "L": ".-..", "M": "--", "N": "-.", "O": "---", "P": ".--.",
         "Q": "--.-", "R": ".-.", "S": "...", "T": "-", "U": "..-", "V": "...-", "W": ".--", "X": "-..-",
         "Y": "-.--", "Z": "--..", "0": "-----", "1": ".----", "2": "..---", "3": "...--", "4": "....-",
         "5": ".....", "6": "-....", "7": "--...", "8": "---..", "9": "----."}
NATO = {"B": "BRAVO", "G": "GOLF", "7": "SEVEN", "O": "OSCAR", "W": "WHISKEY"}


def clip_tile(doc, x, y, w, h):
    _clip[0] += 1
    cid = f"lc{_clip[0]}"
    doc += f'<clipPath id="{cid}"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{14 if nature() else 0}"/></clipPath>'
    return cid


def sec_lic(doc, y):
    th = 156
    h = HEAD + th + PAD
    panel(doc, X0, y, IW, h, "05", "lic", "2 issued")
    (lx, lw), (rx, rw) = cols(2, CX, CW, 8)
    ty = y + HEAD
    sea, acc = T["accent2"], T["accent"]

    # PADI Open Water Diver: a small underwater scene behind the card
    doc += tile(lx, ty, lw, th)
    cid = clip_tile(doc, lx, ty, lw, th)
    sy = ty + 64   # sea surface
    gid = f"sea{_clip[0]}"
    doc += (f'<linearGradient id="{gid}" x1="0" x2="0" y1="0" y2="1">'
            f'<stop offset="0" stop-color="{sea}" stop-opacity=".06"/>'
            f'<stop offset="1" stop-color="{sea}" stop-opacity=".24"/></linearGradient>')
    wave = "".join(f'{"M" if i == 0 else "L"}{lx + i*lw/60:.1f} {sy + 2.4*math.sin(i/60*math.pi*7):.1f}'
                   for i in range(61))
    g = f'<g clip-path="url(#{cid})">'
    g += f'<path d="{wave} L{lx+lw} {ty+th} L{lx} {ty+th}Z" fill="url(#{gid})"/>'
    for fx, fw in ((.5, 22), (.64, 14), (.79, 28)):   # light rays
        x0 = lx + lw * fx
        g += f'<path d="M{x0:.1f} {sy}h{fw}l{fw*.9:.1f} {th}h-{fw*1.6:.1f}Z" fill="{sea}" fill-opacity=".07"/>'
    g += f'<path d="{wave}" fill="none" stroke="{sea}" stroke-width="1.3"/>'
    g += icon_line("iconoven:fish", lx + lw - 160, sy + 12, 28, sea, 1.3, .85)
    g += (f'<g transform="translate({lx + lw - 128:.1f} {sy + 40}) scale(-1 1)">'
          + icon_line("iconoven:fish", 0, 0, 17, sea, 1.1, .6) + '</g>')
    g += icon_line("lucide:bubbles", lx + lw - 124, sy - 10, 18, sea, 1.1, .7)
    g += icon_line("lucide:bubbles", lx + lw - 96, sy + 22, 12, sea, 1, .5)
    g += icon_line("iconoven:coral", lx + lw - 66, ty + th - 54, 52, acc, 1.4, .8)
    g += icon_line("iconoven:coral-reef", lx + lw - 116, ty + th - 40, 38, acc, 1.2, .55)
    g += '</g>'
    doc += g
    doc += icon("mdi:diving-scuba-flag", lx + 18, ty + 18, 26, acc)
    doc += label(doc, lx + 56, ty + 26, "PADI · scuba")
    doc += text(doc, lx + 56, ty + 47, "Open Water Diver", 18, "med")
    gx, gw, gy = lx + 18, lw * .44, ty + 112
    doc += rect(gx, gy - 6, gw, 6, acc, None, 3 if nature() else 0)
    for m in range(0, 19, 6):
        tx = gx + gw * m / 18
        doc += f'<line x1="{tx:.1f}" x2="{tx:.1f}" y1="{gy+3}" y2="{gy+7}" stroke="{T["faint"]}"/>'
        doc += text(doc, tx, gy + 19, f"{m} m", 8.5, "mono", T["muted"],
                    "start" if m == 0 else ("end" if m == 18 else "middle"))
    doc += label(doc, gx, ty + th - 12, "Depth limit 18 m · open water")

    # Amateur radio: signal rings from a tower over a dot grid
    doc += tile(rx, ty, rw, th)
    cid = clip_tile(doc, rx, ty, rw, th)
    tx0, ty0 = rx + rw - 62, ty + 66
    g = f'<g clip-path="url(#{cid})">'
    g += "".join(f'<circle cx="{px_}" cy="{py_}" r=".9" fill="{T["faint"]}" fill-opacity=".6"/>'
                 for px_ in range(int(rx + rw * .42), int(rx + rw), 12) for py_ in range(int(ty + 8), int(ty + th), 12))
    for k, r in enumerate((30, 48, 68, 90, 114, 140)):
        dash = ' stroke-dasharray="2 4"' if k % 2 else ""
        g += (f'<circle cx="{tx0}" cy="{ty0}" r="{r}" fill="none" stroke="{sea}" '
              f'stroke-opacity="{.6 - k*.08:.2f}" stroke-width="1.2"{dash}/>')
    g += rect(tx0 - 24, ty0 - 24, 48, 48, T["tile"], None, 24)
    g += icon_line("lucide:radio-tower", tx0 - 20, ty0 - 20, 40, acc, 1.5)
    g += '</g>'
    doc += g
    doc += icon("tabler:antenna", rx + 18, ty + 18, 26, acc)
    doc += label(doc, rx + 56, ty + 26, "Amateur radio · callsign")
    doc += text(doc, rx + 56, ty + 50, CALLSIGN, 24, "display", ls=1.5)
    mx, my = rx + 18, ty + 104
    unit = 3.1
    for ch in CALLSIGN:
        for sym in MORSE[ch]:
            ln = unit * (3 if sym == "-" else 1)
            doc += rect(mx, my - 3, ln, 5, acc, None, 2.5 if nature() else 0)
            mx += ln + unit
        mx += unit * 2.2
    doc += label(doc, rx + 18, ty + th - 12, " ".join(NATO[c].capitalize() for c in CALLSIGN))
    return h


def streaks(days):
    days = sorted(days, key=lambda x: x["date"])
    longest = cur = 0
    for x in days:
        cur = cur + 1 if x["contributionCount"] else 0
        longest = max(longest, cur)
    current, i = 0, len(days) - 1
    if i >= 0 and days[i]["contributionCount"] == 0:
        i -= 1
    while i >= 0 and days[i]["contributionCount"]:
        current += 1
        i -= 1
    return current, longest


def sec_act(doc, y, d):
    weeks = d["weeks"]
    days = [x for wk in weeks for x in wk["contributionDays"]]
    cur, longest = streaks(days)
    best = max(days, key=lambda x: x["contributionCount"])
    active = sum(1 for x in days if x["contributionCount"])
    left = 30
    pitch = (CW - left) / len(weeks)
    cell = pitch - 3
    grid_h = 7 * pitch
    h = int(HEAD + 64 + 32 + grid_h + 34 + PAD)
    panel(doc, X0, y, IW, h, "06", "act", "Last 365 days")
    top = y + HEAD
    for (lab, val), (x, w) in zip([("Contributions", f'{d["total"]:,}'), ("Current streak", f"{cur} d"),
                                   ("Longest streak", f"{longest} d"), ("Active days", f"{active}")], cols(4, CX, CW)):
        doc += tile(x, top, w, 64, accent=False)
        doc += text(doc, x + 16, top + 32, val, 22, "bold")
        doc += label(doc, x + 16, top + 50, lab)
    gy, gx = top + 96, CX + left
    starts, last = [], None
    for i, wk in enumerate(weeks):
        m = date.fromisoformat(wk["contributionDays"][-1]["date"]).month
        if m != last:
            starts.append((i, m))
            last = m
    for j, (i, m) in enumerate(starts):
        nxt = starts[j + 1][0] if j + 1 < len(starts) else len(weeks)
        if nxt - i >= 3:
            doc += label(doc, gx + i * pitch, gy - 9, date(2000, m, 1).strftime("%b"))
    for r_, lab in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        doc += label(doc, CX, gy + r_ * pitch + cell - 1.5, lab, T["faint"], size=8)
    mx = max(x["contributionCount"] for x in days) or 1
    rr = cell / 2 if nature() else 0
    for i, wk in enumerate(weeks):
        for dd in wk["contributionDays"]:
            n = dd["contributionCount"]
            lv = 0 if n == 0 else min(4, 1 + int(3.999 * n / mx))
            row = date.fromisoformat(dd["date"]).isoweekday() % 7
            doc += rect(gx + i * pitch, gy + row * pitch, cell, cell, T["heat"][lv], None, f"{rr:.1f}")
    ly = gy + grid_h + 20
    doc += label(doc, CX, ly, f'Peak {best["contributionCount"]} on {best["date"]}')
    lx = X1 - PAD - 5 * 14 - 34
    doc += label(doc, lx - 8, ly, "Less", anchor="end")
    for k, c in enumerate(T["heat"]):
        doc += rect(lx + k * 14, ly - 9, 10, 10, c, None, 5 if nature() else 0)
    doc += label(doc, lx + 5 * 14 + 4, ly, "More")
    return h


def sec_split(doc, y, d):
    pw = (IW - GAP) / 2
    h = HEAD + 12 + 22 + 6 * 26 + PAD - 6
    tot = sorted(d["langs"].items(), key=lambda kv: -kv[1])[:6]
    s = sum(v for _, v in tot) or 1
    panel(doc, X0, y, pw, h, "07", "lang", "By bytes")
    lx, lw, by = X0 + PAD, pw - 2 * PAD, y + HEAD
    acc = 0
    for i, (name, v) in enumerate(tot):
        seg = lw * v / s
        doc += rect(lx + acc, by, max(seg - 2, 1), 12, T["lang"][i], None, 6 if nature() else 0)
        acc += seg
    for i, (name, v) in enumerate(tot):
        ry = by + 42 + i * 26
        doc += rect(lx, ry - 8, 8, 8, T["lang"][i], None, 4 if nature() else 0)
        doc += text(doc, lx + 16, ry, name, 12, "med")
        bx, bw = lx + 136, lw - 136 - 50
        doc += rect(bx, ry - 6, bw, 4, T["tile"], None, 2 if nature() else 0)
        doc += rect(bx, ry - 6, bw * v / tot[0][1], 4, T["lang"][i], None, 2 if nature() else 0)
        doc += text(doc, lx + lw, ry, f"{100*v/s:.1f}%", 10.5, "mono", T["muted"], "end")
    px = X0 + pw + GAP
    panel(doc, px, y, pw, h, "08", "about", f"Since {d['since']}")
    kx, kw = px + PAD, pw - 2 * PAD
    for i, (k, v) in enumerate(PROFILE):
        ry = by + 14 + i * 31.6
        doc += label(doc, kx, ry, k.capitalize(), T["accent"])
        doc += text(doc, kx + 78, ry, v, 12.5, "med")
        doc += (f'<line x1="{kx}" x2="{kx+kw}" y1="{ry+10.5}" y2="{ry+10.5}" stroke="{T["line"]}" '
                f'stroke-dasharray="2 3"/>')
    return h


def dashboard(d):
    doc, y = Doc(), 0
    _clip[0] = 0
    for fn in (lambda y: sec_stats(doc, y, d), lambda y: sec_stack(doc, y), lambda y: sec_ai(doc, y),
               lambda y: sec_gear(doc, y), lambda y: sec_lic(doc, y), lambda y: sec_act(doc, y, d),
               lambda y: sec_split(doc, y, d)):
        y += fn(y) + GAP
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    doc += f'<circle cx="{X0+4}" cy="{y+5}" r="3" fill="{T["accent2"]}"/>'
    doc += label(doc, X0 + 14, y + 8.5, f"Auto-synced daily · last run {stamp}")
    doc += label(doc, X1, y + 8.5, f"github.com/{USER}", T["faint"], "end")
    return doc.render(W, y + 14, f"{USER} profile dashboard, grade {d['grade']}")


def hero():
    h = 280
    doc = Doc()
    img = base64.b64encode(open(os.path.join(SRC, "cover.jpg"), "rb").read()).decode()
    if nature():
        shape = f'<rect x="{X0}" y="0" width="{IW}" height="{h}" rx="24"/>'
        tint = "#0B1A14"
    else:
        n = 14
        shape = f'<path d="M{X0} 0H{X1-n}L{X1} {n}V{h}H{X0+n}L{X0} {h-n}Z"/>'
        tint = "#050A22"
    defs = (f'<clipPath id="c">{shape}</clipPath>'
            f'<linearGradient id="g" x1="0" x2="1"><stop offset="0" stop-color="{tint}" stop-opacity=".9"/>'
            f'<stop offset=".6" stop-color="{tint}" stop-opacity=".3"/><stop offset="1" stop-color="{tint}" stop-opacity="0"/></linearGradient>'
            f'<linearGradient id="b" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="{tint}" stop-opacity="0"/>'
            f'<stop offset="1" stop-color="{tint}" stop-opacity=".8"/></linearGradient>'
            '<pattern id="p" width="24" height="24" patternUnits="userSpaceOnUse">'
            '<path d="M24 0H0V24" fill="none" stroke="#FFFFFF" stroke-opacity=".07"/></pattern>')
    doc += '<g clip-path="url(#c)">'
    doc += (f'<image href="data:image/jpeg;base64,{img}" x="{X0}" y="-150" width="{IW}" height="{IW*1140/2032:.0f}" '
            'preserveAspectRatio="xMidYMid slice"/>')
    doc += f'<rect x="{X0}" y="0" width="{IW}" height="{h}" fill="url(#g)"/>'
    doc += f'<rect x="{X0}" y="{h-120}" width="{IW}" height="120" fill="url(#b)"/>'
    if nature():
        doc += f'<g opacity=".55">{contours(X0, 0, IW, h, 4, "#FFFFFF")}</g>'
    else:
        doc += f'<rect x="{X0}" y="0" width="{IW}" height="{h}" fill="url(#p)"/>'
    doc += '</g>'
    if not nature():
        doc += brackets(X0, 0, IW, h, "#FFFFFF", 16, 2)
    wht = "#FFFFFF"
    doc += text(doc, X0 + 28, 38, "743 WORLD", 11.5, "med", wht, ls=2.2)
    doc += text(doc, X0 + 28 + measure("743 WORLD", 11.5, "med", 2.2) + 12, 38, "PROFILE", 11.5, "reg", wht, ls=2.2, opacity=.6)
    on = "SYS ONLINE" if not nature() else "OUT EXPLORING"
    ow = measure(on, 11.5, "med", 2.2)
    doc += (f'<circle cx="{X1-28-ow-12:.1f}" cy="34" r="3.5" fill="{"#2DD4EE" if not nature() else "#9BE3B0"}">'
            '<animate attributeName="opacity" values="1;.3;1" dur="2s" repeatCount="indefinite"/></circle>')
    doc += text(doc, X1 - 28, 38, on, 11.5, "med", wht, "end", ls=2.2)
    doc += text(doc, X0 + 26, 150, "Inspire Endless", 66, "display", wht, ls=-.6)
    tw = measure("Inspire Endless", 66, "display", -.6)
    cur = "#2DD4EE" if not nature() else "#9BE3B0"
    doc += (f'<rect x="{X0+26+tw+8:.1f}" y="146" width="26" height="5" fill="{cur}">'
            '<animate attributeName="opacity" values="1;1;0;0" keyTimes="0;.5;.5;1" dur="1.1s" repeatCount="indefinite"/></rect>')
    meta = [("BASED IN", "China"), ("BUILDS", "Something new"), ("LOCATE", "Underwater")]
    sx, sw = X0 + 28, (IW - 56) / 3
    doc += f'<line x1="{sx}" x2="{X1-28}" y1="206.5" y2="206.5" stroke="#FFFFFF" stroke-opacity=".25"/>'
    for i, (k, v) in enumerate(meta):
        x = sx + i * sw
        if i:
            doc += f'<line x1="{x-16:.1f}" x2="{x-16:.1f}" y1="222" y2="258" stroke="#FFFFFF" stroke-opacity=".2"/>'
        doc += text(doc, x, 232, k, 9.5, "mono", wht, ls=1.4, opacity=.6)
        doc += text(doc, x, 256, v, 19, "med", wht)
    return doc.render(W, h, "743 World Profile. Inspire Endless.", defs)


def social_tile(key, name, handle):
    doc = Doc()
    w, h, x0, w0 = 168, 60, 4, 160
    if nature():
        doc += rect(x0 + .5, .5, w0 - 1, h - 1, T["card"], T["line"], 16)
    else:
        doc += rect(x0 + .5, .5, w0 - 1, h - 1, T["card"], T["line"])
        doc += brackets(x0, 0, w0, h, T["accent"], 8, 1.5)
    doc += icon(key, x0 + 16, 19, 22)
    doc += label(doc, x0 + 50, 26, name)
    doc += text(doc, x0 + 50, 43, handle, 11, "med")
    doc += icon("ph:arrow-up-right-bold", x0 + w0 - 22, 9, 12, T["faint"])
    return doc.render(w, h, f"{name} {handle}")


# ---- main ----------------------------------------------------------------------------------
def write(name, body):
    path = os.path.join(OUT, name)
    if not os.path.exists(path) or open(path, encoding="utf-8").read() != body:
        with open(path, "w", encoding="utf-8") as f:
            f.write(body)


def main():
    global GLY, T
    _check_grade_scale()
    os.makedirs(SRC, exist_ok=True)
    GLY = load_glyphs()
    d = fetch()
    d.update(profile_grade(d))
    for name, theme in THEMES.items():
        if FAMILY != "all" and theme["family"] != FAMILY:
            continue
        T = theme
        fam, mode = name.split("-")
        if mode == "light":
            write(f"hero-{fam}.svg", hero())
        write(f"dashboard-{name}.svg", dashboard(d))
        for slug, key, label_, handle in SOCIAL:
            write(f"social-{slug}-{name}.svg", social_tile(key, label_, handle))
    with open(ICON_CACHE, "w") as f:
        json.dump(_icons, f, indent=0, sort_keys=True)
    print("ok", FAMILY, {k: d[k] for k in ("commits", "prs", "issues", "reviews", "stars", "followers", "repos")},
          "grade", d["grade"], f"score {d['score']:.2f}", f"percentile {d['percentile']:.2f}")


# Usage note: `python3 scripts/generate.py` builds both styles; PROFILE_FAMILY=tech limits it to one.


if __name__ == "__main__":
    main()
