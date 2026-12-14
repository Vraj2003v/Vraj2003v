#!/usr/bin/env python3
"""Animate a snake eating a year of GitHub contributions.

Writes assets/snake-eats.svg. With GH_TOKEN set it fetches fresh data.
"""
import datetime as dt, json, os, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
USER = os.environ.get("GITHUB_REPOSITORY_OWNER", "Vraj2003v")
COLS, ROWS = 53, 7

def fetch():
    q = """query($l:String!){user(login:$l){contributionsCollection{contributionCalendar{
           weeks{contributionDays{date contributionCount}}}}}}"""
    req = urllib.request.Request("https://api.github.com/graphql",
        data=json.dumps({"query": q, "variables": {"l": USER}}).encode(),
        headers={"Authorization": "bearer " + os.environ["GH_TOKEN"], "User-Agent": "commit-muncher"})
    out = json.load(urllib.request.urlopen(req, timeout=60))
    if out.get("errors"):
        raise SystemExit(out["errors"])
    weeks = out["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    days = [[d["date"], d["contributionCount"]] for w in weeks for d in w["contributionDays"]]
    (ROOT / "data/contributions.json").write_text(json.dumps(days))
    return days

def eat_svg(days, total):
    """Classic snake: hunts every contribution square, grows, then the loop restarts."""
    first = dt.date.fromisoformat(days[0][0])
    sunday = first - dt.timedelta((first.weekday() + 1) % 7)
    cells = {}
    for date, v in days:
        o = (dt.date.fromisoformat(date) - sunday).days
        if 0 <= o // 7 < COLS:
            cells[(o // 7, o % 7)] = v
    food = {c for c, v in cells.items() if v}
    path, eats, length = [(-1, 0)], [], 5

    def bfs(start, goals, blocked):
        prev, queue = {start: None}, [start]
        for cur in queue:
            if cur in goals:
                way = []
                while cur != start:
                    way.append(cur); cur = prev[cur]
                return way[::-1]
            for dx, dy in ((1, 0), (0, 1), (0, -1), (-1, 0)):
                n = (cur[0] + dx, cur[1] + dy)
                if -1 <= n[0] <= COLS and -1 <= n[1] <= ROWS and n not in prev and n not in blocked:
                    prev[n] = cur; queue.append(n)

    left = set(food)
    while left:
        way = bfs(path[-1], left, set(path[-length:])) or bfs(path[-1], left, set())
        for c in way:
            path.append(c)
            if c in left:
                left.remove(c); eats.append((len(path) - 1, c))
                length = min(24, 5 + len(eats) // 4)

    step, last = 0.085, len(path) - 1
    move, dur = last * step, last * step + 4
    width, height, x0, y0, pitch = 896, 214, 24, 70, 16
    greens = ["#161b22", "#0e4429", "#006d32", "#26a641", "#39d353"]
    level = lambda v: 0 if not v else 1 if v <= 2 else 2 if v <= 5 else 3 if v <= 12 else 4
    pos = lambda c: (x0 + c[0] * pitch + 7, y0 + c[1] * pitch + 7)
    at = lambda i: f"{i * step / dur:.5f}"
    loop = f'dur="{dur:.2f}s" repeatCount="indefinite"'

    def switch(a, z, inner):
        """Show `inner` between path steps a and z (z=None: until the loop restarts)."""
        keys, vals = ([0], [1]) if a == 0 else ([0, at(a)], [0, 1])
        if z is not None:
            keys.append(at(z)); vals.append(0)
        return (f'<g opacity="{vals[0]}">{inner}<animate attributeName="opacity" calcMode="discrete" {loop} '
                f'keyTimes="{";".join(map(str, keys))}" values="{";".join(map(str, vals))}"/></g>')

    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" font-family="ui-monospace,Menlo,Consolas,monospace">',
           f'<rect width="{width}" height="{height}" rx="14" fill="#0d1117" stroke="#30363d"/>',
           '<text x="24" y="34" fill="#f0f6fc" font-size="18" font-weight="700">🐍 Commit Muncher</text>']
    eaten_at = {c: i for i, c in eats}
    for c, v in cells.items():
        x, y = pos(c)
        anim = ""
        if v:
            anim = (f'<animate attributeName="fill" calcMode="discrete" {loop} keyTimes="0;{at(eaten_at[c])}" '
                    f'values="{greens[level(v)]};{greens[0]}"/>')
        out.append(f'<rect x="{x-7}" y="{y-7}" width="14" height="14" rx="3.5" fill="{greens[level(v)]}">{anim}</rect>')
    for i, c in eats:
        x, y = pos(c)
        out.append(f'<circle cx="{x}" cy="{y}" r="3" fill="none" stroke="#fde047" stroke-width="2" opacity="0">'
                   f'<animate attributeName="r" {loop} keyTimes="0;{at(i)};{at(i + 5)};1" values="3;3;15;15"/>'
                   f'<animate attributeName="opacity" {loop} keyTimes="0;{at(i)};{at(i)};{at(i + 5)};1" values="0;0;1;0;0"/></circle>')

    for k in range(23, -1, -1):  # tail first, head drawn on top
        born = 0 if k < 5 else (k - 4) * 4
        if born > len(eats):
            continue
        points = [pos(path[max(0, i - k)]) for i in range(last + 1)]
        values = ";".join(f"{x},{y}" for x, y in points + [points[-1]])
        times = ";".join([at(i) for i in range(last + 1)] + ["1"])
        size = 16 if k == 0 else max(8, 14 - k * 0.3)
        hue = 190 + k * 5
        body = f'<rect x="{-size/2:.1f}" y="{-size/2:.1f}" width="{size:.1f}" height="{size:.1f}" rx="{size/2.6:.1f}" fill="hsl({hue},85%,60%)"/>'
        if k == 0:
            body += '<circle cx="-3" cy="-2" r="2.4" fill="#fff"/><circle cx="3" cy="-2" r="2.4" fill="#fff"/><circle cx="-3" cy="-2" r="1.1" fill="#000"/><circle cx="3" cy="-2" r="1.1" fill="#000"/>'
        body += f'<animateTransform attributeName="transform" type="translate" calcMode="linear" {loop} keyTimes="{times}" values="{values}"/>'
        piece = f"<g>{body}</g>"
        out.append(piece if born == 0 else switch(eats[born - 1][0], None, piece))

    score, marks = 0, [(0, 0, 0)]
    for n, (i, c) in enumerate(eats, 1):
        score += cells[c]; marks.append((i, score, n))
    for j, (i, sc, n) in enumerate(marks):
        nxt = marks[j + 1][0] if j + 1 < len(marks) else None
        bar = 848 * n / max(1, len(eats))
        out.append(switch(i, nxt, f'<text x="{width-24}" y="34" text-anchor="end" fill="#39d353" font-size="15" font-weight="700">'
            f'SCORE {sc}/{sum(cells.values())}  ·  LEVEL {1 + n * 9 // max(1, len(eats))}</text>'
            f'<rect x="24" y="196" width="{bar:.1f}" height="5" rx="2.5" fill="#39d353"/>'))
    out.append(switch(last, None, f'<rect x="278" y="96" width="340" height="56" rx="12" fill="#0d1117" stroke="#39d353" stroke-width="3"/>'
        '<text x="448" y="131" text-anchor="middle" fill="#f0f6fc" font-size="19" font-weight="700">🏆 BOARD CLEARED!</text>'))
    out.append("</svg>")
    print(f"muncher: {len(eats)}/{len(food)} squares, {dur:.0f}s loop")
    return "".join(out)

def main():
    days = fetch() if os.environ.get("GH_TOKEN") else json.loads((ROOT / "data/contributions.json").read_text())
    total = sum(v for _, v in days)
    (ROOT / "assets/snake-eats.svg").write_text(eat_svg(days, total), encoding="utf-8")

if __name__ == "__main__":
    main()
