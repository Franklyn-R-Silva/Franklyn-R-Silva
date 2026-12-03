# -*- coding: utf-8 -*-
"""
Generate the terminal-style profile card (dark.svg + light.svg) from a photo.

Usage (from repo root):
    py scripts/build_profile.py

Edit the DATA dict (identity/contacts) and the CROP/COLS knobs below, then re-run.
Requires: Pillow  ->  py -m pip install pillow
"""
from PIL import Image, ImageOps, ImageEnhance
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "assets", "portrait.png")   # source photo
OUT_DIR = ROOT                                        # dark.svg / light.svg land here

# ---- ascii font metrics (must match the .ascii CSS emitted below) ----
FS_ASCII = 6.2
LH_ASCII = 6.2
ADV = FS_ASCII * 0.60          # monospace advance per char
COLS = 108                     # portrait width in characters (bigger = more detail)
CROP = (0.15, 0.12, 0.85, 0.67)  # cx0, cy0, cx1, cy1 as fractions of the photo
RAMP = " ..'':-~=++**cvxzsoaekw%8B#@@"   # dark -> light density ramp
BLACK_FLOOR = 48               # pixels darker than this render as empty background

# ---- identity data -----------------------------------------------------
DATA = {
    "user":  "franklyn@dev",
    "Subject":  "Franklyn Roberto",
    "Role":     "Flutter + Supabase Developer",
    "Origin":   "Arapiraca - AL, Brazil",
    "Status":   "7 systems in production",
    "Currently":"Contributing to supabase-flutter",
    "OpenSource":"4 pub.dev packages, all 160/160",
    "OpenTo":   "Full-time/Contract/Freelance · Remote",
    "Lang":     "Dart, TypeScript, Kotlin, SQL",
    "Mobile":   "Flutter: Android, web and desktop",
    "Frontend": "Next.js, Angular, React, Astro",
    "Backend":  "Supabase, NestJS, Node.js",
    "Database": "PostgreSQL, Oracle",
    "Mail":     "franklyn.dev.mobile@gmail.com",
    "Portfolio":"devfrs.com",
    "LinkedIn": "franklyn-roberto-dev",
    "Instagram":"@dev_franklyn_r.s",
    "WhatsApp": "+55 82 99991-5558",
    "Github":   "Franklyn-R-Silva",
}

# ---- dynamic data (recomputed on every build / daily via GitHub Actions) ----
import datetime
CODING_SINCE = datetime.date(2021, 1, 1)   # ajuste: quando você começou a codar
_today = datetime.date.today()
_days = (_today - CODING_SINCE).days
DATA["UptimeShort"] = f"up {_days}d"
SYNC = _today.strftime("%Y-%m-%d")

def _ago(iso):
    if not iso:
        return ""
    import datetime as d
    try:
        t = d.datetime.fromisoformat(iso.replace("Z", "+00:00"))
        s = (d.datetime.now(d.timezone.utc) - t).total_seconds()
        if s < 3600:
            return f"{int(s // 60)}m ago"
        if s < 86400:
            return f"{int(s // 3600)}h ago"
        return f"{int(s // 86400)}d ago"
    except Exception:
        return ""

# ---- live streak stats, scraped from github-readme-streak-stats at build time ----
# The daily `refresh-card` CI job re-runs this, keeping the numbers fresh.
# Returns None on any network/parse failure so the build never breaks (offline/CI hiccup).
def fetch_streak(user):
    import urllib.request, re
    url = f"https://github-readme-streak-stats.herokuapp.com/?user={user}"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "profile-card-build"})
        with urllib.request.urlopen(req, timeout=20) as r:
            svg = r.read().decode("utf-8", "ignore")
    except Exception:
        return None
    vals = [m.strip() for m in re.findall(r"<text[^>]*>([^<]+)</text>", svg)]
    nums = [v for v in vals if re.fullmatch(r"[\d,]+", v)]
    if len(nums) < 3:
        return None

    def num_before(label):
        if label not in vals:
            return None
        for j in range(vals.index(label) - 1, -1, -1):
            if re.fullmatch(r"[\d,]+", vals[j]):
                return vals[j]
        return None

    # current streak = the number carrying the 'currstreak' animation
    current = None
    for m in re.finditer(r"<text[^>]*>([\d,]+)</text>", svg):
        if "currstreak" in svg[max(0, m.start() - 180): m.start() + len(m.group(0))]:
            current = m.group(1)
            break
    total = num_before("Total Contributions") or nums[0]
    longest = num_before("Longest Streak") or nums[-1]
    if current is None:
        current = next((n for n in nums if n not in (total, longest)), nums[1])
    years = re.findall(r"(20\d\d)", " ".join(vals))
    since = min(years) if years else ""
    return {"total": total, "current": current, "longest": longest, "since": since}

