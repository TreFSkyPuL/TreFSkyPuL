"""Animate only the squares exposed by the public GitHub contribution calendar."""
from html.parser import HTMLParser
from pathlib import Path
import re
from urllib.request import Request, urlopen

from PIL import Image, ImageDraw


ROOT = Path(__file__).resolve().parents[1]
CALENDAR_URL = "https://github.com/users/TreFSkyPuL/contributions"
PALETTE = ("#31283d", "#583579", "#7c46a6", "#a361cd", "#d086f6")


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


def render(days, consumed=(), snake=()):
    cell = 15
    margin = 4
    columns = max(x for x, _ in days) + 1
    image = Image.new("RGBA", (columns * cell + margin * 2, 7 * cell + margin * 2))
    draw = ImageDraw.Draw(image)
    for (x, y), level in days.items():
        x0, y0 = margin + x * cell, margin + y * cell
        color = PALETTE[0 if (x, y) in consumed else level]
        draw.rounded_rectangle((x0, y0, x0 + 10, y0 + 10), radius=2, fill=color)
    for (x, y), (next_x, next_y) in zip(snake, snake[1:]):
        if abs(next_x - x) + abs(next_y - y) == 1:
            draw.line(
                (margin + x * cell + 5, margin + y * cell + 5, margin + next_x * cell + 5, margin + next_y * cell + 5),
                fill="#b575e2", width=6,
            )
    for index in range(len(snake) - 1, -1, -1):
        x, y = snake[index]
        x0, y0 = margin + x * cell, margin + y * cell
        color = "#ebceff" if index == 0 else "#c290ed" if index < 3 else "#ad70db"
        draw.rounded_rectangle((x0, y0, x0 + 10, y0 + 10), radius=3, fill=color)
    return image


def animate(days, assets):
    occupied = {point for point, level in days.items() if level}
    columns = [x for x, _ in occupied]
    if not columns:
        columns = [x for x, _ in days]
    minimum = max(0, min(columns) - 1)
    maximum = min(max(x for x, _ in days), max(columns) + 1)
    route = [
        (x, y) for x in range(minimum, maximum + 1)
        for y in (range(7) if (x - minimum) % 2 == 0 else range(6, -1, -1))
        if (x, y) in days
    ]
    eaten = set()
    frames = []
    durations = []
    first_step = min(5, len(route) - 1)
    for step, point in enumerate(route):
        if step < first_step:
            continue
        if point in occupied:
            eaten.add(point)
        tail = 6 + min(3, len(eaten))
        frames.append(render(days, eaten, route[max(0, step - tail + 1):step + 1][::-1]))
        durations.append(125 if len(route) < 175 else 85)
    durations[0] = 510
    durations[-1] = 650
    frames[0].save(
        assets / "snake.gif", save_all=True, append_images=frames[1:], duration=durations,
        loop=0, optimize=True, disposal=2,
    )
    # Keep both the real contributions and a visible snake in the reduced-motion view.
    for step in range(len(route) - 1, first_step - 1, -1):
        still = route[max(0, step - 5):step + 1][::-1]
        if len({x for x, _ in still}) > 1 and len({y for _, y in still}) > 1:
            break
    render(days, snake=still).save(assets / "contributions.png", optimize=True)


def main():
    days = fetch_days()
    assets = ROOT / "assets"
    assets.mkdir(exist_ok=True)
    animate(days, assets)
    print(f"Rendered {len(days)} public contribution days.")


if __name__ == "__main__":
    main()
