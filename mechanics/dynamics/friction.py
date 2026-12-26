"""A block on a rough slope: friction either holds it or slows it down.

One friction coefficient is used for both holding and sliding. Real surfaces
usually grip slightly better while the block is still.
"""

import math

import pygame

import config as c
from core.scene import Formula, Param, Phase
from mechanics.kinematics.slopes import SlopeScene
from ui import draw

HOLD = 1.5  # seconds to watch a block that does not move


class RoughSlopeScene(SlopeScene):
    title = "Block on a Rough Slope"
    length = 8.0
    lead = 0.5
    size = 0.3
    drag = 0.0
    parameters = [
        Param("slope", "Slope gradient", "°", 30, 5, 60, 1),
        Param("mu", "Friction coefficient (μ)", "", 0.3, 0, 1, 0.05),
        Param("m", "Mass", "kg", 5, 1, 20, 1),
        Param("g", "Gravity", "m/s²", 9.8, 1.6, 25, 0.1),
    ]

    def reset(self):
        super().reset()
        self.figure.x = -0.12
        self.friction = max(0.1, self.params["mu"])  # on the level, afterwards

    # -- theory -------------------------------------------------------------
    @property
    def slides(self):
        return math.tan(self.angle) > self.params["mu"] + 1e-9

    @property
    def weight(self):
        return self.params["m"] * self.params["g"]

    @property
    def pull_force(self):
        """The part of the weight that acts down the slope."""
        return self.weight * math.sin(self.angle)

    @property
    def grip(self):
        """The most friction the surface can supply."""
        return self.params["mu"] * self.weight * math.cos(self.angle)

    @property
    def friction_force(self):
        return min(self.pull_force, self.grip)

    @property
    def acceleration(self):
        return (self.pull_force - self.friction_force) / self.params["m"] if self.slides else 0.0

    @property
    def recorded(self):
        return "Results recorded at the bottom of the slope." if self.slides else \
            "Make the slope steeper or reduce the friction to set it sliding."

    def formulas(self):
        return [
            Formula(r"F = m g\,\sin\alpha", "pull down the slope", lambda: f"{self.pull_force:.1f} N"),
            Formula(r"f_{max} = \mu\, m g\,\cos\alpha", "most friction available",
                    lambda: f"{self.grip:.1f} N"),
            Formula(r"\tan\alpha_c = \mu", "steepest angle that holds",
                    lambda: f"{math.degrees(math.atan(self.params['mu'])):.1f}°"),
            Formula(r"a = g(\sin\alpha - \mu\cos\alpha)", "acceleration, if it slides",
                    lambda: f"{self.acceleration:.2f} m/s²" if self.slides else "0, it holds"),
            Formula(r"v = a t", "speed", lambda: f"{self.speed:.1f} m/s", live=True),
        ]

    # -- simulation ---------------------------------------------------------
    def _pull(self, body):
        if self.slides:
            body.apply_force(pygame.Vector2((self.pull_force - self.friction_force)
                                            / self.params["m"] * body.mass, 0))

    def _check_end(self, travelled, speed, dt):
        if self.slides:
            super()._check_end(travelled, speed, dt)
        else:
            self.done = self.time >= HOLD

    def result(self):
        if self.slides:
            return super().result()
        return (f"The block stays put: the pull is {self.pull_force:.1f} N, "
                f"and friction can resist up to {self.grip:.1f} N.")

    # -- presentation -------------------------------------------------------
    def _react(self):
        if self.slides:
            super()._react()
        else:
            self.figure.set("idle", "shock" if self.coast_time < 1.5 else "curious")

    def _draw_object(self, surface, camera, center, phase):
        s = self.track.position.x
        along = (self.terrain.point(s + self.size) - self.terrain.point(s - self.size)).normalize()
        draw.block(surface, camera, center, along, self.size, "m")
        if self.slides and phase not in (Phase.INPUT, Phase.RUNNING):
            return
        down = pygame.Vector2(math.cos(self.angle), math.sin(self.angle))  # on screen
        away = pygame.Vector2(down.y, -down.x)
        edge, k = self.size * camera.ppm, 110 / self.weight
        draw.arrow(surface, c.VEC_X, center + away * edge,
                   away * self.weight * math.cos(self.angle) * k, "N")
        draw.arrow(surface, c.VEC_Y, center + down * edge, down * self.pull_force * k, "F")
        draw.arrow(surface, c.ACCENT, center - down * edge, -down * self.friction_force * k, "f")