# ---- GitHub API metrics (stars, forks, PRs, issues, followers, top languages) ----
# PUBLIC repos only, so a visitor can check every number on the profile. GH_PAT is
# deliberately not used here (it summed private repos: 278 stars / 257 repos).
# GITHUB_TOKEN only raises the rate limit. Languages by code bytes when authenticated.
def fetch_github(user):
    import urllib.request, json, collections
    tok = os.environ.get("GITHUB_TOKEN")
    def api(path):
        h = {"User-Agent": "profile-card", "Accept": "application/vnd.github+json"}
        if tok:
            h["Authorization"] = "Bearer " + tok
        with urllib.request.urlopen(urllib.request.Request("https://api.github.com" + path, headers=h), timeout=30) as r:
            return json.load(r)
    try:
        prof = api(f"/users/{user}")
        repos = []
        for pg in (1, 2, 3, 4):
            r = api(f"/users/{user}/repos?per_page=100&page={pg}&type=owner")
            repos += r
            if len(r) < 100:
                break
        own = [x for x in repos if not x.get("fork") and not x.get("private")]
        stars = sum(x.get("stargazers_count", 0) for x in own)
        forks = sum(x.get("forks_count", 0) for x in own)
        # languages: by code bytes when authenticated (accurate),
        # else by primary-language repo count (1 request, no per-repo calls).
        # Cap the per-repo calls to the most-recently-pushed repos to keep builds fast.
        by = collections.Counter()
        if tok:
            recent = sorted(own, key=lambda x: x.get("pushed_at") or "", reverse=True)[:80]
            for x in recent:
                try:
                    for l, b in api(f"/repos/{x['full_name']}/languages").items():
                        by[l] += b
                except Exception:
                    if x.get("language"):
                        by[x["language"]] += 1
        else:
            for x in own:
                if x.get("language"):
                    by[x["language"]] += 1
        tot = sum(by.values()) or 1
        langs = [(l, round(b / tot * 100)) for l, b in by.most_common(5)]
        repos_count = prof.get("public_repos")   # the count on the profile's Repositories tab
        # top repos by stars, most recent push, account age
        top = sorted((x for x in own if x["name"].lower() != user.lower()),   # skip this profile repo
                     key=lambda x: (x.get("stargazers_count", 0), x.get("pushed_at") or ""), reverse=True)[:3]
        top_repos = [(x["name"][:17], x.get("stargazers_count", 0), x.get("language") or "") for x in top]
        pushes = [x.get("pushed_at") for x in own if x.get("pushed_at")]
        last_push = _ago(max(pushes)) if pushes else ""
        joined = (prof.get("created_at") or "")[:4]
        age = (_today.year - int(joined)) if joined.isdigit() else ""
        try:
            prs = api(f"/search/issues?q=author:{user}+type:pr&per_page=1").get("total_count")
            iss = api(f"/search/issues?q=author:{user}+type:issue&per_page=1").get("total_count")
        except Exception:
            prs = iss = None
        return dict(followers=prof.get("followers"), following=prof.get("following"),
                    repos=repos_count, stars=stars, forks=forks, prs=prs, issues=iss,
                    langs=langs, top_repos=top_repos,
                    last_push=last_push, joined=joined, age=age)
    except Exception as e:
        print(f"fetch_github failed, metrics omitted: {e!r}", file=sys.stderr)
        return None

# ---- WakaTime coding hours per language (optional; needs WAKATIME_API_KEY secret) ----
# Tries all-time first (sums every year) and falls back to shorter ranges if the
# account plan doesn't expose it. Returns hours per language.
def fetch_wakatime():
    import urllib.request, json, base64
    key = os.environ.get("WAKATIME_API_KEY")
    if not key:
        return None
    auth = base64.b64encode(key.encode()).decode()
    for rng, label in [("all_time", "ALL TIME"), ("last_year", "LAST YEAR"),
                       ("last_30_days", "LAST 30 DAYS"), ("last_7_days", "LAST 7 DAYS")]:
        try:
            url = f"https://wakatime.com/api/v1/users/current/stats/{rng}"
            req = urllib.request.Request(url, headers={"Authorization": "Basic " + auth})
            with urllib.request.urlopen(req, timeout=25) as r:
                data = json.load(r)["data"]
        except Exception:
            continue
        langs = []
        for l in data.get("languages", []):
            if l["name"].lower() == "other":
                continue
            h, m = int(l.get("hours", 0)), int(l.get("minutes", 0))
            short = f"{h}h{m:02d}m" if h else f"{m}m"
            langs.append((l["name"], short, round(l.get("percent", 0))))
            if len(langs) >= 5:
                break
        if langs:
            eds = data.get("editors", [])
            oss = data.get("operating_systems", [])
            return dict(total=data.get("human_readable_total", ""), langs=langs, range=label,
                        daily=data.get("human_readable_daily_average", ""),
                        editor=eds[0]["name"] if eds else "",
                        os=oss[0]["name"] if oss else "")
    return None

