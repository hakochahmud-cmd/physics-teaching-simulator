"""Anti-aliased drawing helpers and the shared black-sky, pale-ground look."""

import math
import random

import pygame
from pygame import gfxdraw

import config as c
from ui.text import text

_LIMIT = 30000  # gfxdraw takes 16-bit coordinates
_ground = None
_rng = random.Random(7)
_STARS = [(_rng.random() * c.WIDTH, _rng.random() * c.GROUND_Y,
           _rng.choice((60, 90, 130, 200)), _rng.uniform(0.01, 0.05)) for _ in range(130)]


def _ok(*points):
    return all(abs(v) < _LIMIT for p in points for v in p)


def line(surface, color, a, b, width=1):
    if width <= 1:
        pygame.draw.aaline(surface, color, a, b)
        return
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = math.hypot(dx, dy)
    if length < 0.01:
        return
    nx, ny = -dy / length * width / 2, dx / length * width / 2
    polygon(surface, color, [(a[0] + nx, a[1] + ny), (b[0] + nx, b[1] + ny),
                             (b[0] - nx, b[1] - ny), (a[0] - nx, a[1] - ny)])


def polygon(surface, color, points):
    if _ok(*points):
        gfxdraw.aapolygon(surface, points, color)
        gfxdraw.filled_polygon(surface, points, color)


def disc(surface, color, center, radius):
    if _ok(center) and radius < 4000:
        x, y, r = round(center[0]), round(center[1]), max(1, round(radius))
        gfxdraw.aacircle(surface, x, y, r, color)
        gfxdraw.filled_circle(surface, x, y, r, color)


def ring(surface, color, center, radius, width=2):
    points = [(center[0] + radius * math.cos(i * math.tau / 72),
               center[1] + radius * math.sin(i * math.tau / 72)) for i in range(73)]
    for a, b in zip(points, points[1:]):
        line(surface, color, a, b, width)


def path(surface, color, points, dashed=False):
    if len(points) < 2:
        return
    if dashed:
        for a, b in zip(points[::2], points[1::2]):
            line(surface, color, a, b)
    else:
        pygame.draw.aalines(surface, color, False, points)


def dashes(surface, color, a, b, dash=6):
    a, b = pygame.Vector2(a), pygame.Vector2(b)
    count = min(400, int(a.distance_to(b) / dash))
    if count > 1:
        path(surface, color, [a.lerp(b, i / count) for i in range(count + 1)], dashed=True)


def arrow(surface, color, start, vector, label=""):
    start, vector = pygame.Vector2(start), pygame.Vector2(vector)
    length = vector.length()
    if length < 6:
        return
    unit = vector / length
    side = pygame.Vector2(-unit.y, unit.x)
    tip = start + vector
    line(surface, color, start, tip - unit * 7, 2)
    polygon(surface, color, [tip, tip - unit * 10 + side * 5, tip - unit * 10 - side * 5])
    if label:
        text(surface, label, tip + unit * 14, 18, color, "center", italic=True)


def angle(surface, color, origin, start, end, radius, label):
    """An arc between two directions, given in radians above horizontal."""
    def at(a, r):
        return origin[0] + r * math.cos(a), origin[1] - r * math.sin(a)

    path(surface, color, [at(start + (end - start) * i / 16, radius) for i in range(17)])
    if label:
        text(surface, label, at((start + end) / 2, radius + 14), 20, color, "center")


def block(surface, camera, center, along, half, label=""):
    """A square block. center is on screen; along is its world direction."""
    x = pygame.Vector2(along[0], -along[1]) * half * camera.ppm
    y = pygame.Vector2(-x.y, x.x)
    corners = [center + x + y, center - x + y, center - x - y, center + x - y]
    polygon(surface, (38, 38, 43), corners)
    for a, b in zip(corners, corners[1:] + corners[:1]):
        line(surface, c.WHITE, a, b, 2)
    if label:
        text(surface, label, center, 18, c.WHITE, "center", italic=True)


def terrain(surface, camera, ground):
    """Fill hills in the same pale tone as the level ground."""
    left, right = camera.to_world_x(-20), camera.to_world_x(c.WIDTH + 20)
    inside = [p for p in ground.points if left < p.x < right]
    top = [camera.to_screen(p) for p in
           [(left, ground.height(left)), *inside, (right, ground.height(right))]]
    floor = max(c.GROUND_Y + 8, max(p.y for p in top) + 8)
    polygon(surface, (206,) * 3, [*top, (top[-1].x, floor), (top[0].x, floor)])
    for a, b in zip(top, top[1:]):
        line(surface, (150,) * 3, a + (0, 3), b + (0, 3), 7)


def background(surface, camera):
    """Stars drift slightly as the camera moves; the ground slab is cached."""
    global _ground
    surface.fill(c.BLACK)
    shift = camera.x * camera.ppm - camera.user_pan
    for x, y, shade, depth in _STARS:
        surface.set_at((int(x - shift * depth) % c.WIDTH, int(y)), (shade,) * 3)
    if _ground is None:
        height = c.HEIGHT - c.GROUND_Y
        _ground = pygame.Surface((c.WIDTH, height)).convert()
        for y in range(height):
            shade = 150 if y < 7 else 205 + int(35 * y / height)
            pygame.draw.line(_ground, (shade,) * 3, (0, y), (c.WIDTH, y))
    surface.blit(_ground, (0, c.GROUND_Y))
    if camera.user_rise:  # looking up a hill: the lower area is now just a panel
        pygame.draw.rect(surface, c.BLACK, (0, c.GROUND_Y, c.WIDTH, 8))
