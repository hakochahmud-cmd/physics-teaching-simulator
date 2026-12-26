"""Collision scenarios: ball against ball, and ball against a wall."""

import pygame

import config as c
from core.body import Body
from core.integrator import semi_implicit_euler
from core.scene import Formula, Param, Phase, Scene
from mechanics.systems_rotational.collisions import kinetic_energy, resolve_inelastic
from mechanics.systems_rotational.momentum import total_momentum
from ui import draw
from ui.figure import KICK_CONTACT, KICK_REACH, Figure
from ui.text import text

AFTER = 2.0  # seconds to keep watching after the collision


class CollisionScene(Scene):
    title = "Two-Ball Collision"
    recorded = "Results recorded from the collision."
    parameters = [
        Param("m1", "Mass 1", "kg", 2, 0.5, 10, 0.5),
        Param("v1", "Speed of ball 1", "m/s", 5, 1, 10, 0.5),
        Param("m2", "Mass 2", "kg", 1, 0.5, 10, 0.5),
        Param("e", "Bounciness (e)", "", 1, 0, 1, 0.05),
    ]
    target_x = 5.0
    label = "m1"

    def reset(self):
        self.a = Body(pygame.Vector2(), mass=self.params["m1"])
        self.r1 = self._radius(self.a.mass)
        self._make_target()
        self.windup = KICK_CONTACT
        self.launched = False
        self.result_data = None
        self.since_hit = 0.0
        self.coast_time = 0.0
        self.caught = False
        self.figure = Figure(-KICK_REACH - self.r1 + 0.15)

    @staticmethod
    def _radius(mass):
        return 0.17 * mass ** (1 / 3)

    def _make_target(self):
        self.b = Body(pygame.Vector2(self.target_x, 0), mass=self.params["m2"])
        self.r2 = self._radius(self.b.mass)

    def predicted(self):
        """Final velocities from theory: momentum is shared, e sets the rebound."""
        m1, m2, v1, e = (self.params[k] for k in ("m1", "m2", "v1", "e"))
        return (m1 - e * m2) * v1 / (m1 + m2), (1 + e) * m1 * v1 / (m1 + m2)

    def formulas(self):
        def moving(value):  # before the kick, show the launch state
            return value if self.launched else self.params["m1"] * self.params["v1"]

        def energy():
            return kinetic_energy(self.a, self.b) if self.launched \
                else self.params["m1"] * self.params["v1"] ** 2 / 2

        return [
            Formula(r"p = m_1 v_1 + m_2 v_2", "total momentum",
                    lambda: f"{moving(total_momentum([self.a, self.b]).x):.1f} kg m/s", live=True),
            Formula(r"E_k = \frac{1}{2} m_1 v_1^2 + \frac{1}{2} m_2 v_2^2", "kinetic energy",
                    lambda: f"{energy():.1f} J", live=True),
            Formula(r"v_1' = \frac{(m_1 - e\,m_2)\,v_1}{m_1 + m_2}", "ball 1 afterwards",
                    lambda: f"{self.predicted()[0]:.2f} m/s"),
            Formula(r"v_2' = \frac{(1 + e)\,m_1 v_1}{m_1 + m_2}", "ball 2 afterwards",
                    lambda: f"{self.predicted()[1]:.2f} m/s"),
        ]

    def start(self):
        self.figure.kick()

    def update(self, dt):
        if self.is_concluded():
            return
        if self.windup > 0:
            self.windup -= dt
            return
        if not self.launched:
            self.launched = True
            self.a.velocity = pygame.Vector2(self.params["v1"], 0)
        semi_implicit_euler([self.a, self.b], dt)
        if self.result_data is None:
            overlap = self.a.position.x + self.r1 - (self.b.position.x - self.r2)
            if overlap >= 0:
                self.a.position.x -= overlap
                self.result_data = resolve_inelastic(self.a, self.b, self.params["e"])
        else:
            self.since_hit += dt
            # A ball that rolls all the way back is stopped by the figure.
            self.caught = self.a.velocity.x < 0 and self.a.position.x <= 0

    def coast(self, dt):
        """Balls lose speed gently; the figure's foot stops any that return."""
        super().coast(dt)
        a, b = self.a, self.b
        if a.position.x <= 0 and a.velocity.x < 0:
            a.velocity.x *= -0.25
        for ball in (a, b):
            speed = abs(ball.velocity.x)
            if speed:
                ball.velocity *= max(0.0, speed - (0.8 * speed + 0.3) * dt) / speed
        semi_implicit_euler([a, b], dt)
        overlap = a.position.x + self.r1 - (b.position.x - self.r2)
        if overlap >= 0 and a.velocity.x > b.velocity.x:
            a.position.x -= overlap
            resolve_inelastic(a, b, self.params["e"])

    def is_concluded(self):
        return self.since_hit >= AFTER or self.caught

    def result(self):
        r, (v1, v2) = self.result_data, self.predicted()
        return (f"Simulated v1' {self.a.velocity.x:.2f}, v2' {self.b.velocity.x:.2f} m/s; "
                f"theory {v1:.2f}, {v2:.2f}.   "
                f"Kinetic energy {r.kinetic_energy_before:.1f} → {r.kinetic_energy_after:.1f} J.")

    def animate(self, dt):
        self.figure.look = self.a.position + pygame.Vector2(0, self.r1)
        if self.is_concluded():
            self.figure.celebrate(self.coast_time)
        elif self.result_data and self.a.velocity.x < 0:
            self.figure.set("shock", "shock")
        elif self.launched:
            self.figure.set("watch", "curious")
        self.figure.update(dt)

    def bounds(self, phase):
        if phase is Phase.FORMULAS:
            return -3.0, 5.0, 3.0
        right = max(self.target_x + 2, self.a.position.x + 2, self.b.position.x + 2)
        return -2.5, right, 3.0

    def draw(self, surface, camera, phase):
        self.figure.draw(surface, camera)
        self._draw_target(surface, camera)
        self._draw_ball(surface, camera, self.a, self.r1, self.label, c.VEC_X, phase)

    def _draw_target(self, surface, camera):
        self._draw_ball(surface, camera, self.b, self.r2, "m2", c.VEC_Y, None)

    def _draw_ball(self, surface, camera, body, radius, label, color, phase):
        center = camera.to_screen((body.position.x, radius))
        r = max(4, radius * camera.ppm)
        draw.disc(surface, c.WHITE, center, r)
        if r > 12:
            text(surface, label, center, 18, c.INK, "center", italic=True)
        v = body.velocity.x
        if phase is Phase.INPUT:
            v = self.params["v1"]
        above = center - (0, r + 18)
        if abs(v) > 0.005:
            draw.arrow(surface, color, above, (v * 14, 0))
            text(surface, f"{v:.2f} m/s", above - (0, 10), 18, color, "midbottom")