# ---- contribution heatmap (GraphQL incl. private via token, else public REST) ----
def fetch_heatmap(user):
    import urllib.request, json
    tok = os.environ.get("GH_PAT") or os.environ.get("GITHUB_TOKEN")
    if tok:
        try:
            q = ('{"query":"query{user(login:\\"%s\\"){contributionsCollection'
                 '{contributionCalendar{weeks{contributionDays{contributionCount weekday}}}}}}"}' % user)
            req = urllib.request.Request("https://api.github.com/graphql", data=q.encode(),
                                         headers={"Authorization": "Bearer " + tok,
                                                  "User-Agent": "profile-card",
                                                  "Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=25) as r:
                weeks = json.load(r)["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
            grid = []
            for w in weeks:
                col = [0] * 7
                for dd in w["contributionDays"]:
                    col[dd["weekday"]] = dd["contributionCount"]
                grid.append(col)
            if grid:
                return grid
        except Exception:
            pass
    try:  # public fallback
        import datetime as d
        with urllib.request.urlopen(f"https://github-contributions-api.jogruber.de/v4/{user}?y=last", timeout=25) as r:
            days = json.load(r).get("contributions", [])
        grid, col = [], [0] * 7
        for c in days:
            wd = (d.date.fromisoformat(c["date"]).weekday() + 1) % 7   # Sun=0..Sat=6
            col[wd] = c.get("count", 0)
            if wd == 6:
                grid.append(col); col = [0] * 7
        if any(col):
            grid.append(col)
        return grid or None
    except Exception:
        return None

STREAK = fetch_streak(DATA["Github"])
GH = fetch_github(DATA["Github"])
WAKA = fetch_wakatime()
HEAT = fetch_heatmap(DATA["Github"])

# ------------------------------------------------------------------ ascii
def gen_ascii():
    base = Image.open(SRC).convert("L")
    W, H = base.size
    cx0, cy0, cx1, cy1 = CROP
    crop = base.crop((int(cx0*W), int(cy0*H), int(cx1*W), int(cy1*H)))
    crop = ImageOps.autocontrast(crop, cutoff=1)
    crop = ImageEnhance.Contrast(crop).enhance(1.35)
    crop = ImageEnhance.Brightness(crop).enhance(1.12)
    crop = crop.point(lambda v: 0 if v < BLACK_FLOOR else v)
    aspect = crop.size[0] / crop.size[1]
    rows = round(COLS * ADV / (LH_ASCII * aspect))
    small = crop.resize((COLS, rows), Image.LANCZOS)
    px = small.load()
    n = len(RAMP)
    return ["".join(RAMP[min(n-1, int(px[x, y]/256*n))] for x in range(COLS))
            for y in range(rows)]

def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

# ------------------------------------------------------------------ layout
L_X, L_Y, L_W, L_H = 14, 10, 488, 500      # top-left panel (VISUAL.MAP)
R_X, R_Y, R_W, R_H = 508, 10, 655, 500     # top-right panel (SYSTEM.INFO)
M_X, M_Y, M_W, M_H = 14, 532, 1149, 184    # 3rd card (SYSTEM.METRICS), full width
N_X, N_Y, N_W, N_H = 14, M_Y + M_H + 16, 1149, 204   # 4th card (GIT.ACTIVITY)
CANVAS_H = 38 + N_Y + N_H + 14             # dynamic overall canvas height

LINES = [
    ("head", DATA["user"]),
    ("kv",  "Subject",  DATA["Subject"]),
    ("kv",  "Role",     DATA["Role"]),
    ("kv",  "Origin",   DATA["Origin"]),
    ("kv",  "Status",   DATA["Status"]),
    ("kv",  "Currently",DATA["Currently"]),
    ("kv",  "OpenSource", DATA["OpenSource"]),
    ("blank",),
    ("kv2", "Core", "Lang",     DATA["Lang"]),
    ("kv2", "Core", "Mobile",   DATA["Mobile"]),
    ("kv2", "Core", "Frontend", DATA["Frontend"]),
    ("kv2", "Core", "Backend",  DATA["Backend"]),
    ("kv2", "Core", "Database", DATA["Database"]),
    ("blank",),
    ("kv2", "Open", "To",       DATA["OpenTo"]),
    ("blank",),
    ("sec", "Contact"),
    ("kv2", "Grid", "Mail",      DATA["Mail"]),
    ("kv2", "Grid", "Portfolio", DATA["Portfolio"]),
    ("kv2", "Grid", "LinkedIn",  DATA["LinkedIn"]),
    ("kv2", "Grid", "Instagram", DATA["Instagram"]),
    ("kv2", "Grid", "WhatsApp",  DATA["WhatsApp"]),
    ("kv2", "Grid", "Github",    DATA["Github"]),
]

VALUE_COL = 33
TX, TY0, TSTEP = 520, 56, 19

def build_line_tspans(kind, parts, y):
    if kind == "head":
        dash = " -" + "—"*30 + "-—-"
        return (f'<tspan x="{TX}" y="{y}" class="head">{esc(parts[0])}</tspan>'
                f'<tspan class="cc">  ·  </tspan>'
                f'<tspan class="accent">{esc(DATA["UptimeShort"])}</tspan>'
                f'<tspan class="cc">{dash}</tspan>')
    if kind == "sec":
        dash = " -" + "—"*44 + "-—-"
        return (f'<tspan x="{TX}" y="{y}" class="accent">- {esc(parts[0])}</tspan>'
                f'<tspan class="cc">{dash}</tspan>')
    if kind == "sec2":
        dash = " -" + "—"*28 + "-—-"
        return (f'<tspan x="{TX}" y="{y}" class="accent">- {esc(parts[0])}</tspan>'
                f'<tspan class="cc">  ·  </tspan>'
                f'<tspan class="value">{esc(parts[1])}</tspan>'
                f'<tspan class="cc">{dash}</tspan>')
    if kind == "blank":
        return f'<tspan x="{TX}" y="{y}" class="cc">. </tspan>'
    if kind == "txt":
        return (f'<tspan x="{TX}" y="{y}" class="cc">. </tspan>'
                f'<tspan class="value">{esc(parts[0])}</tspan>')
    if kind == "kv":
        label, value = parts
        dots = "." * max(3, VALUE_COL - (2 + len(label) + 2) - 1)
        return (f'<tspan x="{TX}" y="{y}" class="cc">. </tspan>'
                f'<tspan class="key">{esc(label)}</tspan>'
                f'<tspan class="cc">: {dots} </tspan>'
                f'<tspan class="value">{esc(value)}</tspan>')
    if kind == "kv2":
        a, b, value = parts
        dots = "." * max(3, VALUE_COL - (2 + len(a) + 1 + len(b) + 2) - 1)
        return (f'<tspan x="{TX}" y="{y}" class="cc">. </tspan>'
                f'<tspan class="key">{esc(a)}</tspan><tspan class="cc">.</tspan>'
                f'<tspan class="key">{esc(b)}</tspan>'
                f'<tspan class="cc">: {dots} </tspan>'
                f'<tspan class="value">{esc(value)}</tspan>')
    return ""

# ------------------------------------------------------------------ palette
PALETTES = {
    "dark": dict(
        bg0="#0B1120", bg1="#050816",
        g1="#22D3EE", g2="#7C3AED", g3="#38BDF8",
        b1="#7C3AED", b2="#22D3EE", b3="#10B981",
        key="#22D3EE", value="#E5E7EB", cc="#475569", head="#7C3AED",
        accent="#10B981", term="#64748B", scan="#F87171",
        ptitle="#38BDF8", scanfill="#22D3EE", scanhi="#A5F3FC",
        scanlo="#7C3AED", scanline="#7DD3FC", titlebar="#0B1120",
        scanblend="screen", scanop="0.75", glow="1.5", asciiglow="1.1",
        ghost1="#FF2E63", ghost2="#22D3EE", ghostblend="screen",
        heat=["#0f1b2e", "#0e7490", "#22D3EE", "#7C3AED", "#c084fc"]),
    "light": dict(   # monochrome: black on light (no purple/lilac/blue)
        bg0="#F1F5F9", bg1="#E2E8F0",
        g1="#0F172A", g2="#475569", g3="#000000",
        b1="#0F172A", b2="#000000", b3="#334155",
        key="#000000", value="#111827", cc="#94A3B8", head="#000000",
        accent="#000000", term="#475569", scan="#DC2626",
        ptitle="#334155", scanfill="#334155", scanhi="#0F172A",
        scanlo="#334155", scanline="#CBD5E1", titlebar="#F8FAFC",
        scanblend="multiply", scanop="0.55", glow="0.7", asciiglow="0.5",
        ghost1="#334155", ghost2="#475569", ghostblend="multiply",
        heat=["#e2e8f0", "#94a3b8", "#64748b", "#334155", "#000000"]),
}

def render_metrics(p, begin):
    """3rd full-width card: SYSTEM.METRICS dashboard (auto-fetched numbers)."""
    if not (STREAK or GH):
        return ""
    RS = 20
    hy = M_Y + 56        # column header baseline
    ry0 = M_Y + 80       # first data row baseline

    def column(x, header, rows, field=11):
        out = [f'<text x="{x}" y="{hy}" class="mhead">{esc(header)}</text>']
        for k, (lab, val) in enumerate(rows):
            dots = "." * max(2, field - len(lab))
            out.append(
                f'<text x="{x}" y="{ry0 + k*RS}"><tspan class="mkey">{esc(lab)}</tspan>'
                f'<tspan class="mcc"> {dots} </tspan><tspan class="mval">{esc(str(val))}</tspan></text>')
        return "".join(out)

    cols = []
    if STREAK:
        cols.append(column(40, "CONTRIBUTIONS", [
            ("total", STREAK["total"]), ("current", f'{STREAK["current"]}d'),
            ("longest", f'{STREAK["longest"]}d'), ("since", STREAK["since"])]))
    if GH:
        cols.append(column(340, "IMPACT", [
            ("stars", GH["stars"]), ("forks", GH["forks"]),
            ("pull reqs", "—" if GH["prs"] is None else GH["prs"]),
            ("issues", "—" if GH["issues"] is None else GH["issues"])]))
        cols.append(column(630, "NETWORK", [
            ("followers", GH["followers"]), ("following", GH["following"]),
            ("repos", GH["repos"])]))
    # LANGUAGES column: prefer WakaTime hours (real coding time, incl. private repos);
    # fall back to GitHub repo languages (%). Bars are rects that grow in on reveal.
    lang, hdr, items = "", None, []
    if WAKA and WAKA.get("langs"):
        hdr = f'LANGUAGES · {WAKA.get("range", "")}'.strip(" ·")
        items = [(n, p, s) for (n, s, p) in WAKA["langs"][:5]]      # (name, pct, value)
    elif GH and GH.get("langs"):
        hdr = "LANGUAGES"
        items = [(n, p, f"{p}%") for (n, p) in GH["langs"]]
    if items:
        bx, bw = 986, 74
        lang = f'<text x="880" y="{hy}" class="mhead">{esc(hdr)}</text>'
        for k, (name, pct, val) in enumerate(items):
            yy = ry0 + k * RS
            w = max(3, round(pct / 100 * bw))
            gb = begin + 0.35 + k * 0.08
            lang += (f'<text x="880" y="{yy}" class="mkey">{esc(name[:12])}</text>'
                     f'<rect x="{bx}" y="{yy - 9}" width="{w}" height="10" rx="2" fill="url(#asciiGrad)">'
                     f'<animate attributeName="width" from="0" to="{w}" dur="0.6s" begin="{gb:.2f}s" '
                     f'fill="freeze" calcMode="spline" keySplines="0.2 0.8 0.2 1"/></rect>'
                     f'<text x="{bx + bw + 8}" y="{yy}" class="mval">{esc(val)}</text>')
    waka = ""
    # grand-total coding time + daily average + editor/OS at the bottom of the panel
    if WAKA and WAKA.get("total"):
        extra = ""
        if WAKA.get("daily"):
            extra += f' · avg {WAKA["daily"]}/day'
        if WAKA.get("editor"):
            extra += f' · {WAKA["editor"]}'
        if WAKA.get("os"):
            extra += f' · {WAKA["os"]}'
        waka = (f'<text x="40" y="{M_Y + M_H - 16}"><tspan class="mhead">CODE TIME · {esc(WAKA.get("range",""))}  </tspan>'
                f'<tspan class="mval">{esc(WAKA["total"])} total{esc(extra)}</tspan></text>')

    return (
        f'<g opacity="0">'
        f'<rect x="{M_X}" y="{M_Y}" width="{M_W}" height="{M_H}" rx="14" fill="{p["bg0"]}" '
        f'fill-opacity="0.35" stroke="url(#borderGrad)" stroke-width="1" opacity="0.35"/>'
        f'<text x="{M_X + 20}" y="{M_Y + 26}" class="panel-title">SYSTEM.METRICS</text>'
        f'<text x="{M_X + M_W - 20}" y="{M_Y + 26}" text-anchor="end" class="mcc">synced {SYNC}</text>'
        f'{"".join(cols)}{lang}{waka}'
        f'<animate attributeName="opacity" values="0;1" dur="0.7s" begin="{begin:.2f}s" fill="freeze"/>'
        f'<animateTransform attributeName="transform" type="translate" from="0 16" to="0 0" '
        f'dur="0.6s" begin="{begin:.2f}s" fill="freeze" calcMode="spline" keySplines="0.25 0.1 0.25 1"/>'
        f'</g>')

def render_activity(p, begin):
    """4th full-width card: contribution heatmap + top repos + freshness."""
    if not (HEAT or (GH and GH.get("top_repos"))):
        return ""
    heat = p["heat"]
    cell, gap = 10, 1
    # --- contribution heatmap (left) ---
    hm = ""
    if HEAT:
        weeks = HEAT[-53:]
        mx = max((max(w) for w in weeks), default=1) or 1
        hx, hy = N_X + 26, N_Y + 70
        cells = []
        for i, w in enumerate(weeks):    # one <g> per week column -> wave reveal
            rects = "".join(
                f'<rect x="{hx + i*(cell+gap)}" y="{hy + j*(cell+gap)}" width="{cell}" height="{cell}" '
                f'rx="2" fill="{heat[0 if c <= 0 else min(4, 1 + int(c / mx * 3.999))]}"/>'
                for j, c in enumerate(w))
            cb = begin + 0.4 + i * 0.016
            cells.append(f'<g opacity="0">{rects}'
                         f'<animate attributeName="opacity" values="0;1" dur="0.28s" begin="{cb:.2f}s" fill="freeze"/></g>')
        ly = hy + 7 * (cell + gap) + 14
        leg = f'<text x="{hx}" y="{ly}" class="mcc" style="font-size:11px">less</text>'
        for k in range(5):
            leg += f'<rect x="{hx + 32 + k*13}" y="{ly - 9}" width="10" height="10" rx="2" fill="{heat[k]}"/>'
        leg += f'<text x="{hx + 32 + 5*13 + 6}" y="{ly}" class="mcc" style="font-size:11px">more</text>'
        hm = (f'<text x="{N_X + 26}" y="{N_Y + 56}" class="mhead">CONTRIBUTION MATRIX · 1 YEAR</text>'
              + "".join(cells) + leg)
    # --- top repos + activity (right) ---
    rx = N_X + 720
    right = ""
    if GH and GH.get("top_repos"):
        right += f'<text x="{rx}" y="{N_Y + 56}" class="mhead">TOP REPOS</text>'
        for k, (name, stars, langn) in enumerate(GH["top_repos"]):
            meta = f'{stars}★' + (f' {langn}' if langn else "")
            dots = "." * max(2, 20 - len(name))
            right += (f'<text x="{rx}" y="{N_Y + 80 + k*20}"><tspan class="mkey">{esc(name)}</tspan>'
                      f'<tspan class="mcc"> {dots} </tspan><tspan class="mval">{esc(meta)}</tspan></text>')
    if GH:
        rows = []
        if GH.get("last_push"):
            rows.append(("last push", GH["last_push"]))
        if GH.get("joined"):
            rows.append(("on GitHub", f'since {GH["joined"]} · {GH["age"]}y'))
        if rows:
            right += f'<text x="{rx}" y="{N_Y + 146}" class="mhead">ACTIVITY</text>'
            for k, (labn, val) in enumerate(rows):
                dots = "." * max(2, 12 - len(labn))
                right += (f'<text x="{rx}" y="{N_Y + 166 + k*18}"><tspan class="mkey">{esc(labn)}</tspan>'
                          f'<tspan class="mcc"> {dots} </tspan><tspan class="mval">{esc(val)}</tspan></text>')
    return (f'<g opacity="0">'
            f'<rect x="{N_X}" y="{N_Y}" width="{N_W}" height="{N_H}" rx="14" fill="{p["bg0"]}" '
            f'fill-opacity="0.35" stroke="url(#borderGrad)" stroke-width="1" opacity="0.35"/>'
            f'<text x="{N_X + 20}" y="{N_Y + 26}" class="panel-title">GIT.ACTIVITY</text>'
            f'{hm}{right}'
            f'<animate attributeName="opacity" values="0;1" dur="0.7s" begin="{begin:.2f}s" fill="freeze"/>'
            f'<animateTransform attributeName="transform" type="translate" from="0 16" to="0 0" '
            f'dur="0.6s" begin="{begin:.2f}s" fill="freeze" calcMode="spline" keySplines="0.25 0.1 0.25 1"/>'
            f'</g>')

def build_svg(theme, ascii_lines):
    p = PALETTES[theme]
    rows = len(ascii_lines)
    block_h = rows * LH_ASCII
    block_w = COLS * ADV
    ax = L_X + (L_W - block_w) / 2 + 4
    # center on the *visible* content (ascii has blank rows at the top/bottom),
    # so the portrait isn't stuck to the panel's bottom edge
    nb = [i for i, l in enumerate(ascii_lines) if l.strip()]
    top_i, bot_i = (nb[0], nb[-1]) if nb else (0, rows - 1)
    content_h = (bot_i - top_i + 1) * LH_ASCII
    ay0 = L_Y + (L_H - content_h) / 2 + FS_ASCII - top_i * LH_ASCII
    reveal_to = block_h + 30

    at = [f'<tspan x="{ax:.1f}" y="{ay0 + i*LH_ASCII:.2f}" xml:space="preserve">{esc(line)}</tspan>'
          for i, line in enumerate(ascii_lines)]
    ascii_block = "\n".join(at)

    # --- CRT power-on, then boot intro, then data reveals ---
    CRT = 1.05                     # old-TV turn-on finishes ~here
    BOOT_END = CRT + 2.55
    reveal_begin = BOOT_END - 0.25
    boot_lines = [
        ("> booting devOS v4.8", "value"),
        ("> mounting /home/franklyn/identity", "value"),
        ("> decrypting profile ........ ", "value", "OK", "accent"),
        ("> access granted", "accent"),
    ]
    boot_items = []
    for j, bl in enumerate(boot_lines):
        by = 70 + j * 26
        b_open = CRT + 0.2 + j * 0.5
        seg = f'<tspan class="{bl[1]}" style="font-size:14px">{esc(bl[0])}</tspan>'
        if len(bl) > 2:
            seg += f'<tspan class="{bl[3]}" style="font-size:14px">{esc(bl[2])}</tspan>'
        boot_items.append(
            f'<text x="528" y="{by}" opacity="0">{seg}'
            f'<animate attributeName="opacity" values="0;1" dur="0.18s" begin="{b_open:.2f}s" fill="freeze"/></text>')
    boot_svg = (f'<g id="boot" filter="url(#softGlow)">'
                + "".join(boot_items)
                + f'<animate attributeName="opacity" values="1;1;0" keyTimes="0;0.85;1" '
                  f'dur="{BOOT_END:.2f}s" fill="freeze"/></g>')

    clips, texts = [], []
    for i, spec in enumerate(LINES):
        y = TY0 + i * TSTEP
        begin = BOOT_END + i * 0.10
        clips.append(
            f'<clipPath id="lc{i}"><rect x="500" y="{y-16}" width="0" height="24">'
            f'<animate attributeName="width" from="0" to="690" dur="0.34s" '
            f'begin="{begin:.2f}s" fill="freeze"/></rect></clipPath>')
        inner = build_line_tspans(spec[0], spec[1:], y)
        flt = ' filter="url(#softGlow)"' if spec[0] in ("head", "sec", "sec2") else ""
        texts.append(f'<g clip-path="url(#lc{i})"><text x="{TX}" y="0" fill="{p["value"]}"{flt}>{inner}</text></g>')
    clips_s = "".join(clips)
    texts_s = "\n".join(texts)

    # --- RGB chromatic-aberration ghosts on the name (flash during glitch) ---
    gy = TY0
    ghost_op = 'values="0;0;0.65;0;0.5;0;0" keyTimes="0;0.71;0.735;0.76;0.8;0.84;1" dur="7s" repeatCount="indefinite"'
    ghost_style = "font-family:'Courier New',Consolas,monospace;font-size:17px;font-weight:bold"
    ghosts = (
        f'<g style="mix-blend-mode:{p["ghostblend"]}">'
        f'<text x="{TX-4}" y="{gy}" style="{ghost_style};fill:{p["ghost1"]}" opacity="0">{esc(DATA["user"])}'
        f'<animate attributeName="opacity" {ghost_op}/></text>'
        f'<text x="{TX+4}" y="{gy}" style="{ghost_style};fill:{p["ghost2"]}" opacity="0">{esc(DATA["user"])}'
        f'<animate attributeName="opacity" {ghost_op}/></text></g>')

    prompt_y = TY0 + len(LINES) * TSTEP
    cursor_begin = BOOT_END + len(LINES) * 0.10
    metrics_svg = render_metrics(p, BOOT_END + len(LINES) * 0.10 + 0.2)
    activity_svg = render_activity(p, BOOT_END + len(LINES) * 0.10 + 0.5)

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="1180" height="{CANVAS_H}" viewBox="0 0 1180 {CANVAS_H}">
<defs>
  <linearGradient id="asciiGrad" x1="0%" y1="0%" x2="100%" y2="100%">
    <stop offset="0%" stop-color="{p['g1']}"><animate attributeName="stop-color" values="{p['g1']};{p['g2']};{p['g3']};{p['g1']}" dur="9s" repeatCount="indefinite"/></stop>
    <stop offset="100%" stop-color="{p['g2']}"><animate attributeName="stop-color" values="{p['g2']};{p['g3']};{p['g1']};{p['g2']}" dur="9s" repeatCount="indefinite"/></stop>
  </linearGradient>
  <linearGradient id="borderGrad" x1="0%" y1="0%" x2="100%" y2="100%">
    <stop offset="0%" stop-color="{p['b1']}"/><stop offset="50%" stop-color="{p['b2']}"/><stop offset="100%" stop-color="{p['b3']}"/>
  </linearGradient>
  <radialGradient id="bgGlow" cx="30%" cy="20%" r="80%">
    <stop offset="0%" stop-color="{p['bg0']}"/><stop offset="100%" stop-color="{p['bg1']}"/>
  </radialGradient>
  <linearGradient id="scanGrad" x1="0%" y1="0%" x2="0%" y2="100%">
    <stop offset="0%" stop-color="{p['scanfill']}" stop-opacity="0"/>
    <stop offset="45%" stop-color="{p['scanfill']}" stop-opacity="0.05"/>
    <stop offset="50%" stop-color="{p['scanhi']}" stop-opacity="0.65"/>
    <stop offset="55%" stop-color="{p['scanfill']}" stop-opacity="0.05"/>
    <stop offset="100%" stop-color="{p['scanlo']}" stop-opacity="0"/>
  </linearGradient>
  <pattern id="scanlines" width="4" height="4" patternUnits="userSpaceOnUse">
    <rect width="4" height="1" fill="{p['scanline']}" opacity="0.05"/>
  </pattern>
  <filter id="softGlow" x="-30%" y="-30%" width="160%" height="160%">
    <feGaussianBlur stdDeviation="{p['glow']}" result="b"/>
    <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
  </filter>
  <filter id="asciiGlow" x="-20%" y="-20%" width="140%" height="140%">
    <feGaussianBlur stdDeviation="{p['asciiglow']}" result="b"/>
    <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
  </filter>
  <filter id="glitch" x="-6%" y="-3%" width="112%" height="106%">
    <feTurbulence type="fractalNoise" baseFrequency="0.00001 0.4" numOctaves="1" seed="4" result="noise">
      <animate attributeName="seed" values="4;19;7;23;11;4" keyTimes="0;0.71;0.75;0.8;0.86;1" dur="7s" calcMode="discrete" repeatCount="indefinite"/>
    </feTurbulence>
    <feDisplacementMap in="SourceGraphic" in2="noise" xChannelSelector="R" yChannelSelector="G" scale="0" result="disp">
      <animate attributeName="scale" values="0;0;22;3;14;0;0" keyTimes="0;0.71;0.735;0.76;0.8;0.84;1" dur="7s" repeatCount="indefinite"/>
    </feDisplacementMap>
  </filter>
  <mask id="revealMask" maskUnits="userSpaceOnUse" x="0" y="0" width="1180" height="{CANVAS_H + 10}">
    <rect x="0" y="0" width="1180" height="0" fill="#fff">
      <animate attributeName="height" from="0" to="{reveal_to:.0f}" dur="2.4s" begin="{reveal_begin:.2f}s" fill="freeze" calcMode="spline" keySplines="0.25 0.1 0.25 1"/>
    </rect>
  </mask>
  <clipPath id="cardClip"><rect x="0" y="0" width="1180" height="{CANVAS_H}" rx="18"/></clipPath>
  {clips_s}
  <style>
    .ascii  {{ font-family: 'Courier New', Consolas, monospace; font-size: {FS_ASCII}px; fill: url(#asciiGrad); letter-spacing: 0px; }}
    .key    {{ font-family: 'Courier New', Consolas, monospace; font-size: 15px; fill: {p['key']}; font-weight: bold; }}
    .value  {{ font-family: 'Courier New', Consolas, monospace; font-size: 15px; fill: {p['value']}; }}
    .cc     {{ font-family: 'Courier New', Consolas, monospace; font-size: 15px; fill: {p['cc']}; }}
    .head   {{ font-family: 'Courier New', Consolas, monospace; font-size: 17px; fill: {p['head']}; font-weight: bold; }}
    .accent {{ font-family: 'Courier New', Consolas, monospace; font-size: 15px; fill: {p['accent']}; font-weight: bold; }}
    text, tspan {{ white-space: pre; }}
    .term-label {{ font-family: 'Courier New', Consolas, monospace; font-size: 12px; fill: {p['term']}; letter-spacing: 0.5px; }}
    .scan-label {{ font-family: 'Courier New', Consolas, monospace; font-size: 10px; fill: {p['scan']}; letter-spacing: 1px; }}
    .panel-title {{ font-family: 'Courier New', Consolas, monospace; font-size: 11px; fill: {p['ptitle']}; letter-spacing: 2px; opacity: 0.7; }}
    .cursor-blink {{ fill: {p['scanfill']}; }}
    .mhead {{ font-family: 'Courier New', Consolas, monospace; font-size: 11px; fill: {p['accent']}; font-weight: bold; letter-spacing: 1.5px; }}
    .mkey  {{ font-family: 'Courier New', Consolas, monospace; font-size: 13px; fill: {p['key']}; font-weight: bold; }}
    .mcc   {{ font-family: 'Courier New', Consolas, monospace; font-size: 13px; fill: {p['cc']}; }}
    .mval  {{ font-family: 'Courier New', Consolas, monospace; font-size: 13px; fill: {p['value']}; }}
  </style>
</defs>

<rect width="1180" height="{CANVAS_H}" rx="18" fill="url(#bgGlow)"/>
<rect width="1180" height="{CANVAS_H}" rx="18" fill="url(#scanlines)"/>

<g filter="url(#glitch)">
<g id="titlebar">
  <rect x="3" y="3" width="1174" height="34" rx="16" fill="{p['titlebar']}" fill-opacity="0.85"/>
  <circle cx="24" cy="20" r="5" fill="#EF4444"><animate attributeName="opacity" values="1;0.55;1" dur="4s" repeatCount="indefinite"/></circle>
  <circle cx="42" cy="20" r="5" fill="#F59E0B"><animate attributeName="opacity" values="1;0.55;1" dur="4s" begin="0.3s" repeatCount="indefinite"/></circle>
  <circle cx="60" cy="20" r="5" fill="#10B981"><animate attributeName="opacity" values="1;0.55;1" dur="4s" begin="0.6s" repeatCount="indefinite"/></circle>
  <text x="590" y="25" text-anchor="middle" class="term-label">{esc(DATA["user"])} ~ % ./profile.sh --live</text>
  <circle cx="1082" cy="20" r="4" fill="{p['scan']}"><animate attributeName="opacity" values="1;0.15;1" dur="1.1s" repeatCount="indefinite"/></circle>
  <text x="1092" y="24" class="scan-label">SCANNING</text>
</g>

<g transform="translate(0,38)">
  <rect x="{L_X}" y="{L_Y}" width="{L_W}" height="{L_H}" rx="14" fill="{p['bg0']}" fill-opacity="0.35" stroke="url(#borderGrad)" stroke-width="1" opacity="0.35"/>
  <rect x="{R_X}" y="{R_Y}" width="{R_W}" height="{R_H}" rx="14" fill="{p['bg0']}" fill-opacity="0.35" stroke="url(#borderGrad)" stroke-width="1" opacity="0.35"/>
  <text x="30" y="34" class="panel-title">VISUAL.MAP</text>
  <text x="524" y="34" class="panel-title">SYSTEM.INFO</text>

  <g mask="url(#revealMask)">
  <text class="ascii" filter="url(#asciiGlow)">
{ascii_block}
  <animate attributeName="opacity" values="0.88;1;0.93;1;0.9" dur="3.8s" begin="2.4s" repeatCount="indefinite"/>
  </text>
  </g>

  {texts_s}

  {ghosts}

  {boot_svg}

  <g opacity="0">
    <animate attributeName="opacity" values="0;1" dur="0.3s" begin="{cursor_begin - 0.2:.2f}s" fill="freeze"/>
    <text x="522" y="{prompt_y}" class="accent">&gt;</text>
    <rect x="537" y="{prompt_y - 13}" width="9" height="16" class="cursor-blink">
      <animate attributeName="opacity" values="1;1;0;0" keyTimes="0;0.5;0.5;1" dur="1.05s" repeatCount="indefinite"/>
    </rect>
  </g>

  {metrics_svg}

  {activity_svg}
</g>
</g>

<!-- glitch tear band: flashes and jumps during the glitch burst -->
<rect x="0" width="1180" height="7" y="200" fill="{p['scanhi']}" opacity="0" style="mix-blend-mode:{p['scanblend']}">
  <animate attributeName="opacity" values="0;0;0.55;0.1;0.4;0" keyTimes="0;0.71;0.735;0.76;0.8;0.85" dur="7s" repeatCount="indefinite"/>
  <animate attributeName="y" values="210;210;150;330;110;110" keyTimes="0;0.71;0.735;0.76;0.8;1" dur="7s" calcMode="discrete" repeatCount="indefinite"/>
  <animate attributeName="height" values="7;7;5;14;3;7" keyTimes="0;0.71;0.735;0.76;0.8;1" dur="7s" calcMode="discrete" repeatCount="indefinite"/>
</rect>

<rect x="0" y="-90" width="1180" height="90" fill="url(#scanGrad)" opacity="{p['scanop']}" style="mix-blend-mode:{p['scanblend']}">
  <animateTransform attributeName="transform" type="translate" from="0 -90" to="0 {CANVAS_H + 90}" dur="4.6s" repeatCount="indefinite"/>
</rect>

<rect x="3" y="3" width="1174" height="{CANVAS_H - 6}" rx="16" fill="none" stroke="url(#borderGrad)" stroke-width="2" opacity="0.8">
  <animate attributeName="opacity" values="0.5;0.95;0.5" dur="3.2s" repeatCount="indefinite"/>
</rect>

<!-- CRT power-on: shutters retract from a center line, tube-strike, flash -->
<g clip-path="url(#cardClip)">
  <rect x="0" y="0" width="1180" height="{CANVAS_H//2}" fill="url(#bgGlow)">
    <animateTransform attributeName="transform" type="translate" from="0 0" to="0 -{CANVAS_H//2}" dur="0.5s" begin="0.42s" fill="freeze" calcMode="spline" keySplines="0.5 0 0.7 1"/>
  </rect>
  <rect x="0" y="{CANVAS_H//2}" width="1180" height="{CANVAS_H - CANVAS_H//2}" fill="url(#bgGlow)">
    <animateTransform attributeName="transform" type="translate" from="0 0" to="0 {CANVAS_H - CANVAS_H//2}" dur="0.5s" begin="0.42s" fill="freeze" calcMode="spline" keySplines="0.5 0 0.7 1"/>
  </rect>
  <rect x="590" y="{CANVAS_H//2 - 2}" width="0" height="3.5" fill="{p['scanhi']}" opacity="0" style="mix-blend-mode:{p['scanblend']}">
    <animate attributeName="width" values="0;1180" dur="0.36s" begin="0s" fill="freeze" calcMode="spline" keySplines="0.2 0.8 0.2 1"/>
    <animate attributeName="x" values="590;0" dur="0.36s" begin="0s" fill="freeze" calcMode="spline" keySplines="0.2 0.8 0.2 1"/>
    <animate attributeName="opacity" values="0;1;0.9;0" keyTimes="0;0.18;0.5;1" dur="0.95s" begin="0s" fill="freeze"/>
  </rect>
  <rect x="0" y="0" width="1180" height="{CANVAS_H}" fill="#EAF6FF" opacity="0">
    <animate attributeName="opacity" values="0;0;0.4;0;0.12;0" keyTimes="0;0.42;0.52;0.62;0.7;1" dur="1.15s" begin="0s" fill="freeze"/>
  </rect>
</g>
</svg>
'''

# ---- package pin cards for the README ----
# Drawn here because the public github-readme-stats instance answers 503 DEPLOYMENT_PAUSED.
# Same look as its pin card (default / github_dark themes). A failed fetch keeps the old file.
PINS = ["tidy_imports", "supabase_realtime_push", "mosaic_grid", "drawer_rail"]
PIN_DIR = os.path.join(ROOT, "pins")
PIN_THEMES = {
    "light": dict(bg="#fffefe", border="#e4e2e2", title="#2f80ed", text="#434d58", icon="#586069"),
    "dark":  dict(bg="#0d1117", border="#30363d", title="#58a6ff", text="#c3d1d9", icon="#1f6feb"),
}
LANG_COLORS = {"Dart": "#00B4AB", "Kotlin": "#A97BFF", "PLpgSQL": "#336790", "TypeScript": "#3178c6",
               "JavaScript": "#f1e05a", "Python": "#3572A5", "Java": "#b07219"}
ICON_REPO = "M2 2.5A2.5 2.5 0 014.5 0h8.75a.75.75 0 01.75.75v12.5a.75.75 0 01-.75.75h-2.5a.75.75 0 110-1.5h1.75v-2h-8a1 1 0 00-.714 1.7.75.75 0 01-1.072 1.05A2.495 2.495 0 012 11.5v-9zm10.5-1V9h-8c-.356 0-.694.074-1 .208V2.5a1 1 0 011-1h8zM5 12.25v3.25a.25.25 0 00.4.2l1.45-1.087a.25.25 0 01.3 0L8.6 15.7a.25.25 0 00.4-.2v-3.25a.25.25 0 00-.25-.25h-3.5a.25.25 0 00-.25.25z"
ICON_STAR = "M8 .25a.75.75 0 01.673.418l1.882 3.815 4.21.612a.75.75 0 01.416 1.279l-3.046 2.97.719 4.192a.75.75 0 01-1.088.791L8 12.347l-3.766 1.98a.75.75 0 01-1.088-.79l.72-4.194L.818 6.374a.75.75 0 01.416-1.28l4.21-.611L7.327.668A.75.75 0 018 .25zm0 2.445L6.615 5.5a.75.75 0 01-.564.41l-3.097.45 2.24 2.184a.75.75 0 01.216.664l-.528 3.084 2.769-1.456a.75.75 0 01.698 0l2.77 1.456-.53-3.084a.75.75 0 01.216-.664l2.24-2.183-3.096-.45a.75.75 0 01-.564-.41L8 2.694v.001z"
ICON_FORK = "M5 3.25a.75.75 0 11-1.5 0 .75.75 0 011.5 0zm0 2.122a2.25 2.25 0 10-1.5 0v.878A2.25 2.25 0 005.75 8.5h1.5v2.128a2.251 2.251 0 101.5 0V8.5h1.5a2.25 2.25 0 002.25-2.25v-.878a2.25 2.25 0 10-1.5 0v.878a.75.75 0 01-.75.75h-4.5A.75.75 0 015 6.25v-.878zm3.75 7.378a.75.75 0 11-1.5 0 .75.75 0 011.5 0zm3-8.75a.75.75 0 100-1.5.75.75 0 000 1.5z"

def pin_svg(repo, t):
    import textwrap
    name, lang = esc(repo["name"]), esc(repo.get("language") or "")
    desc = textwrap.wrap(repo.get("description") or "", 52, max_lines=2, placeholder=" …")
    lines = "".join(f'<text class="d" x="25" y="{61 + i * 18}">{esc(l)}</text>' for i, l in enumerate(desc))
    def icon(x, path):
        return f'<svg x="{x}" y="89" width="16" height="16" viewBox="0 0 16 16"><path fill="{t["icon"]}" d="{path}"/></svg>'
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="400" height="120" viewBox="0 0 400 120" role="img" aria-labelledby="t">
<title id="t">{name}: {esc(repo.get("description") or "")}</title>
<style>.h{{font:600 18px 'Segoe UI',Ubuntu,Sans-Serif;fill:{t["title"]}}}.d{{font:400 13px 'Segoe UI',Ubuntu,Sans-Serif;fill:{t["text"]}}}</style>
<rect x="0.5" y="0.5" width="399" height="119" rx="4.5" fill="{t["bg"]}" stroke="{t["border"]}"/>
<svg x="25" y="19" width="16" height="16" viewBox="0 0 16 16"><path fill="{t["icon"]}" d="{ICON_REPO}"/></svg>
<text class="h" x="50" y="33">{name}</text>
{lines}
<circle cx="31" cy="97" r="6" fill="{LANG_COLORS.get(repo.get("language"), "#8b949e")}"/>
<text class="d" x="43" y="102">{lang}</text>
{icon(150, ICON_STAR)}<text class="d" x="172" y="102">{repo.get("stargazers_count", 0)}</text>
{icon(215, ICON_FORK)}<text class="d" x="237" y="102">{repo.get("forks_count", 0)}</text>
</svg>
'''

def write_pins(user="Franklyn-R-Silva"):
    import urllib.request, json
    tok = os.environ.get("GITHUB_TOKEN")
    h = {"User-Agent": "profile-card", "Accept": "application/vnd.github+json"}
    if tok:
        h["Authorization"] = "Bearer " + tok
    os.makedirs(PIN_DIR, exist_ok=True)
    for name in PINS:
        try:
            with urllib.request.urlopen(urllib.request.Request(f"https://api.github.com/repos/{user}/{name}", headers=h), timeout=30) as r:
                repo = json.load(r)
        except Exception as e:
            print(f"pin {name} skipped, kept the old card: {e!r}", file=sys.stderr)
            continue
        for theme, t in PIN_THEMES.items():
            with open(os.path.join(PIN_DIR, f"{name}-{theme}.svg"), "w", encoding="utf-8") as f:
                f.write(pin_svg(repo, t))
        print(f"wrote pins/{name}-{{dark,light}}.svg")

def main():
    ascii_lines = gen_ascii()
    for theme in ("dark", "light"):
        svg = build_svg(theme, ascii_lines)
        with open(os.path.join(OUT_DIR, f"{theme}.svg"), "w", encoding="utf-8") as f:
            f.write(svg)
        print(f"wrote {theme}.svg  (ascii rows={len(ascii_lines)})")
    write_pins()

if __name__ == "__main__":
    main()
