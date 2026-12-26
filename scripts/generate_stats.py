#!/usr/bin/env python3
"""Draw the three profile stat cards (stats, top languages, streak) as SVG.

Self-hosted replacement for the third-party card services: it reads the GitHub
GraphQL API and writes assets/stats.svg, assets/langs.svg and assets/streak.svg.
Standard library only. Needs GITHUB_TOKEN and the user name (argument or
GITHUB_REPOSITORY_OWNER). Public data only: private repositories are not read.
"""
import datetime as dt
import json
import os
import sys
import urllib.request
from html import escape

USER = sys.argv[1] if len(sys.argv) > 1 else os.environ["GITHUB_REPOSITORY_OWNER"]
TOKEN = os.environ["GITHUB_TOKEN"]
# With a personal token that can read private repos (INCLUDE_PRIVATE=true), the
# language, repository and star numbers include them. Only totals are drawn,
# never repository names.
PRIVATE = os.environ.get("INCLUDE_PRIVATE", "").lower() == "true"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets")
TITLE, TEXT, MUTED = "#d97706", "#3b82f6", "#64748b"
FONT = "'Segoe UI',Ubuntu,'Helvetica Neue',Arial,sans-serif"


def gql(query, **variables):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={"Authorization": f"Bearer {TOKEN}", "User-Agent": "profile-stats"},
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        data = json.load(r)
    if "errors" in data:
        sys.exit(f"GraphQL error: {data['errors']}")
    return data["data"]


PROFILE = """query($u:String!){ user(login:$u){ name createdAt
  followers{totalCount} pullRequests{totalCount} issues{totalCount}
  repositories(ownerAffiliations:OWNER,isFork:false,%s first:100){
    totalCount nodes{ stargazerCount
      languages(first:8,orderBy:{field:SIZE,direction:DESC}){edges{size node{name color}}} } } } }"""
YEAR = """query($u:String!,$from:DateTime!,$to:DateTime!){ user(login:$u){
  contributionsCollection(from:$from,to:$to){ totalCommitContributions restrictedContributionsCount
    contributionCalendar{ totalContributions weeks{contributionDays{date contributionCount}} } } } }"""

user = gql(PROFILE % ("" if PRIVATE else "privacy:PUBLIC,"), u=USER)["user"]
created = dt.datetime.fromisoformat(user["createdAt"].replace("Z", "+00:00"))
now = dt.datetime.now(dt.timezone.utc)
repos = user["repositories"]["nodes"]
stars = sum(r["stargazerCount"] for r in repos)

commits, days = 0, {}
year = created.year
while year <= now.year:
    a = max(created, dt.datetime(year, 1, 1, tzinfo=dt.timezone.utc))
    b = min(now, dt.datetime(year, 12, 31, 23, 59, 59, tzinfo=dt.timezone.utc))
    c = gql(YEAR, u=USER, **{"from": a.isoformat(), "to": b.isoformat()})["user"]["contributionsCollection"]
    commits += c["totalCommitContributions"] + c["restrictedContributionsCount"]
    for w in c["contributionCalendar"]["weeks"]:
        for d in w["contributionDays"]:
            days[d["date"]] = d["contributionCount"]
    year += 1

dates = sorted(days)
total = sum(days.values())
longest = run = 0
for d in dates:
    run = run + 1 if days[d] > 0 else 0
    longest = max(longest, run)
today = now.date()
cur, cursor = 0, today
if days.get(cursor.isoformat(), 0) == 0:  # today may still be empty
    cursor -= dt.timedelta(days=1)
while days.get(cursor.isoformat(), 0) > 0:
    cur += 1
    cursor -= dt.timedelta(days=1)

langs = {}
for r in repos:
    for e in r["languages"]["edges"]:
        n = e["node"]
        entry = langs.setdefault(n["name"], [0, n["color"] or "#8b949e"])
        entry[0] += e["size"]
top = sorted(langs.items(), key=lambda kv: -kv[1][0])[:6]
lang_total = sum(v[0] for _, v in top) or 1