class WallCollisionScene(CollisionScene):
    title = "Bouncing Off a Wall"
    label = "m"
    parameters = [
        Param("m1", "Mass", "kg", 2, 0.5, 10, 0.5),
        Param("v1", "Speed", "m/s", 5, 1, 10, 0.5),
        Param("e", "Bounciness (e)", "", 1, 0, 1, 0.05),
    ]

    def _make_target(self):
        self.b = Body(pygame.Vector2(self.target_x, 0), fixed=True)
        self.r2 = 0.0

    def predicted(self):
        return -self.params["e"] * self.params["v1"], 0.0

    def formulas(self):
        m, v, e = (self.params[k] for k in ("m1", "v1", "e"))
        now = lambda: self.a.velocity.x if self.launched else v
        return [
            Formula(r"p = m v", "ball's momentum", lambda: f"{m * now():.1f} kg m/s", live=True),
            Formula(r"E_k = \frac{1}{2} m v^2", "kinetic energy",
                    lambda: f"{m * now() ** 2 / 2:.1f} J", live=True),
            Formula(r"v' = -e\,v", "velocity afterwards", lambda: f"{-e * v:.2f} m/s"),
            Formula(r"J = m\,(v' - v)", "impulse from the wall",
                    lambda: f"{-m * v * (1 + e):.1f} N s"),
        ]

    def result(self):
        r = self.result_data
        return (f"Simulated rebound {self.a.velocity.x:.2f} m/s, theory {self.predicted()[0]:.2f}.   "
                f"Kinetic energy {r.kinetic_energy_before:.1f} → {r.kinetic_energy_after:.1f} J.")

    def bounds(self, phase):
        return (-3.0, 5.0, 3.0) if phase is Phase.FORMULAS else (-2.5, self.target_x + 1.5, 3.0)

    def _draw_target(self, surface, camera):
        top = camera.to_screen((self.target_x, 2.4))
        width = max(6, 0.5 * camera.ppm)
        rect = pygame.Rect(round(top.x), round(top.y), round(width), round(c.GROUND_Y - top.y))
        pygame.draw.rect(surface, (45, 45, 50), rect)
        for y in range(rect.top + 14, rect.bottom, 14):
            draw.line(surface, c.FAINT, (rect.left, y), (rect.right, y - 12))
        pygame.draw.rect(surface, c.WHITE, rect, 2)
