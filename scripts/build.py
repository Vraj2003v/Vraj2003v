#!/usr/bin/env python3
"""Turn a GitHub contribution year into a Snake & Ladder game.

Writes assets/snake-ladder.svg (self-playing, for the README) and docs/index.html (playable).
With GH_TOKEN set it fetches fresh data; without it, it uses data/contributions.json.
"""
import datetime as dt, json, os, random, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
USER = os.environ.get("GITHUB_REPOSITORY_OWNER", "Vraj2003v")
NAME = os.environ.get("PLAYER_NAME", "Vraj")
W, H, X0, Y0, PX, PY, CELL, COLS, ROWS = 896, 392, 24, 92, 16, 34, 14, 53, 7
N = COLS * ROWS
P = ("#22d3ee", "#f472b6")

def fetch():
    q = """query($l:String!){user(login:$l){contributionsCollection{contributionCalendar{
           weeks{contributionDays{date contributionCount}}}}}}"""
    req = urllib.request.Request("https://api.github.com/graphql",
        data=json.dumps({"query": q, "variables": {"l": USER}}).encode(),
        headers={"Authorization": "bearer " + os.environ["GH_TOKEN"], "User-Agent": "snake-ladder"})
    out = json.load(urllib.request.urlopen(req, timeout=60))
    if out.get("errors"):
        raise SystemExit(out["errors"])
    weeks = out["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    days = [[d["date"], d["contributionCount"]] for w in weeks for d in w["contributionDays"]]
    (ROOT / "data/contributions.json").write_text(json.dumps(days))
    return days

def rc(i):
    """Path index -> (column, row). Serpentine that starts bottom-left."""
    up, c = divmod(i, COLS)
    return (c if up % 2 == 0 else COLS - 1 - c), ROWS - 1 - up

def idx(col, row):
    up = ROWS - 1 - row
    return up * COLS + (col if up % 2 == 0 else COLS - 1 - col)

def xy(i):
    c, r = rc(i)
    return X0 + c * PX + CELL / 2, Y0 + r * PY + CELL / 2

def make_board(days, rng):
    first = dt.date.fromisoformat(days[0][0])
    sunday = first - dt.timedelta((first.weekday() + 1) % 7)
    cells = [{"date": None, "count": 0} for _ in range(N)]
    for date, v in days:
        o = (dt.date.fromisoformat(date) - sunday).days
        if 0 <= o // 7 < COLS:
            cells[idx(o // 7, o % 7)] = {"date": date, "count": v}
    used = {0, N - 1}

    def link(a, step, count, spacing, existing):
        col, row = rc(a)
        if a in used or any(abs(col - rc(s)[0]) + 6 * abs(row - rc(s)[1]) < spacing for s, _ in existing):
            return
        for _ in range(12):
            span = 1 if rng.random() < (0.45 if count > 8 else 0.75) else 2
            r2, c2 = row + step * span, col + rng.choice((-1, 1)) * rng.randint(2, 7)
            if 0 <= r2 < ROWS and 0 <= c2 < COLS and idx(c2, r2) not in used:
                existing.append((a, idx(c2, r2)))
                used.update((a, idx(c2, r2)))
                return

    ladders, snakes = [], []
    # ladders grow from the busiest days
    for i in sorted(range(N), key=lambda i: -cells[i]["count"]):
        if len(ladders) < 10 and cells[i]["count"] > 0:
            link(i, -1, cells[i]["count"], 9, ladders)
    # snakes (bugs) nest in days with no commits
    quiet = [i for i in range(N) if cells[i]["count"] == 0]
    rng.shuffle(quiet)
    for i in quiet:
        if len(snakes) < 10:
            link(i, 1, 0, 10, snakes)
    shields = []
    for i in sorted(range(N), key=lambda i: -cells[i]["count"]):
        if len(shields) < 6 and cells[i]["count"] and i not in used and all(abs(i - s) > 30 for s in shields):
            shields.append(i); used.add(i)
    return {"cells": cells, "ladders": dict(ladders), "snakes": dict(snakes), "shields": shields}

def resolve(b, pos, shield, taken, roll):
    """Where a move ends, including shields, snakes and ladders."""
    d = min(pos + roll, N - 1)
    walk, ride, note = list(range(pos + 1, d + 1)), None, ""
    if d in b["shields"] and d not in taken and shield < 2:
        shield += 1; taken = taken | {d}; note = "picked up a shield"
    if d in b["ladders"]:
        ride = ("l", d, b["ladders"][d]); d = b["ladders"][d]; note = "climbed a commit ladder"
    elif d in b["snakes"]:
        if shield:
            shield -= 1; note = "blocked a bug with a shield"
        else:
            ride = ("s", d, b["snakes"][d]); d = b["snakes"][d]; note = "got bitten by a bug"
    return d, shield, taken, walk, ride, note

def simulate(b, rng):
    pos, sh, taken, turns = [0, 0], [0, 0], set(), []
    who = 0
    while max(pos) < N - 1 and len(turns) < 200:
        a, c = rng.randint(1, 6), rng.randint(1, 6)
        def score(r):
            d, s, *_ = resolve(b, pos[who], sh[who], taken, r)
            return d + 9 * s + (14 if d == pos[1 - who] and d else 0) + (999 if d == N - 1 else 0)
        roll = max((a, c, a + c), key=score)
        pos[who], sh[who], taken, walk, ride, note = resolve(b, pos[who], sh[who], taken, roll)
        bumped = None
        if pos[who] == pos[1 - who] and 0 < pos[who] < N - 1:
            bumped = (pos[1 - who], max(0, pos[1 - who] - 12))
            pos[1 - who] = bumped[1]; note = "bumped the rival back 12"
        turns.append(dict(who=who, a=a, b=c, roll=roll, walk=walk, ride=ride, note=note, bumped=bumped, at=pos[who]))
        who = 1 - who
    return turns

def bezier(a, c):
    (x1, y1), (x2, y2) = xy(a), xy(c)
    bend = 26 if (a % 2) else -26
    return (x1, y1), (x1 + bend, y1 + (y2 - y1) * .33), (x2 - bend, y1 + (y2 - y1) * .66), (x2, y2)

def ride_points(kind, a, c):
    if kind == "l":
        (x1, y1), (x2, y2) = xy(a), xy(c)
        return [(x1 + (x2 - x1) * t / 8, y1 + (y2 - y1) * t / 8) for t in range(1, 9)]
    p = bezier(a, c)
    out = []
    for k in range(1, 13):
        t = k / 12; u = 1 - t
        w = (u**3, 3 * u * u * t, 3 * u * t * t, t**3)
        out.append(tuple(sum(w[j] * p[j][n] for j in range(4)) for n in (0, 1)))
    return out

def board_svg(b):
    out = []
    top = max(c["count"] for c in b["cells"]) or 1
    greens = ["#161b22", "#0e4429", "#006d32", "#26a641", "#39d353"]
    for i, c in enumerate(b["cells"]):
        x, y = xy(i); v = c["count"]
        lv = 0 if not v else 1 if v <= 2 else 2 if v <= 5 else 3 if v <= 12 else 4
        tip = f'{c["date"] or "future"}: {v} contributions'
        out.append(f'<rect class="t" data-i="{i}" x="{x-7:g}" y="{y-7:g}" width="14" height="14" rx="3.5" fill="{greens[lv]}"><title>{tip}</title></rect>')
    for r in range(ROWS):
        y = Y0 + r * PY + CELL + 10
        right = (ROWS - 1 - r) % 2 == 0
        for c in range(4, COLS - 2, 8):
            x = X0 + c * PX
            d = f"M{x} {y-3}l5 3-5 3" if right else f"M{x+5} {y-3}l-5 3 5 3"
            out.append(f'<path d="{d}" fill="none" stroke="#30363d" stroke-width="1.5"/>')
    for a, c in b["ladders"].items():
        (x1, y1), (x2, y2) = xy(int(a)), xy(c)
        dx, dy = x2 - x1, y2 - y1; L = (dx*dx + dy*dy) ** .5; ox, oy = -dy / L * 5, dx / L * 5
        g = [f'<g class="ladder" stroke="#fbbf24" stroke-linecap="round" opacity=".92">']
        for s in (1, -1):
            g.append(f'<line x1="{x1+s*ox:.1f}" y1="{y1+s*oy:.1f}" x2="{x2+s*ox:.1f}" y2="{y2+s*oy:.1f}" stroke-width="2.2"/>')
        k = max(3, int(L / 9))
        for j in range(1, k):
            mx, my = x1 + dx * j / k, y1 + dy * j / k
            g.append(f'<line x1="{mx+ox:.1f}" y1="{my+oy:.1f}" x2="{mx-ox:.1f}" y2="{my-oy:.1f}" stroke-width="1.4"/>')
        out.append("".join(g) + "</g>")
    for n, (a, c) in enumerate(b["snakes"].items()):
        p = bezier(int(a), c)
        d = f"M{p[0][0]:.1f} {p[0][1]:.1f}C{p[1][0]:.1f} {p[1][1]:.1f} {p[2][0]:.1f} {p[2][1]:.1f} {p[3][0]:.1f} {p[3][1]:.1f}"
        col, belly = (("#f43f5e", "#fecdd3"), ("#a855f7", "#e9d5ff"), ("#f97316", "#fed7aa"))[n % 3]
        hx, hy = p[0]
        out.append(f'<g fill="none" stroke-linecap="round"><path d="{d}" stroke="{col}" stroke-width="6" opacity=".9"/>'
            f'<path d="{d}" stroke="{belly}" stroke-width="2" stroke-dasharray="1 7"><animate attributeName="stroke-dashoffset" from="16" to="0" dur="1.2s" repeatCount="indefinite"/></path>'
            f'<path d="M{hx} {hy-6}v-5l-3-3m3 3l3-3" stroke="#ef4444" stroke-width="1.2"><animate attributeName="opacity" values="0;1;0;0" dur="{1.5+n*.17:.2f}s" repeatCount="indefinite"/></path>'
            f'<circle cx="{hx}" cy="{hy}" r="6.5" fill="{col}"/><circle cx="{hx-2.4}" cy="{hy-1.5}" r="1.5" fill="#fff"/><circle cx="{hx+2.4}" cy="{hy-1.5}" r="1.5" fill="#fff"/></g>')
    for i in b["shields"]:
        x, y = xy(i)
        out.append(f'<path class="sh" data-i="{i}" d="M{x} {y-7}l6 2.5v4.5q-1 5-6 7q-5-2-6-7v-4.5z" fill="#60a5fa" stroke="#dbeafe" stroke-width="1"><animate attributeName="opacity" values="1;.55;1" dur="1.6s" repeatCount="indefinite"/></path>')
    fx, fy = xy(N - 1)
    out.append(f'<text x="{fx}" y="{fy-10}" font-size="16" text-anchor="middle">🏆</text>')
    return "".join(out)

PIPS = {1: [(0,0)], 2: [(-1,-1),(1,1)], 3: [(-1,-1),(0,0),(1,1)], 4: [(-1,-1),(1,-1),(-1,1),(1,1)],
        5: [(-1,-1),(1,-1),(0,0),(-1,1),(1,1)], 6: [(-1,-1),(1,-1),(-1,0),(1,0),(-1,1),(1,1)]}

def animated_svg(b, turns, total):
    names = (NAME, "The Bug")
    path = [[(0.0, xy(0))], [(0.0, xy(0))]]
    t, spans = 1.0, []
    for u in turns:
        w, start = u["who"], t
        here = path[w][-1][1]
        t += .25; path[w].append((t, here))
        for i in u["walk"]:
            t += .06; path[w].append((t, xy(i)))
        if u["ride"]:
            t += .15; path[w].append((t, xy(u["ride"][1])))
            for p in ride_points(*u["ride"]):
                t += .06; path[w].append((t, p))
        if u["bumped"]:
            o = 1 - w
            path[o].append((t, path[o][-1][1])); t += .4; path[o].append((t, xy(u["bumped"][1])))
        t += .3; spans.append((start, t))
    end, dur = t, t + 5

    def window(a, z, inner):
        """Show `inner` only between a and z seconds of each loop."""
        keys, vals = [0, a / dur, z / dur], [0, 1, 0]
        if a == 0: keys, vals = [0, z / dur], [1, 0]
        return (f'<g opacity="0">{inner}<animate attributeName="opacity" calcMode="discrete" dur="{dur:.2f}s" repeatCount="indefinite" '
                f'keyTimes="{";".join(f"{k:.5f}" for k in keys)}" values="{";".join(map(str, vals))}"/></g>')

    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" font-family="ui-monospace,Menlo,Consolas,monospace">',
           f'<rect width="{W}" height="{H}" rx="14" fill="#0d1117" stroke="#30363d"/>',
           f'<text x="24" y="34" fill="#f0f6fc" font-size="18" font-weight="700">🐍 Commit Snakes &amp; Ladders 🪜</text>',
           f'<text x="24" y="56" fill="#8b949e" font-size="12">{total} contributions = the board · busy days grow ladders · quiet days breed bugs</text>',
           board_svg(b)]
    for w in (0, 1):
        pts = path[w] + [(dur, path[w][-1][1])]
        out.append(f'<g><circle r="8" fill="{P[w]}" stroke="#fff" stroke-width="2"/><text y="3.5" font-size="9" font-weight="700" text-anchor="middle" fill="#0d1117">{names[w][0] if w == 0 else "B"}</text>'
            f'<animateTransform attributeName="transform" type="translate" dur="{dur:.2f}s" repeatCount="indefinite" '
            f'keyTimes="{";".join(f"{a/dur:.5f}" for a,_ in pts)}" values="{";".join(f"{x:.1f},{y:.1f}" for _,(x,y) in pts)}"/></g>')
    for u, (a, z) in zip(turns, spans):
        w = u["who"]
        dice = ""
        for n, v in enumerate((u["a"], u["b"])):
            cx, cy = 786 + n * 46, 40
            dice += f'<rect x="{cx-18}" y="{cy-18}" width="36" height="36" rx="8" fill="#f0f6fc" stroke="{P[w]}" stroke-width="3"/>'
            dice += "".join(f'<circle cx="{cx+dx*9}" cy="{cy+dy*9}" r="3.2" fill="#0d1117"/>' for dx, dy in PIPS[v])
        msg = f'{names[w]} moves {u["roll"]}' + (f' and {u["note"]}' if u["note"] else "")
        out.append(window(a, z, dice + f'<text x="24" y="{H-16}" fill="{P[w]}" font-size="13">▶ {msg}</text>'))
    win = turns[-1]["who"]
    out.append(window(end, dur - .05, f'<rect x="268" y="162" width="360" height="72" rx="14" fill="#0d1117" stroke="{P[win]}" stroke-width="3"/>'
        f'<text x="448" y="194" fill="#f0f6fc" font-size="20" font-weight="700" text-anchor="middle">🏆 {names[win]} wins!</text>'
        f'<text x="448" y="218" fill="#8b949e" font-size="12" text-anchor="middle">{len(turns)} turns · new match daily</text>'))
    out.append(f'<text x="{W-24}" y="{H-16}" fill="#8b949e" font-size="12" text-anchor="end">click to play ▸</text></svg>')
    return "".join(out)

def main():
    days = fetch() if os.environ.get("GH_TOKEN") else json.loads((ROOT / "data/contributions.json").read_text())
    total = sum(v for _, v in days)
    board = make_board(days, random.Random(f"{USER}-board-{days[-1][0][:7]}"))  # new board monthly
    turns = simulate(board, random.Random(f"{USER}-{days[-1][0]}"))             # new match daily
    (ROOT / "assets/snake-ladder.svg").write_text(animated_svg(board, turns, total), encoding="utf-8")
    data = {"name": NAME, "total": total, "W": W, "H": H, "N": N, "board": board_svg(board),
            "xy": [xy(i) for i in range(N)], "cells": board["cells"], "ladders": board["ladders"],
            "snakes": board["snakes"], "shields": board["shields"],
            "rides": {a: ride_points(k, a, c) for k, m in (("l", board["ladders"]), ("s", board["snakes"])) for a, c in m.items()}}
    tpl = (ROOT / "scripts/template.html").read_text(encoding="utf-8")
    (ROOT / "docs/index.html").write_text(tpl.replace("__DATA__", json.dumps(data).replace("</", "<\\/")), encoding="utf-8")
    print(f"{len(turns)} turns, {len(board['ladders'])} ladders, {len(board['snakes'])} snakes")

if __name__ == "__main__":
    main()
