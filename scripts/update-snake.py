"""Animate only the squares exposed by the public GitHub contribution calendar."""
from html.parser import HTMLParser
from pathlib import Path
import re
from urllib.request import Request, urlopen

from PIL import Image, ImageDraw


ROOT = Path(__file__).resolve().parents[1]
CALENDAR_URL = "https://github.com/users/TreFSkyPuL/contributions"
PALETTE = ("#2e2043", "#563478", "#7847a8", "#a267d4", "#c491f5")
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


class Calendar(HTMLParser):
    def __init__(self):
        super().__init__()
        self.days = {}

    def handle_starttag(self, tag, attrs):
        entry = dict(attrs)
        if tag != "td" or "data-date" not in entry:
            return
        position = re.fullmatch(r"contribution-day-component-(\d)-(\d+)", entry.get("id", ""))
        date = re.fullmatch(r"\d{4}-(\d\d)-\d\d", entry["data-date"])
        if position and date:
            y, x = map(int, position.groups())
            level = int(entry["data-level"])
            if 0 <= y < 7 and 0 <= x < 55 and 0 <= level < len(PALETTE):
                self.days[x, y] = (level, int(date[1]))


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
    cell = 13
    margin = 32
    top = 33
    columns = max(x for x, _ in days) + 1
    image = Image.new("RGB", (columns * cell + margin * 2, 150), "#1a1129")
    draw = ImageDraw.Draw(image)
    draw.rectangle((1, 1, image.width - 2, image.height - 2), outline="#51386b", width=2)
    last_month = 0
    last_label = -5
    for x in range(columns):
        month = next(days[x, y][1] for y in range(7) if (x, y) in days)
        if month != last_month and x - last_label >= 3:
            draw.text((margin + x * cell, 14), MONTHS[month - 1], fill="#c4a7d7")
            last_month, last_label = month, x
    for (x, y), (level, _) in days.items():
        x0, y0 = margin + x * cell, top + y * cell
        color = PALETTE[0 if (x, y) in consumed else level]
        draw.rectangle((x0, y0, x0 + 9, y0 + 9), fill=color)
    for index, (x, y) in enumerate(snake):
        x0, y0 = margin + x * cell, top + y * cell
        draw.rectangle((x0, y0, x0 + 9, y0 + 9), fill=("#f1d4a7" if not index else "#c795ef" if index < 3 else "#9065bc"))
        if index == 0:
            draw.point((x0 + 6, y0 + 3), fill="#392347")
            draw.point((x0 + 6, y0 + 6), fill="#392347")
        elif index == 1:
            draw.line((x0 + 1, y0 + 1, x0 + 8, y0 + 1), fill="#e3b8f6")
    return image


def animate(days, destination):
    occupied = {point for point, (level, _) in days.items() if level}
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
    for step, point in enumerate(route):
        if point in occupied:
            eaten.add(point)
        tail = 4 + min(6, len(eaten))
        frames.append(render(days, eaten, route[max(0, step - tail + 1):step + 1][::-1]))
        durations.append(125 if len(route) < 175 else 85)
    durations[0] = 510
    durations[-1] = 650
    frames[0].save(destination, save_all=True, append_images=frames[1:], duration=durations, loop=0, optimize=True)


def main():
    days = fetch_days()
    assets = ROOT / "assets"
    assets.mkdir(exist_ok=True)
    render(days).save(assets / "contributions.png", optimize=True)
    animate(days, assets / "snake.gif")
    print(f"Rendered {len(days)} public contribution days.")


if __name__ == "__main__":
    main()
