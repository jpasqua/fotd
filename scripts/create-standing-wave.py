#!/usr/bin/env python3
"""Draw an ideal standing wave as the sum of two traveling waves."""

import argparse
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def font(size, bold=False):
    candidates = (["/System/Library/Fonts/Supplemental/Arial Bold.ttf"] if bold else
                  ["/System/Library/Fonts/Supplemental/Arial.ttf"])
    candidates += ["DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"]
    for candidate in candidates:
        try:
            return ImageFont.truetype(candidate, size)
        except OSError:
            continue
    return ImageFont.load_default()


def create_frame(index, count):
    image = Image.new("RGB", (1000, 690), "#f7fafb")
    draw = ImageDraw.Draw(image)
    title, body, small = font(30, True), font(20, True), font(16)
    draw.text((42, 22), "How a standing wave forms", font=title, fill="#173544")
    draw.text((43, 64), "Equal-amplitude waves traveling in opposite directions add together", font=small, fill="#526c78")
    left, right = 85, 945
    phase = 2 * math.pi * index / count
    panels = [("Forward wave  →", "#087eaa", 190),
              ("Reflected wave  ←", "#db7a21", 380),
              ("Result: standing wave", "#7455b2", 570)]
    for label, color, center in panels:
        draw.rounded_rectangle((40, center - 82, 960, center + 78), radius=10, fill="white", outline="#dbe5e9")
        draw.text((56, center - 77), label, font=body, fill=color)
        draw.line((left, center, right, center), fill="#b6c8cf", width=2)
        points = []
        for x in range(left, right + 1, 2):
            position = (x - left) / (right - left)
            angle = 4 * math.pi * position
            forward = math.sin(angle - phase)
            reflected = math.sin(angle + phase)
            amplitude = forward if center == 190 else reflected if center == 380 else (forward + reflected) / 2
            points.append((x, round(center - 45 * amplitude)))
        draw.line(points, fill=color, width=4, joint="curve")
        if center == 570:
            for n in range(5):
                x = left + (right - left) * n / 4
                draw.ellipse((x - 4, center - 4, x + 4, center + 4), fill="#475e6a")
    draw.text((45, 665), "Ideal equal-amplitude waves  •  Dots mark fixed nodes  •  Result shown at half scale", font=small, fill="#526c78")
    return image


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", nargs="?", type=Path, default=Path("data/images/standing-wave.gif"), help="output GIF path")
    args = parser.parse_args()
    frames = [create_frame(i, 60) for i in range(60)]
    # Exclusive creation avoids silently replacing an existing image.
    with args.output.open("xb") as output:
        frames[0].save(output, format="GIF", save_all=True, append_images=frames[1:], duration=50, loop=0, disposal=2)
    print(f"Created {args.output}")


if __name__ == "__main__":
    main()
