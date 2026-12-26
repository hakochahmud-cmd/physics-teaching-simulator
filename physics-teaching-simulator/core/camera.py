"""A 2D camera that frames the action.

World height 0 sits at GROUND_Y unless the user looks around a hilly scene.
"""

import math

import pygame

from config import GROUND_Y, SKY_TOP, WIDTH

MARGIN = 70
MAX_SCALE = 110.0  # pixels per metre at the closest automatic framing


class Camera:
    def __init__(self):
        self.x = 0.0
        self.scale = 60.0
        self.reset_user()

    def reset_user(self) -> None:
        """Drop manual zoom and pan, returning to automatic framing."""
        self.user_zoom = 1.0
        self.user_pan = 0.0
        self.user_rise = 0.0  # how far the world is shifted down, in pixels

    @staticmethod
    def framing(bounds):
        """(centre x, scale) that shows bounds = (left, right, top) in metres."""
        left, right, top = bounds
        scale = min((WIDTH - 2 * MARGIN) / max(right - left, 0.1),
                    (GROUND_Y - SKY_TOP) / max(top, 0.1), MAX_SCALE)
        return (left + right) / 2, scale

    def snap(self, bounds) -> None:
        self.x, self.scale = self.framing(bounds)

    def follow(self, bounds, dt: float) -> None:
        """Ease toward the framing for bounds, at the same rate at any FPS."""
        x, scale = self.framing(bounds)
        k = 1 - math.exp(-5 * dt)
        self.x += (x - self.x) * k
        self.scale *= (scale / self.scale) ** k

    @property
    def ppm(self) -> float:
        return self.scale * self.user_zoom

    def zoom_at(self, screen_x: float, factor: float, screen_y: float | None = None) -> None:
        """Manual zoom that keeps the point under the mouse in place.

        Without screen_y, the ground line stays put instead.
        """
        old_ppm = self.ppm
        world_x = self.to_world_x(screen_x)
        self.user_zoom = max(0.25, min(8.0, self.user_zoom * factor))
        self.user_pan += screen_x - self.to_screen((world_x, 0)).x
        if screen_y is not None:
            height = (GROUND_Y + self.user_rise - screen_y) / old_ppm
            self.user_rise = max(0.0, screen_y - GROUND_Y + height * self.ppm)

    def pan(self, pixels: float, down: float = 0.0) -> None:
        self.user_pan += pixels
        self.user_rise = max(0.0, self.user_rise + down)

    def to_screen(self, point) -> pygame.Vector2:
        return pygame.Vector2(
            (point[0] - self.x) * self.ppm + WIDTH / 2 + self.user_pan,
            GROUND_Y + self.user_rise - point[1] * self.ppm)

    def to_world_x(self, screen_x: float) -> float:
        return (screen_x - WIDTH / 2 - self.user_pan) / self.ppm + self.x
