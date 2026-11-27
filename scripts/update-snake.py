"""Animate only the squares exposed by the public GitHub contribution calendar."""
from collections import deque
from html.parser import HTMLParser
from pathlib import Path
import re
from urllib.request import Request, urlopen

from PIL import Image, ImageDraw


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


def render(days, consumed, snake, direction):
    columns = max(x for x, _ in days) + 1
    image = Image.new("RGBA", (columns * CELL + MARGIN * 2, 7 * CELL + MARGIN * 2))
    draw = ImageDraw.Draw(image)
    for point, level in days.items():
        x, y = center(point)
        draw.rounded_rectangle((x - 5, y - 5, x + 5, y + 5), radius=2, fill=PALETTE[0 if point in consumed else level])
    body = [center(point) for point in snake]
    draw.line(body, width=12, fill="#5d357e", joint="curve")
    draw.line(body, width=8, fill="#af73de", joint="curve")
    x, y = body[-1]
    dx, dy = direction

    def face(forward, side):
        return x + dx * forward - dy * side, y + dy * forward + dx * side

    draw.polygon(
        [face(a, b) for a, b in ((-7, -7), (3, -7), (7, -4), (7, 4), (3, 7), (-7, 7))],
        fill="#d8a8f4", outline="#754595",
    )
    for side in (-3, 3):
        eye_x, eye_y = face(3, side)
        draw.rectangle((eye_x, eye_y, eye_x + 1, eye_y + 1), fill="#381d55")
    return image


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
    consumed = set(body) & active
    initial = render(days, consumed, body, (1, 0))
    frames = [initial]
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
        frames.append(render(days, consumed, halfway, direction))
        if point in active:
            consumed.add(point)
        body = after
        frames.append(render(days, consumed, body, direction))
    durations = [45] * len(frames)
    durations[0] = 180
    durations[-1] = 350
    frames[0].save(
        assets / "snake.gif", save_all=True, append_images=frames[1:], duration=durations,
        loop=0, optimize=True, disposal=2,
    )
    initial.save(assets / "contributions.png", optimize=True)


def main():
    days = fetch_days()
    assets = ROOT / "assets"
    assets.mkdir(exist_ok=True)
    animate(days, assets)
    print(f"Rendered {len(days)} public contribution days.")


if __name__ == "__main__":
    main()
