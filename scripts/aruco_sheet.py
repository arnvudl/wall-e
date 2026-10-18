r"""Printable ArUco markers (DICT_4X4_50) for the v2 setup: each marker sits in a white square with a thin
cut line around it, so the white quiet zone keeps its width once cut out and laid on the dark green mat.

Usage (PowerShell, from the repo):  .venv\Scripts\python.exe scripts/aruco_sheet.py [--size-mm 70] [--ids 0-7]
Print at 100 % ("taille réelle"), then check the 50 mm scale bar with a ruler.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

DPI = 600
A4_MM = (210, 297)
DICTIONARY = cv2.aruco.DICT_4X4_50


def mm(value: float) -> int:
    return round(value * DPI / 25.4)


def marker_tile(marker_id: int, size_mm: float, border_mm: float) -> Image.Image:
    """Black marker centred in a white square, with a thin grey cut line on the outer edge."""
    side = mm(size_mm)
    marker = cv2.aruco.generateImageMarker(cv2.aruco.getPredefinedDictionary(DICTIONARY), marker_id, side)
    outer = side + 2 * mm(border_mm)
    tile = Image.new("L", (outer, outer), 255)
    tile.paste(Image.fromarray(marker), (mm(border_mm), mm(border_mm)))
    ImageDraw.Draw(tile).rectangle([0, 0, outer - 1, outer - 1], outline=150, width=max(1, mm(0.3)))
    return tile


def pages(ids: list[int], size_mm: float, border_mm: float) -> list[Image.Image]:
    page_w, page_h = mm(A4_MM[0]), mm(A4_MM[1])
    tile_px = mm(size_mm + 2 * border_mm)
    gap, label_h, margin = mm(6), mm(6), mm(7)
    cols = max(1, (page_w - 2 * margin + gap) // (tile_px + gap))
    rows = max(1, (page_h - 2 * margin - mm(14) + gap) // (tile_px + label_h + gap))
    try:
        font = ImageFont.truetype("arial.ttf", mm(3.5))  # the default font has no accents
    except OSError:
        font = ImageFont.load_default(size=mm(3.5))
    result = []
    per_page = cols * rows
    for start in range(0, len(ids), per_page):
        page = Image.new("L", (page_w, page_h), 255)
        draw = ImageDraw.Draw(page)
        x0 = (page_w - (cols * tile_px + (cols - 1) * gap)) // 2
        for k, marker_id in enumerate(ids[start:start + per_page]):
            r, c = divmod(k, cols)
            x, y = x0 + c * (tile_px + gap), margin + r * (tile_px + label_h + gap)
            page.paste(marker_tile(marker_id, size_mm, border_mm), (x, y))
            draw.text((x, y + tile_px + mm(1)), f"ArUco 4x4  id {marker_id}  ({size_mm:g} mm, bordure {border_mm:g} mm)",
                      fill=0, font=font)
        bar_y = page_h - margin
        draw.rectangle([margin, bar_y - mm(2), margin + mm(50), bar_y], fill=0)
        draw.text((margin + mm(53), bar_y - mm(4)), "50 mm : vérifier à la règle (impression à 100 %)", fill=0, font=font)
        result.append(page)
    return result


def parse_ids(text: str) -> list[int]:
    if "-" in text:
        first, last = text.split("-")
        return list(range(int(first), int(last) + 1))
    return [int(part) for part in text.split(",")]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--size-mm", type=float, default=70)
    parser.add_argument("--border-mm", type=float, default=12)
    parser.add_argument("--ids", default="0-7")
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()
    ids = parse_ids(args.ids)
    out = args.out or Path(__file__).resolve().parents[1] / "calibration" / "aruco" / (
        f"aruco_4x4_ids{ids[0]}-{ids[-1]}_{args.size_mm:g}mm.pdf")
    sheets = pages(ids, args.size_mm, args.border_mm)
    sheets[0].save(out, save_all=True, append_images=sheets[1:], resolution=DPI)
    print(f"{out} : {len(sheets)} page(s), {len(ids)} marqueurs de {args.size_mm:g} mm")


if __name__ == "__main__":
    main()
