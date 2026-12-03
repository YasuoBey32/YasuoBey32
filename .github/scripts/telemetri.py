#!/usr/bin/env python3
"""ALPER profil telemetrisi: GitHub GraphQL verisinden kendi SVG kartlarını üretir.
Harici servise bağımlı değildir (vercel kapanınca kırılan kartların yerine).
Kullanım: GITHUB_TOKEN=... python telemetri.py <kullanıcı> <çıktı_klasörü>
Test: python telemetri.py --mock <çıktı_klasörü>
"""
import datetime as dt
import json
import os
import sys
import urllib.request
from xml.sax.saxutils import escape

BG = "#0d1117"
PANEL = "#010409"
BORDER = "#1f2a24"
GREEN = "#00FF9C"
RED = "#FF1744"
DIM = "#5c6b63"
TEXT = "#c9d1d9"
FONT = "'JetBrains Mono','Fira Code',Consolas,'DejaVu Sans Mono',monospace"

QUERY = """
query($login:String!){
  user(login:$login){
    login name createdAt
    followers{totalCount}
    pullRequests{totalCount}
    issues{totalCount}
    repositories(ownerAffiliations:OWNER,isFork:false,first:100){
      totalCount
      nodes{ name stargazerCount forkCount
        languages(first:10,orderBy:{field:SIZE,direction:DESC}){edges{size node{name color}}}
      }
    }
    contributionsCollection{
      totalCommitContributions totalPullRequestContributions
      totalIssueContributions restrictedContributionsCount
      contributionCalendar{ totalContributions
        weeks{ contributionDays{ date contributionCount } } }
    }
  }
}"""


def fetch(login):
    token = os.environ["GITHUB_TOKEN"]
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json",
                 "User-Agent": "alper-telemetri"},
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        data = json.load(r)
    if "errors" in data:
        raise SystemExit(json.dumps(data["errors"]))
    return data["data"]["user"]


def mock():
    import random
    random.seed(32)
    today = dt.date.today()
    days = []
    for i in range(370, -1, -1):
        d = today - dt.timedelta(days=i)
        c = random.choice([0, 0, 0, 1, 2, 4, 7, 12]) if i < 60 else random.choice([0, 0, 0, 0, 1])
        days.append({"date": d.isoformat(), "contributionCount": c})
    weeks = [{"contributionDays": days[i:i + 7]} for i in range(0, len(days), 7)]
    langs = [("TypeScript", "#3178c6", 900000), ("Shell", "#89e051", 570000),
             ("HTML", "#e34c26", 124000), ("C", "#555555", 90000),
             ("Python", "#3572A5", 60000), ("JavaScript", "#f1e05a", 49000), ("CSS", "#663399", 34000)]
    return {
        "login": "YasuoBey32", "name": "Yusuf Alper", "createdAt": "2017-05-01T00:00:00Z",
        "followers": {"totalCount": 12}, "pullRequests": {"totalCount": 3}, "issues": {"totalCount": 4},
        "repositories": {"totalCount": 9, "nodes": [{"name": "x", "stargazerCount": 5, "forkCount": 1,
            "languages": {"edges": [{"size": s, "node": {"name": n, "color": c}} for n, c, s in langs]}}]},
        "contributionsCollection": {"totalCommitContributions": 412, "totalPullRequestContributions": 3,
            "totalIssueContributions": 4, "restrictedContributionsCount": 0,
            "contributionCalendar": {"totalContributions": 431, "weeks": weeks}},
    }


def all_days(u):
    weeks = u["contributionsCollection"]["contributionCalendar"]["weeks"]
    return [d for w in weeks for d in w["contributionDays"]]


def streaks(days):
    today = dt.date.today().isoformat()
    days = [d for d in days if d["date"] <= today]
    longest = run = 0
    for d in days:
        run = run + 1 if d["contributionCount"] > 0 else 0
        longest = max(longest, run)
    cur = 0
    seq = list(reversed(days))
    if seq and seq[0]["contributionCount"] == 0:  # bugün henüz katkı yoksa seri bozulmaz
        seq = seq[1:]
    for d in seq:
        if d["contributionCount"] > 0:
            cur += 1
        else:
            break
    return cur, longest


