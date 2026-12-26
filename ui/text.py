"""Cached text and LaTeX-style formulas.

Typesetting a formula is slow, drawing the finished picture is not, so each
formula is typeset once and reused. Changing numbers use plain text instead.
"""

from functools import lru_cache
from pathlib import Path

import matplotlib
import numpy as np
import pygame
from matplotlib.font_manager import FontProperties
from matplotlib.mathtext import MathTextParser

_FONTS = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
_parser = MathTextParser("agg")


@lru_cache(maxsize=32)
def _font(size, italic):
    name = "STIXGeneralItalic.ttf" if italic else "STIXGeneral.ttf"
    return pygame.font.Font(str(_FONTS / name), size)


@lru_cache(maxsize=512)
def _text_image(string, size, color, italic):
    return _font(size, italic).render(string, True, color)


def text(surface, string, pos, size=18, color=(255, 255, 255), anchor="topleft", italic=False):
    image = _text_image(string, size, tuple(color), italic)
    rect = image.get_rect(**{anchor: (round(pos[0]), round(pos[1]))})
    surface.blit(image, rect)
    return rect


def spaced(string):
    """Wide capitals, used for titles and captions."""
    return "\u2009\u200a".join(string.upper())


@lru_cache(maxsize=256)
def formula_image(latex, size=20, color=(255, 255, 255)):
    props = FontProperties(size=size, math_fontfamily="stix")
    parsed = _parser.parse(f"${latex}$", dpi=96, prop=props)
    alpha = np.asarray(parsed.image, dtype=np.uint8)
    height, width = alpha.shape
    image = pygame.Surface((width, height), pygame.SRCALPHA)
    image.fill((*color, 0))
    pixels = pygame.surfarray.pixels_alpha(image)
    pixels[:] = alpha.T
    del pixels  # unlock the surface
    return image
