# SPDX-License-Identifier: GPL-3.0-or-later
import unittest

from PIL import Image

from gradia.graphics.redaction import Redaction, prepare_masks


class RedactionTests(unittest.TestCase):
    def render(self, image, masks, size=None):
        layers = prepare_masks(image, (0, 0), image.size, size or image.size, masks)
        for box, fill in layers:
            image.paste(fill, box)
        return image

    def test_overlapping_regions_do_not_sample_each_other(self):
        masks = [
            Redaction((-8, -8), (4, 8), "fringe", 2),
            Redaction((8, 8), (0, -8), "fringe", 2),
        ]
        for order in (masks, masks[::-1]):
            a = Image.new("RGBA", (20, 20), "blue")
            a.paste("yellow", (0, 0, 20, 2))
            b = a.copy()
            a.paste("red", (2, 2, 18, 18))
            b.paste((20, 150, 40, 0), (2, 2, 18, 18))
            result = self.render(a, order)
            self.assertEqual(result.tobytes(), self.render(b, order).tobytes())
            colors = set(result.crop((2, 2, 18, 18)).getdata())
            self.assertEqual(colors, {(0, 0, 255, 255), (255, 255, 0, 255)})

    def test_fallbacks_cover_every_pixel(self):
        for mode in ("solid", "fringe"):
            for size in ((1, 1), (101, 71)):
                mask = Redaction((-1, -1), (1, 1), mode, 8)
                image = Image.new("RGBA", size, "red")
                result = self.render(image, [mask], (2, 2))
                self.assertEqual(
                    result.tobytes(), Image.new("RGBA", size, "black").tobytes()
                )

    def test_fractional_bounds_and_transparent_fringe(self):
        image = Image.new("RGBA", (15, 15), (255, 0, 0, 0))
        mask = Redaction((1, 1), (-1, -1), "fringe", 8)
        result = self.render(image, [mask], (4, 4))
        self.assertEqual(
            result.crop((3, 3, 12, 12)).getextrema(), ((0, 0),) * 3 + ((255, 255),)
        )
        self.assertEqual(result.getpixel((2, 2)), (255, 0, 0, 0))
