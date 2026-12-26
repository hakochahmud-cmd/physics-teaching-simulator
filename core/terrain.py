"""Ground made of joined straight pieces, flat for ever at both ends.

A place on the ground can be given by x, or by s: distance along the surface.
"""

import math
from bisect import bisect_right

import pygame

FAR = 5000.0


class Terrain:
    def __init__(self, points):
        first, last = points[0], points[-1]
        self.points = [pygame.Vector2(first[0] - FAR, first[1]), *map(pygame.Vector2, points),
                       pygame.Vector2(last[0] + FAR, last[1])]
        self._xs = [p.x for p in self.points]
        self._s = [0.0]
        for a, b in zip(self.points, self.points[1:]):
            self._s.append(self._s[-1] + a.distance_to(b))

    @staticmethod
    def _piece(values, value):
        return max(0, min(len(values) - 2, bisect_right(values, value) - 1))

    def height(self, x):
        i = self._piece(self._xs, x)
        a, b = self.points[i], self.points[i + 1]
        return a.y + (b.y - a.y) * (x - a.x) / (b.x - a.x)

    def tangent(self, x):
        """Unit vector along the surface, pointing right."""
        i = self._piece(self._xs, x)
        return (self.points[i + 1] - self.points[i]).normalize()

    def s_at(self, x):
        i = self._piece(self._xs, x)
        return self._s[i] + self.points[i].distance_to((x, self.height(x)))

    def point(self, s):
        i = self._piece(self._s, s)
        return self.points[i].lerp(self.points[i + 1], max(0.0, min(1.0, (
            s - self._s[i]) / (self._s[i + 1] - self._s[i]))))

    def rise(self, s):
        """Height gained per metre travelled: the sine of the slope angle."""
        i = self._piece(self._s, s)
        return (self.points[i + 1].y - self.points[i].y) / (self._s[i + 1] - self._s[i])

    def resting_center(self, s, radius):
        """Centre of a ball on the surface, turning smoothly through corners."""
        along = (self.point(s + radius) - self.point(s - radius)).normalize()
        return self.point(s) + pygame.Vector2(-along.y, along.x) * radius


def roll(terrain, s, speed, g, dt, friction, drag):
    """Advance a ball along the ground with losses. Returns (s, speed)."""
    speed -= g * terrain.rise(s) * dt
    loss = (friction * g + drag * abs(speed)) * dt
    speed = 0.0 if abs(speed) <= loss else speed - math.copysign(loss, speed)
    return s + speed * dt, speed
