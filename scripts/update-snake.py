"""Animate only the squares exposed by the public GitHub contribution calendar."""
from collections import deque
from html.parser import HTMLParser
from pathlib import Path
import re
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[1]
CALENDAR_URL = "https://github.com/users/TreFSkyPuL/contributions"
PALETTE = ("#2b2235", "#553373", "#7b44a5", "#a55bce", "#ce84f2")
CELL = 15
MARGIN = 5
NEIGHBORS = ((1, 0), (0, -1), (0, 1), (-1, 0))


class Calendar(HTMLParser):
    def __init__(self):
        super().__init__()
        self.days = {}

    def handle_starttag(self, tag, attrs):
        entry = dict(attrs)
        if tag != "td" or "data-date" not in entry:
            return
        position = re.fullmatch(r"contribution-day-component-(\d)-(\d+)", entry.get("id", ""))
        if position:
            y, x = map(int, position.groups())
            level = int(entry["data-level"])
            if 0 <= y < 7 and 0 <= x < 55 and 0 <= level < len(PALETTE):
                self.days[x, y] = level


def fetch_days():
    parser = Calendar()
    request = Request(CALENDAR_URL, headers={"User-Agent": "VioletWoodsProfile/1.0"})
    with urlopen(request, timeout=20) as response:
        data = response.read(1_000_001)
        if len(data) > 1_000_000:
            raise ValueError("Unexpectedly large contribution calendar")
    parser.feed(data.decode("utf-8"))
    if not 300 <= len(parser.days) <= 385:
        raise ValueError("GitHub did not return a complete public calendar")
    return parser.days


def center(point):
    return tuple(round(coordinate * CELL) + MARGIN + 5 for coordinate in point)


def render_snake(snake, direction):
    body = [center(point) for point in snake]
    x, y = body[-1]
    dx, dy = direction

    def face(forward, side):
        return x + dx * forward - dy * side, y + dy * forward + dx * side

    spine = " ".join(f"{px},{py}" for px, py in body)
    corners = [face(a, b) for a, b in ((-7, -7), (3, -7), (7, -4), (7, 4), (3, 7), (-7, 7))]
    head = " ".join(f"{px},{py}" for px, py in corners)
    yield f'<polyline points="{spine}" fill="none" stroke="#5d357e" stroke-width="12" stroke-linejoin="round"/>'
    yield f'<polyline points="{spine}" fill="none" stroke="#af73de" stroke-width="8" stroke-linejoin="round"/>'
    yield f'<polygon points="{head}" fill="#d8a8f4" stroke="#754595"/>'
    for side in (-3, 3):
        eye_x, eye_y = face(3, side)
        yield f'<rect x="{eye_x}" y="{eye_y}" width="2" height="2" fill="#381d55"/>'


def next_step(days, body, goals):
    head = body[-1]
    seen = set(body)
    queue = deque([(head, None)])
    while queue:
        (x, y), first = queue.popleft()
        for dx, dy in NEIGHBORS:
            cell = x + dx, y + dy
            if cell not in days or cell in seen:
                continue
            step = first or cell
            if cell in goals:
                return step
            seen.add(cell)
            queue.append((cell, step))
    return None


def animate(days, assets):
    active = {point for point, level in days.items() if level}
    last_column = max(x for x, _ in days)
    first_column = min((x for x, _ in active), default=8)
    x = min(last_column - 2, max(7, first_column - 1))
    body = [(x - 5, 5), (x - 4, 5), (x - 3, 5), (x - 3, 4), (x - 3, 3), (x - 2, 3), (x - 1, 3), (x, 3)]
    fallback = {(last_column - 4, 1), (last_column - 2, 5), (x + 1, 3)}
    goals = (active - set(body)) or (fallback - set(body))
    consumed = {point: 0 for point in body if point in active}
    frames = [(body, (1, 0))]
    for _ in range(len(days)):
        point = next_step(days, body, goals)
        if point is None:
            break
        head_x, head_y = body[-1]
        direction = point[0] - head_x, point[1] - head_y
        goals.discard(point)
        grows = point in active and len(body) < 11
        after = (body if grows else body[1:]) + [point]
        before = [body[0], *body] if grows else body
        halfway = [((ax + bx) / 2, (ay + by) / 2) for (ax, ay), (bx, by) in zip(before, after)]
        frames.append((halfway, direction))
        if point in active:
            consumed.setdefault(point, len(frames))
        body = after
        frames.append((body, direction))

    starts = [0] + [180 + i * 45 for i in range(len(frames) - 1)]
    duration = starts[-1] + 350
    width = (last_column + 1) * CELL + MARGIN * 2
    height = 7 * CELL + MARGIN * 2
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">']

    def animation(attribute, values, times):
        key_times = ";".join(f"{time / duration:.8f}" for time in times)
        return (f'<animate attributeName="{attribute}" calcMode="discrete" values="{values}" '
                f'keyTimes="{key_times}" dur="{duration}ms" repeatCount="indefinite"/>')

    for point, level in sorted(days.items()):
        x, y = center(point)
        eaten = consumed.get(point)
        fill = PALETTE[0 if eaten == 0 else level]
        square = f'<rect x="{x - 5}" y="{y - 5}" width="11" height="11" rx="2" fill="{fill}"'
        if eaten:
            fade = animation("fill", f"{fill};{PALETTE[0]}", (0, starts[eaten]))
            svg.append(f"{square}>{fade}</rect>")
        else:
            svg.append(f"{square}/>")

    for index, (snake, direction) in enumerate(frames):
        if index == 0:
            svg.append('<g>')
            if len(frames) > 1:
                svg.append(animation("visibility", "visible;hidden", (0, starts[1])))
        else:
            svg.append('<g visibility="hidden">')
            if index == len(frames) - 1:
                svg.append(animation("visibility", "hidden;visible", (0, starts[index])))
            else:
                svg.append(animation("visibility", "hidden;visible;hidden", (0, starts[index], starts[index + 1])))
        svg.extend(render_snake(snake, direction))
        svg.append('</g>')
    svg.append('</svg>')
    (assets / "snake.svg").write_text("\n".join(svg) + "\n", encoding="utf-8", newline="\n")


def main():
    days = fetch_days()
    assets = ROOT / "assets"
    assets.mkdir(exist_ok=True)
    animate(days, assets)
    print(f"Rendered {len(days)} public contribution days.")


if __name__ == "__main__":
    main()
