"""Small vector-style symbols and data plots for the Tk dashboard."""

from functools import lru_cache
from math import cos, sin, pi

from PIL import Image, ImageColor, ImageDraw

DARK = dict(bg="#10161c", surface="#171f27", header="#202b35", border="#394955",
            text="#f1f6fb", muted="#a8bbc9", track="#425461", green="#58eda2",
            blue="#32d7ee", gold="#ffc75b", red="#ff8974", hover="#283842")
LIGHT = dict(bg="#edf2f6", surface="#ffffff", header="#e3ecf2", border="#bccdd7",
             text="#152939", muted="#4b6474", track="#cbd9e2", green="#008456",
             blue="#007b9c", gold="#aa6600", red="#ba3727", hover="#dcebf2")


def mix(a, b, weight):
    return "#%02x%02x%02x" % tuple(round(x * (1 - weight) + y * weight)
                                 for x, y in zip(ImageColor.getrgb(a), ImageColor.getrgb(b)))


@lru_cache(maxsize=128)
def symbol(name, color, size):
    """Draw scalable, anti-aliased line icons on a 24-unit grid."""
    image = Image.new("RGBA", (96, 96))
    draw = ImageDraw.Draw(image)

    def coords(points):
        return tuple(round(4 * p) for p in points)

    def line(*points):
        draw.line(coords(points), fill=color, width=7, joint="curve")

    def oval(x, y, radius, solid=False):
        draw.ellipse(coords((x-radius, y-radius, x+radius, y+radius)),
                     outline=color, width=6, fill=color if solid else None)

    def box(x, y, right, bottom, radius=2):
        draw.rounded_rectangle(coords((x, y, right, bottom)), radius*4, outline=color, width=7)

    if name == "overview":
        for x, y in ((4, 13), (10, 4), (16, 9)):
            draw.rectangle(coords((x, y, x+3, 21)), fill=color)
    elif name == "history":
        line(2, 19, 8, 10, 13, 14, 21, 4)
        line(15, 4, 21, 4, 21, 10)
    elif name == "calendar":
        box(3, 5, 21, 21, 3)
        line(3, 10, 21, 10)
        for x in (8, 16):
            line(x, 2, x, 7)
    elif name == "bell":
        line(2, 18, 5, 13, 5, 9, 6, 6, 9, 4, 12, 3, 15, 4, 18, 6, 19, 9,
             19, 13, 22, 18, 2, 18)
        line(10, 20, 11, 21, 13, 21, 14, 20)
    elif name == "settings":
        points = []
        for i in range(33):
            angle = pi * (i-0.5) / 16
            r = 10.8 if i % 4 < 2 else 8.3
            points.extend((12+r*cos(angle), 12+r*sin(angle)))
        line(*points)
        oval(12, 12, 4)
    elif name in ("clock", "timer"):
        oval(12, 13 if name == "timer" else 12, 9 if name == "timer" else 10)
        line(12, 7, 12, 13, 16, 15)
        if name == "timer":
            line(9, 1, 15, 1)
            line(12, 1, 12, 4)
    elif name == "refresh":
        draw.arc((10, 10, 86, 86), 33, 327, fill=color, width=8)
        line(21, 2, 21, 8, 15, 8)
    elif name == "down":
        line(5, 9, 12, 16, 19, 9)
    elif name == "edit":
        line(3, 21, 4, 15, 17, 2, 22, 7, 9, 20, 3, 21)
        line(14, 5, 19, 10)
    elif name == "sliders":
        for x, y in ((8, 5), (16, 12), (10, 19)):
            line(2, y, x-2, y)
            oval(x, y, 2.5)
            line(x+2, y, 22, y)
    elif name == "temp":
        line(9, 14, 9, 4, 10, 2, 14, 2, 15, 4, 15, 14)
        draw.arc((27, 48, 69, 90), -58, 238, fill=color, width=7)
        line(12, 9, 12, 18)
        oval(12, 17, 2, True)
    elif name == "humidity":
        line(12, 2, 5, 12, 4.5, 15, 5.5, 18, 8, 21, 12, 22, 16, 21, 18.5, 18,
             19.5, 15, 19, 12, 12, 2)
    elif name in ("vpd", "humidifier"):
        for x in (6, 12, 18):
            points = []
            for y in range(20):
                points.extend((x+1.3*sin(y*pi/10), 2+y*(0.43 if name == "humidifier" else 1)))
            line(*points)
        if name == "humidifier":
            box(3, 13, 21, 22)
            oval(12, 17.5, 1, True)
    elif name in ("fan", "exhaust"):
        if name == "exhaust":
            box(1, 5, 23, 19)
            oval(12, 12, 9)
        radius = 6 if name == "fan" else 4
        for i in range(3):
            angle = 2*pi*i/3 - pi/2
            oval(12+radius*cos(angle), 12+radius*sin(angle), radius*0.68)
        oval(12, 12, 1.7, True)
    elif name == "light":
        oval(12, 12, 5)
        for i in range(8):
            a = i*pi/4
            line(12+8*cos(a), 12+8*sin(a), 12+11*cos(a), 12+11*sin(a))
    elif name == "lock":
        box(4, 10, 20, 22)
        draw.arc((28, 6, 68, 48), 180, 360, fill=color, width=7)
        line(7, 6, 7, 10)
        line(17, 6, 17, 10)
        line(12, 14, 12, 18)
    elif name in ("plus", "minus"):
        line(4, 12, 20, 12)
        if name == "plus":
            line(12, 4, 12, 20)
    else:
        box(3, 3, 21, 21, 4)
        line(9, 8, 9, 12)
        line(15, 8, 15, 12)
        line(10, 16, 14, 16)
    return image.resize((size, size), Image.Resampling.LANCZOS)


def sparkline(values, width, height, color, background):
    """Show real samples only. Missing data splits the plot into separate runs."""
    w, h = width * 2, height * 2
    image = Image.new("RGBA", (w, h))
    line = ImageDraw.Draw(image)
    valid = [v for v in values if v is not None]
    if not valid:
        return Image.new("RGB", (width, height), background)
    low, high = min(valid), max(valid)
    span = max(high - low, 0.1)
    midpoint = (high + low) / 2
    mask = Image.new("L", (w, h))
    area = ImageDraw.Draw(mask)
    points = []
    for i, value in enumerate([*values, None]):
        if value is not None:
            x = 6 + i * (w-12) / max(1, len(values)-1)
            y = h * (0.48 - 0.74 * (value-midpoint) / span)
            points.append((x, y))
        elif points:
            if len(points) == 1:
                x, y = points[0]
                line.ellipse((x-5, y-5, x+5, y+5), fill=color)
            else:
                area.polygon([*points, (points[-1][0], h), (points[0][0], h)], fill=255)
                line.line(points, fill=color, width=5, joint="curve")
            points = []
    gradient = Image.new("RGB", (1, h))
    for y in range(h):
        gradient.putpixel((0, y), ImageColor.getrgb(mix(background, color, 0.22*(1-y/h))))
    shade = Image.composite(gradient.resize((w, h)), Image.new("RGB", (w, h), background), mask)
    # Keep the stroke and single-sample markers on top of the shading.
    shade.paste(image, mask=image)
    return shade.resize((width, height), Image.Resampling.LANCZOS)
