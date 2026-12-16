# SPDX-License-Identifier: GPL-3.0-or-later

"""Opaque masks in final canvas coordinates, shared by display and export."""

from dataclasses import dataclass
from math import ceil, floor
from random import Random

from PIL import Image


@dataclass(frozen=True)
class Redaction:
    start: tuple
    end: tuple
    style: str
    block_size: float

    def bounds(self, preview, canvas):
        def interval(a, b, original, target):
            lo, hi = sorted((a, b))
            return (
                max(0, floor(target / 2 + lo * target / original)),
                min(target, ceil(target / 2 + hi * target / original)),
            )

        x, right = interval(self.start[0], self.end[0], preview[0], canvas[0])
        y, bottom = interval(self.start[1], self.end[1], preview[1], canvas[1])
        if right <= x or bottom <= y:
            raise ValueError("Redaction is outside the image")
        return x, y, right, bottom


def _palette(image, bounds):
    x, y, right, bottom = bounds
    colors = []
    for i in range(x, right):
        for j in (y - 1, bottom):
            if 0 <= j < image.height:
                colors.append(image.getpixel((i, j)))
    for j in range(y, bottom):
        for i in (x - 1, right):
            if 0 <= i < image.width:
                colors.append(image.getpixel((i, j)))
    return [color for color in colors if color[3] == 255]


def prepare_masks(source, position, canvas, preview, redactions):
    """Erase the entire union before reading any fringe or computing a shadow.

    Source is a private, rotated/cropped RGBA copy. Never use a filtered
    preview, a cached annotation background, or transparent hidden RGB.
    """
    regions = []
    for item in redactions:
        bounds = item.bounds(preview, canvas)
        box = tuple(v - position[i % 2] for i, v in enumerate(bounds))
        source.paste((0, 0, 0, 0), box)
        regions.append((item, bounds, box))

    masks = []
    for item, bounds, box in regions:
        x, y, right, bottom = bounds
        width, height = right - x, bottom - y
        # Never clamp an unavailable exterior edge back into the selection.
        palette = []
        if item.style == "fringe":
            left, top, r, b = box
            if left >= 0 and top >= 0 and r <= source.width and b <= source.height:
                palette = _palette(source, box)
        if palette:
            block = max(1, item.block_size * canvas[0] / preview[0])
            cols, rows = max(1, int(width / block)), max(1, int(height / block))
            rng = Random(0)
            grid = Image.new("RGBA", (cols, rows))
            grid.putdata(rng.choices(palette, k=cols * rows))
            fill = grid.resize((width, height), Image.Resampling.NEAREST)
        else:
            fill = Image.new("RGBA", (width, height), "black")
        masks.append((bounds, fill))
    for (_, _, box), (_, fill) in zip(regions, masks):
        source.paste(fill, box)
    return masks
