#!/usr/bin/env python3
"""
score_tacta.py — Detect visible scoring dots in an end-of-game Tacta photo,
classify them by player color, and produce one labeled overlay image per
color plus a text/JSON summary.

Usage:
    python3 score_tacta.py <input_image> <output_dir> [--exclude x1,y1 x2,y2 ...]

What it does:
  1. Finds solid white circular dots in the photo (Hough circle detection,
     filtered by fill-brightness/uniformity so the numbered badge circles —
     which have a dark center and a printed digit — are excluded).
  2. Also throws out low-saturation hits (these are almost always false
     positives on background: tablecloths, tile, clothing, table edge).
  3. Classifies each remaining dot by the hue of the card color around it,
     using the 6 official Tacta colors (red, orange, green, blue, purple,
     pink). Colors with zero matches are skipped.
  4. Writes one overlay JPEG per color (dots circled + sequentially
     numbered + running total in a corner box), plus a summary.

IMPORTANT — this is a heuristic computer-vision pipeline, not guaranteed
100% correct. ALWAYS show the per-color overlay images to the user before
treating the counts as final scores, and ask them to flag any wrong circle
(false positive on background/text, or a real dot that got missed). Re-run
with --exclude (and, if needed, adjusted hue ranges below) to correct.
"""

import sys
import argparse
import json
import cv2
import numpy as np

# Approximate hue bands in OpenCV HSV (H: 0-180). These are starting points —
# lighting, photo white balance, and printing batch can shift a color's hue
# by 5-15 degrees, so if a color is being misclassified, nudge its range here.
COLOR_BANDS = {
    "red":    [(0, 8), (172, 180)],
    "orange": [(9, 20)],
    "green":  [(40, 80)],
    "blue":   [(95, 140)],
    "purple": [(141, 155)],
    "pink":   [(156, 172)],
}

COLOR_DRAW_BGR = {
    "red":    (40, 40, 220),
    "orange": (0, 140, 255),
    "green":  (60, 170, 60),
    "blue":   (230, 120, 20),
    "purple": (200, 60, 140),
    "pink":   (180, 20, 220),
}


def detect_raw_circles(gray):
    gray_blur = cv2.medianBlur(gray, 5)
    circles = cv2.HoughCircles(
        gray_blur, cv2.HOUGH_GRADIENT, dp=1, minDist=25,
        param1=80, param2=25, minRadius=8, maxRadius=22,
    )
    if circles is None:
        return []
    return [(int(x), int(y), int(r)) for x, y, r in circles[0]]


def filter_solid_dots(gray, circles):
    """Keep only uniformly-bright circles (real dots), drop dark-centered
    number badges and noise."""
    good = []
    for (x, y, r) in circles:
        mask = np.zeros(gray.shape, np.uint8)
        cv2.circle(mask, (x, y), max(1, int(r * 0.6)), 255, -1)
        pix = gray[mask == 255]
        if pix.size == 0:
            continue
        if pix.mean() > 200 and pix.std() < 25:
            good.append((x, y, r))
    return good


def classify_color(hsv, gray_shape, x, y, r):
    h, w = gray_shape
    outer = int(r * 2.4)
    inner = int(r * 1.4)
    lim = min(x, y, w - x, h - y) - 1
    rad = min(outer, lim) if lim > 1 else outer
    mask = np.zeros(gray_shape, np.uint8)
    cv2.circle(mask, (x, y), rad, 255, -1)
    cv2.circle(mask, (x, y), inner, 0, -1)
    hsv_pix = hsv[mask == 255]
    if len(hsv_pix) == 0:
        return None
    sat = hsv_pix[:, 1].astype(float)
    colored = hsv_pix[sat > 60]  # drop low-saturation = background/false positive
    if len(colored) < 5:
        return None
    mean_hue = colored[:, 0].mean()
    for color, bands in COLOR_BANDS.items():
        for (lo, hi) in bands:
            if lo <= mean_hue <= hi:
                return color
    return None


def load_exclusions(path):
    try:
        with open(path) as f:
            return set(tuple(p) for p in json.load(f))
    except FileNotFoundError:
        return set()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("input_image")
    ap.add_argument("output_dir")
    ap.add_argument("--exclude-file", default=None,
                     help="JSON file of [x,y] centers (approx) to drop as "
                          "confirmed false positives from a previous pass.")
    args = ap.parse_args()

    img = cv2.imread(args.input_image)
    if img is None:
        sys.exit(f"Could not read image: {args.input_image}")
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)

    raw = detect_raw_circles(gray)
    solid = filter_solid_dots(gray, raw)

    by_color = {}
    for (x, y, r) in solid:
        color = classify_color(hsv, gray.shape, x, y, r)
        if color is None:
            continue
        by_color.setdefault(color, []).append((x, y, r))

    exclusions = set()
    if args.exclude_file:
        exclusions = load_exclusions(args.exclude_file)

    def is_excluded(x, y):
        return any(abs(x - ex) < 20 and abs(y - ey) < 20 for ex, ey in exclusions)

    font = cv2.FONT_HERSHEY_SIMPLEX
    summary = {}
    for color, dots in by_color.items():
        dots = [d for d in dots if not is_excluded(d[0], d[1])]
        if not dots:
            continue
        dots_sorted = sorted(dots, key=lambda c: (round(c[1] / 150), c[0]))
        draw_color = COLOR_DRAW_BGR.get(color, (0, 0, 0))
        out = img.copy()
        for i, (x, y, r) in enumerate(dots_sorted, start=1):
            cv2.circle(out, (x, y), r + 4, draw_color, 7)
            label = str(i)
            (tw, th), _ = cv2.getTextSize(label, font, 1.4, 3)
            tx, ty = x - tw // 2, y - r - 16
            cv2.rectangle(out, (tx - 8, ty - th - 8), (tx + tw + 8, ty + 10),
                          (255, 255, 255), -1)
            cv2.putText(out, label, (tx, ty), font, 1.4, draw_color, 3, cv2.LINE_AA)
        box_w, box_h = 620, 130
        cv2.rectangle(out, (20, 20), (20 + box_w, 20 + box_h), (255, 255, 255), -1)
        cv2.rectangle(out, (20, 20), (20 + box_w, 20 + box_h), (0, 0, 0), 4)
        cv2.putText(out, f'{color.capitalize()} dots: {len(dots_sorted)}',
                    (45, 105), font, 1.7, draw_color, 4, cv2.LINE_AA)
        out_path = f"{args.output_dir}/tacta_{color}_dots.jpg"
        cv2.imwrite(out_path, out, [cv2.IMWRITE_JPEG_QUALITY, 92])
        summary[color] = {"count": len(dots_sorted), "image": out_path,
                           "centers": [[x, y] for x, y, r in dots_sorted]}

    with open(f"{args.output_dir}/tacta_summary.json", "w") as f:
        json.dump(summary, f, indent=2)

    print(json.dumps({c: v["count"] for c, v in summary.items()}, indent=2))
    if summary:
        winner_color = max(summary, key=lambda c: summary[c]["count"])
        top = summary[winner_color]["count"]
        winners = [c for c in summary if summary[c]["count"] == top]
        if len(winners) > 1:
            print(f"Tie for the win: {', '.join(winners)} at {top} points each.")
        else:
            print(f"Winner: {winner_color} with {top} points.")


if __name__ == "__main__":
    main()