def frame(w, h, title, body):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img">
<title>{escape(title)}</title>
<style>
 text{{font-family:{FONT};}}
 .t{{fill:{TEXT};font-size:13px}} .g{{fill:{GREEN};font-size:13px}} .d{{fill:{DIM};font-size:12px}}
 .r{{fill:{RED};font-size:13px}} .h{{fill:{GREEN};font-size:14px;font-weight:700}}
 .cur{{animation:b 1s steps(1) infinite}} @keyframes b{{50%{{opacity:0}}}}
 .fade{{animation:f .5s ease backwards}} @keyframes f{{from{{opacity:0}}to{{opacity:1}}}}
</style>
<rect x="0.5" y="0.5" width="{w-1}" height="{h-1}" rx="8" fill="{BG}" stroke="{BORDER}"/>
<rect x="0.5" y="0.5" width="{w-1}" height="26" rx="8" fill="{PANEL}"/>
<rect x="0.5" y="18" width="{w-1}" height="9" fill="{PANEL}"/>
<circle cx="16" cy="14" r="5" fill="{RED}"/><circle cx="32" cy="14" r="5" fill="#FFB300"/><circle cx="48" cy="14" r="5" fill="{GREEN}"/>
<text x="{w/2}" y="18" text-anchor="middle" class="d">{escape(title)}</text>
{body}
</svg>"""


def stats_svg(u):
    cc = u["contributionsCollection"]
    repos = u["repositories"]
    stars = sum(n["stargazerCount"] for n in repos["nodes"])
    forks = sum(n["forkCount"] for n in repos["nodes"])
    cur, longest = streaks(all_days(u))
    rows = [
        ("repos", f"{repos['totalCount']}", "operasyon"),
        ("stars", f"{stars}", f"fork {forks}"),
        ("commits", f"{cc['totalCommitContributions'] + cc['restrictedContributionsCount']}", "son 12 ay"),
        ("katkı", f"{cc['contributionCalendar']['totalContributions']}", "son 12 ay"),
        ("seri", f"{cur} gün", f"en uzun {longest} gün"),
        ("pr/issue", f"{u['pullRequests']['totalCount']}/{u['issues']['totalCount']}", "toplam"),
        ("followers", f"{u['followers']['totalCount']}", "takipçi"),
    ]
    w, y0, lh = 440, 58, 21
    h = y0 + lh * len(rows) + 44
    body = [f'<text x="18" y="48" class="g">root@alper:~# <tspan class="t">./telemetri --hedef {escape(u["login"])}</tspan></text>']
    for i, (k, v, note) in enumerate(rows):
        y = y0 + 12 + i * lh
        delay = 0.15 * i
        body.append(
            f'<g class="fade" style="animation-delay:{delay:.2f}s">'
            f'<text x="18" y="{y}" class="g">[+]</text>'
            f'<text x="50" y="{y}" class="t">{escape(k)}</text>'
            f'<text x="150" y="{y}" class="h">{escape(v)}</text>'
            f'<text x="{w-18}" y="{y}" text-anchor="end" class="d">// {escape(note)}</text></g>')
    y = y0 + 12 + len(rows) * lh + 8
    body.append(f'<text x="18" y="{y}" class="g">root@alper:~# <tspan class="g cur">█</tspan></text>')
    return frame(w, h, "telemetri.sh", "\n".join(body))


def langs_svg(u, top=7):
    agg = {}
    for n in u["repositories"]["nodes"]:
        for e in n["languages"]["edges"]:
            name, color = e["node"]["name"], e["node"]["color"] or GREEN
            s, _ = agg.get(name, (0, color))
            agg[name] = (s + e["size"], color)
    items = sorted(agg.items(), key=lambda kv: -kv[1][0])
    total = sum(v[0] for _, v in items) or 1
    shown = items[:top]
    w, y0, lh = 440, 58, 24
    h = y0 + lh * len(shown) + 26
    body = [f'<text x="18" y="48" class="g">root@alper:~# <tspan class="t">cat /proc/diller</tspan></text>']
    barx, barw = 150, 190
    for i, (name, (size, color)) in enumerate(shown):
        pct = size * 100 / total
        y = y0 + 14 + i * lh
        fill = max(2, barw * pct / 100)
        body.append(
            f'<g class="fade" style="animation-delay:{0.15*i:.2f}s">'
            f'<text x="18" y="{y}" class="t">{escape(name)}</text>'
            f'<rect x="{barx}" y="{y-10}" width="{barw}" height="10" rx="2" fill="{PANEL}" stroke="{BORDER}"/>'
            f'<rect x="{barx}" y="{y-10}" width="{fill:.1f}" height="10" rx="2" fill="{color}"/>'
            f'<text x="{w-18}" y="{y}" text-anchor="end" class="g">{pct:.1f}%</text></g>')
    return frame(w, h, "diller.sh", "\n".join(body))


def activity_svg(u, n=31):
    today = dt.date.today().isoformat()
    days = [d for d in all_days(u) if d["date"] <= today][-n:]
    w, h = 900, 260
    l, r, t, b = 50, 20, 56, 40
    pw, ph = w - l - r, h - t - b
    mx = max([d["contributionCount"] for d in days] + [1])
    step = pw / max(1, len(days) - 1)
    pts = [(l + i * step, t + ph - ph * d["contributionCount"] / mx) for i, d in enumerate(days)]
    grid = []
    for k in range(5):
        y = t + ph * k / 4
        val = round(mx * (4 - k) / 4)
        grid.append(f'<line x1="{l}" y1="{y:.1f}" x2="{w-r}" y2="{y:.1f}" stroke="{BORDER}" stroke-dasharray="3 4"/>'
                    f'<text x="{l-8}" y="{y+4:.1f}" text-anchor="end" class="d">{val}</text>')
    for i, d in enumerate(days):
        if i % 5 == 0 or i == len(days) - 1:
            x = l + i * step
            grid.append(f'<text x="{x:.1f}" y="{h-16}" text-anchor="middle" class="d">{d["date"][8:10]}.{d["date"][5:7]}</text>')
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    area = f"{l},{t+ph} " + line + f" {pts[-1][0]:.1f},{t+ph}"
    dots = "".join(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3" fill="{RED}"/>' for x, y in pts)
    total = sum(d["contributionCount"] for d in days)
    body = f"""<defs><linearGradient id="a" x1="0" y1="0" x2="0" y2="1">
<stop offset="0" stop-color="{GREEN}" stop-opacity=".35"/><stop offset="1" stop-color="{GREEN}" stop-opacity="0"/></linearGradient></defs>
<text x="18" y="46" class="g">root@alper:~# <tspan class="t">tail -f /var/log/aktivite  </tspan><tspan class="d">// son {len(days)} gün · {total} katkı</tspan></text>
{''.join(grid)}
<polygon points="{area}" fill="url(#a)"/>
<polyline points="{line}" fill="none" stroke="{GREEN}" stroke-width="2.2" stroke-linejoin="round"/>
{dots}"""
    return frame(w, h, "aktivite.log", body)


def main():
    args = sys.argv[1:]
    if args and args[0] == "--mock":
        u, out = mock(), args[1]
    else:
        u, out = fetch(args[0]), args[1]
    os.makedirs(out, exist_ok=True)
    for name, svg in (("telemetri.svg", stats_svg(u)), ("diller.svg", langs_svg(u)),
                      ("aktivite.svg", activity_svg(u))):
        with open(os.path.join(out, name), "w", encoding="utf-8") as f:
            f.write(svg)
        print("yazıldı:", name)


if __name__ == "__main__":
    main()
