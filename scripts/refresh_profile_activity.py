"""Generate a self-hosted SVG from public GitHub API data."""
import datetime as dt
import json
import os
import urllib.request
from html import escape
from pathlib import Path

USER = "sujith12145"
TOKEN = os.environ["GH_TOKEN"]
ROOT = Path(__file__).resolve().parents[1]
HEADERS = {"Authorization": f"Bearer {TOKEN}", "Accept": "application/vnd.github+json", "User-Agent": "profile-activity-refresh"}

def request(url, body=None):
    req = urllib.request.Request(url, data=json.dumps(body).encode() if body else None,
                                 headers={**HEADERS, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as res:
        return json.load(res)

today = dt.datetime.now(dt.timezone.utc).date()
start = today - dt.timedelta(days=364)
query = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date weekday contributionCount } }
      }
    }
    repositories(privacy: PUBLIC, ownerAffiliations: OWNER, first: 1) { totalCount }
  }
}
"""
result = request("https://api.github.com/graphql", {"query": query, "variables": {
    "login": USER, "from": f"{start}T00:00:00Z", "to": f"{today}T23:59:59Z"}})
if result.get("errors") or not (user := result.get("data", {}).get("user")):
    raise RuntimeError(f"GitHub API did not return activity: {result.get('errors', 'user missing')}")
calendar = user["contributionsCollection"]["contributionCalendar"]
weeks = calendar["weeks"]
days = sorted((day for week in weeks for day in week["contributionDays"]), key=lambda day: day["date"])
active_days = sum(day["contributionCount"] > 0 for day in days)
best = streak = 0
previous = None
for day in days:
    date = dt.date.fromisoformat(day["date"])
    streak = streak + 1 if day["contributionCount"] and previous == date - dt.timedelta(days=1) else int(day["contributionCount"] > 0)
    best = max(best, streak)
    previous = date
counts = [user["repositories"]["totalCount"], calendar["totalContributions"], active_days, best]
labels = ["Public repositories", "Contributions / year", "Active days / year", "Longest streak / year"]
colors = ["#79E4D6", "#A5B4FC", "#C084FC", "#60A5FA"]
parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1120 336" width="1120" height="336" role="img" aria-label="GitHub contribution activity, public repository count, and one-year heatmap">', 
         '<title>GitHub contribution activity</title>',
         '<rect x="1" y="1" width="1118" height="334" rx="19" fill="#0B1323" stroke="#33445E" stroke-width="2"/>',
         '<text x="27" y="38" fill="#79E4D6" font-family="Consolas,monospace" font-size="18" letter-spacing="1.5">GITHUB ACTIVITY / LAST 365 DAYS</text>',
         '<path d="M27 54H1093" stroke="#34435B"/>']
for i, (count, label, color) in enumerate(zip(counts, labels, colors)):
    x = 27 + i * 274
    parts += [f'<text x="{x}" y="102" font-family="Arial,Helvetica,sans-serif" font-size="42" font-weight="700" fill="{color}">{count:,}</text>',
              f'<text x="{x}" y="126" font-family="Arial,Helvetica,sans-serif" font-size="17" fill="#C2D2E6">{escape(label)}</text>']
    if i < 3:
        parts.append(f'<path d="M{x+250} 69V137" stroke="#34435B"/>')
parts.append('<path d="M27 148H1093" stroke="#34435B"/>')
left, top, step, side = 35, 183, 19, 15
palette = ["#203046", "#164C64", "#167D90", "#2ABFC4", "#79E4D6"]
levels = sorted(d["contributionCount"] for d in days if d["contributionCount"])
def intensity(count):
    if not count:
        return 0
    if not levels:
        return 0
    return 1 + sum(count > levels[min(len(levels)-1, int(len(levels)*q))] for q in (.25, .50, .75))
last_month = None
month_x = -100
for i, week in enumerate(weeks):
    for day in week["contributionDays"]:
        date = dt.date.fromisoformat(day["date"])
        x, y = left + i * step, top + day["weekday"] * step
        if date.day <= 7 and date.month != last_month and x - month_x >= 42:
            parts.append(f'<text x="{x}" y="169" font-family="Arial,Helvetica,sans-serif" font-size="13" fill="#91A5C3">{date.strftime("%b")}</text>')
            last_month, month_x = date.month, x
        count = day["contributionCount"]
        parts.append(f'<rect x="{x}" y="{y}" width="{side}" height="{side}" rx="3" fill="{palette[intensity(count)]}"><title>{date.isoformat()}: {count} contributions</title></rect>')
# A small animated light traces the real contribution heatmap, without changing its data.
if weeks:
    coords = [(left + i*step + side/2, top + row*step + side/2)
              for i in range(len(weeks)) for row in (range(7) if i % 2 == 0 else reversed(range(7)))]
    path = "M" + " L".join(f"{x},{y}" for x,y in coords)
    parts.append('<g opacity=".94">')
    for idx in range(5, -1, -1):
        rad = 3.5 - idx * .32
        fill = "#DDFDF9" if idx == 0 else "#A78BFA"
        parts.append(f'<circle r="{rad:.2f}" fill="{fill}" opacity="{1-idx*.11:.2f}"><animateMotion begin="{-idx*.12}s" dur="40s" repeatCount="indefinite" path="{path}"/></circle>')
    parts.append('</g>')
parts.append(f'<text x="27" y="324" font-family="Consolas,monospace" font-size="13" fill="#93A5C4">Updated {today.isoformat()} · GitHub API · Darker squares = fewer contributions</text>')
parts.append('</svg>')
(ROOT / "assets" / "profile-activity.svg").write_text("".join(parts) + "\n", encoding="utf-8")