def svg(width, height, body, title):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
        f'font-family="{FONT}" role="img" aria-label="{escape(title)}"><title>{escape(title)}</title>{body}</svg>\n'
    )


def write(name, content):
    with open(os.path.join(OUT, name), "w", encoding="utf-8") as f:
        f.write(content)


# --- stats card
rows = [
    ("Total Stars", stars),
    (("Commits (incl. private)" if PRIVATE else "Commits (all time)"), commits),
    ("Pull Requests", user["pullRequests"]["totalCount"]),
    ("Issues", user["issues"]["totalCount"]),
    (("Repositories (incl. private)" if PRIVATE else "Public Repositories"), user["repositories"]["totalCount"]),
    ("Followers", user["followers"]["totalCount"]),
]
body = f'<text x="24" y="38" font-size="18" font-weight="600" fill="{TITLE}">GitHub Stats</text>'
for i, (label, value) in enumerate(rows):
    y = 72 + i * 24
    body += (
        f'<text x="24" y="{y}" font-size="14" fill="{TEXT}">{escape(label)}</text>'
        f'<text x="300" y="{y}" font-size="14" font-weight="600" text-anchor="end" fill="{TEXT}">{value:,}</text>'
    )
write("stats.svg", svg(324, 220, body, "GitHub stats"))

# --- top languages card
body = f'<text x="24" y="38" font-size="18" font-weight="600" fill="{TITLE}">Top Languages</text>'
x = 24.0
for name, (size, color) in top:
    w = 292 * size / lang_total
    body += f'<rect x="{x:.1f}" y="54" width="{w:.1f}" height="9" fill="{escape(color)}"/>'
    x += w
body = body.replace('<rect ', '<rect rx="1" ', 1)
for i, (name, (size, color)) in enumerate(top):
    col, row = divmod(i, 3)
    cx, cy = 24 + col * 150, 92 + row * 26
    pct = 100 * size / lang_total
    body += (
        f'<circle cx="{cx + 5}" cy="{cy - 4}" r="5" fill="{escape(color)}"/>'
        f'<text x="{cx + 16}" y="{cy}" font-size="13" fill="{TEXT}">{escape(name)} <tspan fill="{MUTED}">{pct:.1f}%</tspan></text>'
    )
write("langs.svg", svg(340, 180, body, "Top languages"))

# --- streak card
first = dates[0] if dates else today.isoformat()


def col(cx, big, label, sub, ring=False):
    out = ""
    if ring:
        out += (
            f'<circle cx="{cx}" cy="84" r="34" fill="none" stroke="{MUTED}" stroke-opacity=".25" stroke-width="5"/>'
            f'<circle cx="{cx}" cy="84" r="34" fill="none" stroke="{TITLE}" stroke-width="5" '
            f'stroke-dasharray="{min(cur / 30, 1) * 213.63:.1f} 213.63" stroke-linecap="round" transform="rotate(-90 {cx} 84)"/>'
        )
    out += f'<text x="{cx}" y="{92 if ring else 94}" font-size="{26 if ring else 28}" font-weight="700" text-anchor="middle" fill="{TEXT}">{big}</text>'
    out += f'<text x="{cx}" y="140" font-size="13" font-weight="600" text-anchor="middle" fill="{TITLE}">{escape(label)}</text>'
    out += f'<text x="{cx}" y="157" font-size="11" text-anchor="middle" fill="{MUTED}">{escape(sub)}</text>'
    return out


body = f'<text x="24" y="34" font-size="18" font-weight="600" fill="{TITLE}">Contribution Streak</text>'
body += col(90, f"{total:,}", "Total Contributions", f"since {first[:4]}")
body += col(270, str(cur), "Current Streak", "days", ring=True)
body += col(450, str(longest), "Longest Streak", "days")
write("streak.svg", svg(540, 172, body, "Contribution streak"))
print(f"stats={stars} stars, {commits} commits, streak {cur}/{longest}, {total} contributions, langs {[n for n,_ in top]}")
