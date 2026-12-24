"""Generate the profile streak card from GitHub's contribution calendar."""
import argparse
import datetime as dt
import json
import os
from pathlib import Path
import urllib.error
import urllib.request
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    createdAt
    contributionsCollection(from: $from, to: $to) {
      contributionCalendar { weeks { contributionDays { date contributionCount } } }
    }
  }
}
"""


def fetch_year(login, token, start, end):
    payload = json.dumps({
        "query": QUERY,
        "variables": {"login": login, "from": start, "to": end},
    }).encode()
    request = urllib.request.Request(
        "https://api.github.com/graphql", data=payload,
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json",
                 "User-Agent": "profile-streak-generator"},
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            result = json.load(response)
    except (urllib.error.URLError, ValueError) as exc:
        raise RuntimeError("GitHub contribution request failed") from exc
    if result.get("errors") or not (result.get("data") or {}).get("user"):
        raise RuntimeError("GitHub returned an error or no matching user")
    return result["data"]["user"]


def contributions(login, token, today):
    # GitHub limits each contribution collection to at most one year.
    end = today.isoformat() + "T23:59:59Z"
    start = f"{today.year}-01-01T00:00:00Z"
    user = fetch_year(login, token, start, end)
    first_year = dt.datetime.fromisoformat(user["createdAt"].replace("Z", "+00:00")).year
    days = {}
    for year in range(today.year, first_year - 1, -1):
        if year != today.year:
            user = fetch_year(login, token, f"{year}-01-01T00:00:00Z",
                              f"{year}-12-31T23:59:59Z")
        weeks = user["contributionsCollection"]["contributionCalendar"]["weeks"]
        for week in weeks:
            for entry in week["contributionDays"]:
                day = dt.date.fromisoformat(entry["date"])
                if day.year == year and day <= today:
                    days[day] = entry["contributionCount"]
    return days


def calculate(days, today):
    active = sorted(day for day, count in days.items() if count > 0 and day <= today)
    best_start = best_end = None
    best = run = 0
    run_start = previous = None
    for day in active:
        if previous is None or day != previous + dt.timedelta(days=1):
            run_start, run = day, 0
        run += 1
        if run > best:
            best, best_start, best_end = run, run_start, day
        previous = day
    active_set = set(active)
    end = today if today in active_set else today - dt.timedelta(days=1)
    start = end
    current = 0
    while start in active_set:
        current += 1
        start -= dt.timedelta(days=1)
    current_start = start + dt.timedelta(days=1) if current else None
    return sum(count for day, count in days.items() if day <= today), (current, current_start, end if current else None), (best, best_start, best_end), (active[0] if active else None)


def date_label(day, year=False):
    return f"{day.strftime('%b')} {day.day}" + (f", {day.year}" if year else "")


def range_label(start, end):
    if not start or not end:
        return "No streak"
    return f"{date_label(start, start.year != end.year)} - {date_label(end, start.year != end.year)}"


def render(login, days, today):
    total, current, longest, first = calculate(days, today)
    values = {
        "username": escape(login, {"'": "&apos;", '"': "&quot;"}),
        "total": total, "since": "Since " + date_label(first, True) if first else "No contributions",
        "current": current[0], "current_range": range_label(*current[1:]),
        "longest": longest[0], "longest_range": range_label(*longest[1:]),
    }
    return (ROOT / "scripts/streak.svg.template").read_text().format(**values)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--user", default="v-aryank")
    parser.add_argument("--output", type=Path, default=ROOT / "profile/streak.svg")
    args = parser.parse_args()
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        parser.error("GITHUB_TOKEN is required")
    today = dt.datetime.now(dt.timezone.utc).date()
    days = contributions(args.user, token, today)
    svg = render(args.user, days, today)
    # Only replace the card after all requests and rendering succeed.
    args.output.write_text(svg, encoding="utf-8")


if __name__ == "__main__":
    main()
