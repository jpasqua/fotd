#!/usr/bin/env python3
"""Illustrate AM, FM and BPSK using the same I/Q signal generator.

Pillow is required. The plotted waveforms share a time axis; the vector shows
I and Q at its right edge. With the +Q sine convention, a positive vector
angle represents a carrier phase delay (rather than a phase advance).
"""

import argparse
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

TAU = 2 * math.pi
COLORS = {"I": "#087eaa", "Q": "#168b57", "RF": "#d33c35"}
MODES = (
    "AM",
    "FM",
    "BPSK",
)
DURATION = 6.0
FPS = 20
CARRIER = 3.0  # cycles per second of animation time
WINDOW = 2.0


def font(size, bold=False):
    candidates = (["/System/Library/Fonts/Supplemental/Arial Bold.ttf"] if bold else
                  ["/System/Library/Fonts/Supplemental/Arial.ttf"])
    candidates += ["DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"]
    for candidate in candidates:
        try:
            return ImageFont.truetype(candidate, size)
        except OSError:
            pass
    return ImageFont.load_default()


def iq(mode, t):
    """Return baseband I and Q. Each example repeats every DURATION seconds."""
    if mode == "AM":
        return 0.62 + 0.32 * math.cos(TAU * t / 3), 0.0
    if mode == "FM":
        # A continuously rotating vector with a smoothly varying rotation rate.
        # With the +Q sine convention, counterclockwise rotation lowers RF frequency.
        angle = TAU * t + 2.4 * math.sin(TAU * t / 3)
        return 0.82 * math.cos(angle), 0.82 * math.sin(angle)
    # Flip between opposite phases every 1.5 seconds.
    return (0.82 if (t % 3.0) < 1.5 else -0.82), 0.0


def signals(mode, t):
    i, q = iq(mode, t)
    carrier_phase = TAU * CARRIER * t
    i_wave = i * math.cos(carrier_phase)
    q_wave = q * math.sin(carrier_phase)
    return i_wave, q_wave, i_wave + q_wave


def frame(mode, t, fonts):
    title, body, small = fonts
    image = Image.new("RGB", (1000, 660), "#f7fafb")
    draw = ImageDraw.Draw(image)
    draw.text((40, 20), "I/Q: One signal, many possibilities", font=title, fill="#173544")
    subtitles = {
        "AM": ("The vector grows and", "shrinks; the amplitude", "is modulated."),
        "FM": ("The vector turns at", "different rates; the", "frequency is modulated."),
        "BPSK": ("The vector flips direction;", "the phase reverses."),
    }

    left, right = 76, 650
    centers = (145, 335, 525)
    names = ("I component", "Q component", "Combined RF signal")
    for row, (center, name, color) in enumerate(zip(centers, names, COLORS.values())):
        draw.rounded_rectangle((40, center - 82, 680, center + 78), radius=10,
                               fill="white", outline="#dbe5e9")
        draw.text((56, center - 76), name, font=body, fill=color)
        draw.line((left, center, right, center), fill="#b6c8cf", width=2)
        # Draw at four times the resolution, then downsample for smooth edges.
        factor = 4
        trace = Image.new("RGBA", ((right - left + 1) * factor, 112 * factor))
        trace_draw = ImageDraw.Draw(trace)
        points = []
        for sx in range(trace.width):
            x = left + sx / factor
            sample_t = t - WINDOW + WINDOW * (x - left) / (right - left)
            value = signals(mode, sample_t)[row]
            points.append((sx, (56 - 48 * value) * factor))
        trace_draw.line(points, fill=color, width=3 * factor, joint="curve")
        trace = trace.resize((right - left + 1, 112), Image.Resampling.LANCZOS)
        image.paste(trace, (left, center - 56), trace)
        draw.line((right, center - 55, right, center + 55), fill="#aabac1", width=1)
        x, y = right, center - 48 * signals(mode, t)[row]
        draw.ellipse((x - 4, y - 4, x + 4, y + 4), fill=color)

    draw.rounded_rectangle((700, 63, 960, 570), radius=10, fill="white", outline="#dbe5e9")
    draw.text((719, 79), mode, font=title, fill="#173544")
    for line, text in enumerate(subtitles[mode]):
        draw.text((719, 123 + line * 23), text, font=small, fill="#526c78")
    cx, cy, scale = 830, 330, 92
    draw.ellipse((cx-scale, cy-scale, cx+scale, cy+scale), outline="#e1eaed", width=2)
    draw.line((cx-scale-12, cy, cx+scale+12, cy), fill="#b6c8cf", width=2)
    draw.line((cx, cy-scale-12, cx, cy+scale+12), fill="#b6c8cf", width=2)
    draw.text((cx+scale+4, cy+8), "I", font=body, fill=COLORS["I"])
    draw.text((cx+8, cy-scale-20), "Q", font=body, fill=COLORS["Q"])
    i, q = iq(mode, t)
    x, y = cx + scale * i, cy - scale * q
    # Colored projections connect the vector diagram to the two components.
    draw.line((cx, cy, x, cy), fill=COLORS["I"], width=5)
    draw.line((x, cy, x, y), fill=COLORS["Q"], width=5)
    draw.line((cx, cy, x, y), fill=COLORS["RF"], width=4)
    draw.ellipse((x-5, y-5, x+5, y+5), fill=COLORS["RF"])
    draw.text((719, 465), "Length: amplitude", font=small, fill="#526c78")
    draw.text((719, 492), "Angle: phase", font=small, fill="#526c78")
    draw.text((43, 635), "Time →    •    I and Q are combined to produce the red RF signal", font=small, fill="#526c78")
    return image


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", nargs="?", type=Path, default=Path("data/images/iq-animation.gif"), help="output GIF path")
    args = parser.parse_args()
    fonts = (font(30, True), font(20, True), font(16))
    frames = [frame(mode, n / FPS, fonts) for mode in MODES for n in range(int(DURATION * FPS))]
    # Exclusive creation avoids silently replacing an existing image.
    with args.output.open("xb") as output:
        frames[0].save(output, format="GIF", save_all=True, append_images=frames[1:],
                       duration=1500 // FPS, loop=0, disposal=2, optimize=True)
    print(f"Created {args.output}")


if __name__ == "__main__":
    main()
