"""Torque: the figure pulls a rope wound around a wheel on a fixed axle."""

import math

import pygame

import config as c
from core.body import RigidBody
from core.integrator import velocity_verlet
from core.scene import Formula, Param, Phase, Scene
from ui import draw
from ui.figure import Figure
from ui.text import text

DURATION = 4.0
STAND = 2.3  # metres from the figure to the axle


class TorqueScene(Scene):
    title = "Torque on a Wheel"
    recorded = "Results recorded when the rope was released."
    parameters = [
        Param("F", "Pulling force", "N", 20, 5, 60, 1),
        Param("r", "Wheel radius", "m", 0.8, 0.4, 1.2, 0.05),
        Param("m", "Wheel mass", "kg", 30, 10, 100, 1),
    ]

    def reset(self):
        r = self.params["r"]
        self.wheel = RigidBody(pygame.Vector2(0, r + 0.25), mass=self.params["m"], pinned=True,
                               moment_of_inertia=self.params["m"] * r * r / 2)
        self.time = 0.0
        self.coast_time = 0.0
        self.friction = None
        self.figure = Figure(-STAND)
        self._hold_rope()

    @property
    def torque(self):
        return self.params["F"] * self.params["r"]

    @property
    def expected_acceleration(self):
        return self.torque / self.wheel.moment_of_inertia

    def formulas(self):
        return [
            Formula(r"\tau = r F", "torque", lambda: f"{self.torque:.1f} N m"),
            Formula(r"I = \frac{1}{2} m r^2", "moment of inertia",
                    lambda: f"{self.wheel.moment_of_inertia:.2f} kg m²"),
            Formula(r"\alpha = \frac{\tau}{I}", "angular acceleration",
                    lambda: f"{self.expected_acceleration:.2f} rad/s²"),
            Formula(r"\omega = \alpha t", "angular velocity",
                    lambda: f"{self.wheel.angular_velocity:.2f} rad/s", live=True),
            Formula(r"E = \frac{1}{2} I \omega^2", "rotational energy",
                    lambda: f"{self.wheel.moment_of_inertia * self.wheel.angular_velocity ** 2 / 2:.1f} J",
                    live=True),
        ]

    def update(self, dt):
        if self.is_concluded():
            return
        velocity_verlet([self.wheel], dt, lambda w: w.apply_torque(self.torque))
        self.time += dt

    def coast(self, dt):
        """The released wheel spins down through friction in its axle."""
        super().coast(dt)
        wheel = self.wheel
        if self.friction is None:  # sized to stop the wheel in about 7 s
            self.friction = wheel.moment_of_inertia * wheel.angular_velocity / 7
        if wheel.angular_velocity > 0:
            velocity_verlet([wheel], dt, lambda w: w.apply_torque(-self.friction))
            wheel.angular_velocity = max(0.0, wheel.angular_velocity)

    def is_concluded(self):
        return self.time >= DURATION - 1e-9

    def result(self):
        return (f"After {self.time:.1f} s: simulated ω {self.wheel.angular_velocity:.2f} rad/s, "
                f"theory {self.expected_acceleration * self.time:.2f} rad/s.   "
                f"{self.wheel.angle / math.tau:.1f} turns.")

    def _grip(self):
        return pygame.Vector2(-STAND + 0.38, 1.0)

    def _tangent(self):
        """Point where the straight rope meets the top of the wheel."""
        to_grip = self._grip() - self.wheel.position
        spread = math.acos(self.params["r"] / to_grip.length())
        angle = math.atan2(to_grip.y, to_grip.x) - spread
        return self.wheel.position + pygame.Vector2(math.cos(angle), math.sin(angle)) * self.params["r"]

    def _hold_rope(self):
        """Hands travel along the rope with it, one after the other."""
        along = (self._tangent() - self._grip()).normalize()
        pulled = self.wheel.angle * self.params["r"]
        self.figure.hands = [self._grip() - along * (((pulled + shift) % 0.3) - 0.15)
                             for shift in (0.0, 0.15)]

    def animate(self, dt):
        self.figure.look = self.wheel.position
        if self.is_concluded():
            self.figure.hands = None
            self.figure.celebrate(self.coast_time)
        else:
            self.figure.set("pull" if self.time else "idle", "curious")
            self._hold_rope()
        self.figure.update(dt)

    def bounds(self, phase):
        return -4.0, 3.0, 3.0

    def draw(self, surface, camera, phase):
        at, r = camera.to_screen, self.params["r"]
        center = at(self.wheel.position)
        for side in (-0.35, 0.35):
            draw.line(surface, c.DIM, center, at((side, 0)), 3)
        radius = r * camera.ppm
        draw.disc(surface, (38, 38, 43), center, radius)
        draw.ring(surface, c.WHITE, center, radius, 3)
        for i in range(6):
            angle = self.wheel.angle + i * math.tau / 6
            rim = self.wheel.position + pygame.Vector2(math.cos(angle), math.sin(angle)) * r
            draw.line(surface, c.ACCENT if i == 0 else c.DIM, center, at(rim), 3 if i == 0 else 1)
        draw.disc(surface, c.WHITE, center, 6)

        tangent, grip = self._tangent(), self._grip()
        coil = at((-STAND - 0.55, 0.04))
        for i in range(3):
            pygame.draw.ellipse(surface, c.DIM, (coil.x - 26 + i * 4, coil.y - 8 - i * 3, 52, 10), 1)
        drop = 4.9 * self.coast_time ** 2  # once released, the rope falls
        fallen = lambda p: at((p[0], max(0.03, p[1] - drop)))
        tail = grip + (grip - tangent).normalize() * 0.2
        draw.line(surface, c.WHITE, fallen(tangent), fallen(tail), 2)
        draw.path(surface, c.DIM, [fallen(tail), fallen((-STAND - 0.1, 0.45)),
                                   (coil.x + 10, coil.y - 8)])
        self.figure.draw(surface, camera)
        if phase in (Phase.INPUT, Phase.RUNNING):
            draw.dashes(surface, c.VEC_X, center, at(tangent))
            text(surface, "r", (center + at(tangent)) / 2 + (12, 0), 20, c.VEC_X, "center", italic=True)
            pull = at(grip) - at(tangent)
            draw.arrow(surface, c.VEC_Y, at(tangent) - (0, 12),
                       pull.normalize() * (30 + self.params["F"]), "F")
