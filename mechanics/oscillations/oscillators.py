"""Things that swing back and forth: a pendulum, and a mass on a spring."""

import math

import pygame

import config as c
from core.body import Body
from core.integrator import velocity_verlet
from core.scene import Formula, Param, Phase, Scene
from ui import draw
from ui.figure import Figure
from ui.text import text

HOLD = 0.6  # seconds the figure holds on before letting go


class OscillatorScene(Scene):
    """One moving quantity q, an angle or a distance, released from rest.

    The period is timed between the first and third passes through the middle.
    """

    recorded = "Results recorded after one full swing, timed through the middle."

    def _acceleration(self, q):
        raise NotImplementedError

    def _place(self, q) -> pygame.Vector2:
        """World position of the moving object."""
        raise NotImplementedError

    def _begin(self, start, natural_rate):
        """Finish reset(). natural_rate is the small-swing rate in rad/s."""
        self.natural_rate = natural_rate
        self.amplitude = abs(start)
        self.track = Body(pygame.Vector2(start, 0))
        self.ball = Body(self._place(start))
        self.hold = HOLD
        self.time = 0.0
        self.coast_time = 0.0
        self.fastest = 0.0
        self.crossings = []

    @property
    def q(self):
        return self.track.position.x

    @property
    def rate(self):
        return self.track.velocity.x

    @property
    def period(self):
        return self.crossings[2] - self.crossings[0]

    def update(self, dt):
        if self.is_concluded():
            return
        if self.hold > 0:
            self.hold -= dt
            return
        before = self.q
        velocity_verlet([self.track], dt, lambda b: b.apply_force(
            pygame.Vector2(self._acceleration(b.position.x) * b.mass, 0)))
        if before * self.q < 0:
            self.crossings.append(self.time + dt * before / (before - self.q))
        self.time += dt
        self.fastest = max(self.fastest, abs(self.rate) * self.speed_factor)
        self.ball.position = self._place(self.q)

    speed_factor = 1.0  # turns the rate of q into metres per second

    def is_concluded(self):
        return len(self.crossings) >= 3

    def coast(self, dt):
        """Friction and air resistance slowly bring it to rest."""
        super().coast(dt)
        rate = self.rate + self._acceleration(self.q) * dt
        loss = (0.02 * self.amplitude * self.natural_rate ** 2 + 0.3 * abs(rate)) * dt
        rate = 0.0 if abs(rate) <= loss else rate - math.copysign(loss, rate)
        self.track.velocity.x = rate
        self.track.position.x += rate * dt
        self.ball.position = self._place(self.q)

    def _hands(self):
        """Where the figure grips before letting go."""
        return [self.ball.position, self.ball.position]

    def animate(self, dt):
        self.figure.look = self.ball.position
        holding = self.hold > 0
        self.figure.hands = self._hands() if holding else None
        if self.is_concluded():
            self.figure.celebrate(self.coast_time)
        else:
            self.figure.set("idle" if holding or self.time < 0.2 else "watch", "curious")
        self.figure.update(dt)


class PendulumScene(OscillatorScene):
    title = "Simple Pendulum"
    hilly = True
    parameters = [
        Param("L", "String length", "m", 1.5, 0.5, 3, 0.1),
        Param("swing", "Starting angle", "°", 30, 5, 60, 1),
        Param("g", "Gravity", "m/s²", 9.8, 1.6, 25, 0.1),
    ]

    def reset(self):
        self.pivot = pygame.Vector2(0, self.params["L"] + 0.8)
        self._begin(-math.radians(self.params["swing"]), math.sqrt(self.params["g"] / self.params["L"]))
        self.speed_factor = self.params["L"]
        start = self.ball.position
        self.step = max(0.0, start.y - 1.1)  # a box to stand on, for high starts
        self.figure = Figure(start.x - 0.5, self.step)

    def _acceleration(self, q):
        return -self.params["g"] / self.params["L"] * math.sin(q)

    def _place(self, q):
        return self.pivot + pygame.Vector2(math.sin(q), -math.cos(q)) * self.params["L"]

    @property
    def simple_period(self):
        return math.tau / self.natural_rate

    @property
    def expected_period(self):
        a = self.amplitude
        return self.simple_period * (1 + a ** 2 / 16 + 11 * a ** 4 / 3072)

    @property
    def top_speed(self):
        return math.sqrt(2 * self.params["g"] * self.params["L"] * (1 - math.cos(self.amplitude)))

    def formulas(self):
        return [
            Formula(r"T_0 = 2\pi\sqrt{\frac{L}{g}}", "period for small swings",
                    lambda: f"{self.simple_period:.3f} s"),
            Formula(r"T \approx T_0(1 + \frac{\theta_0^2}{16} + \frac{11\theta_0^4}{3072})",
                    "period for this swing (radians)", lambda: f"{self.expected_period:.3f} s"),
            Formula(r"v_{max} = \sqrt{2gL(1 - \cos\theta_0)}", "speed at the bottom",
                    lambda: f"{self.top_speed:.2f} m/s"),
            Formula(r"v = \sqrt{2gL(\cos\theta - \cos\theta_0)}", "speed now",
                    lambda: f"{abs(self.rate) * self.params['L']:.2f} m/s", live=True),
        ]

    def result(self):
        return (f"Simulated period {self.period:.3f} s, theory {self.expected_period:.3f} s "
                f"(small-swing rule {self.simple_period:.3f} s).   "
                f"Top speed {self.fastest:.2f} m/s, theory {self.top_speed:.2f} m/s.")

    def bounds(self, phase):
        reach = self.params["L"] * math.sin(self.amplitude)
        return -reach - 1.8, reach + 1.8, max(self.pivot.y + 0.5, self.step + 2.1)

    def draw(self, surface, camera, phase):
        at = camera.to_screen
        pivot, bob = at(self.pivot), at(self.ball.position)
        for side in (-1, 1):
            draw.line(surface, c.FAINT, pivot, at((side * self.pivot.y * 0.22, 0)), 3)
        if self.step:
            corner = at((self.figure.x - 0.4, self.step))
            box = pygame.Rect(corner.x, corner.y, 0.75 * camera.ppm, self.step * camera.ppm + 1)
            pygame.draw.rect(surface, (45, 45, 50), box)
            pygame.draw.rect(surface, c.DIM, box, 2)
        a = self.amplitude
        draw.path(surface, c.FAINT, [at(self._place(-a + 2 * a * i / 60)) for i in range(61)], dashed=True)
        draw.dashes(surface, c.DIM, pivot, at((0, self.pivot.y - self.params["L"])))
        self.figure.draw(surface, camera)
        draw.line(surface, c.WHITE, pivot, bob, 2)
        if abs(self.q) > 0.03:
            down = -math.pi / 2
            draw.angle(surface, c.ACCENT, pivot, down, down + self.q, 50, "θ" if abs(self.q) > 0.15 else "")
        draw.disc(surface, c.WHITE, pivot, 5)
        draw.disc(surface, c.WHITE, bob, max(5, 0.14 * camera.ppm))
        speed = self.rate * self.params["L"]
        along = pygame.Vector2(math.cos(self.q), -math.sin(self.q))
        draw.arrow(surface, c.VEC_X, bob, along * speed * 90 / self.top_speed, "v")


class SpringScene(OscillatorScene):
    title = "Mass on a Spring"
    REST = 2.6  # distance from the wall to the middle position
    HALF = 0.3
    parameters = [
        Param("k", "Spring stiffness (k)", "N/m", 20, 5, 200, 5),
        Param("m", "Mass", "kg", 2, 0.5, 10, 0.5),
        Param("A", "Pulled out by", "m", 1, 0.2, 1.5, 0.1),
    ]

    def reset(self):
        self._begin(self.params["A"], math.sqrt(self.params["k"] / self.params["m"]))
        self.figure = Figure(self.params["A"] + self.HALF + 0.42, facing=-1)

    def _acceleration(self, q):
        return -self.params["k"] / self.params["m"] * q

    def _place(self, q):
        return pygame.Vector2(q, self.HALF)

    def _hands(self):
        grip = self.ball.position + pygame.Vector2(self.HALF, self.HALF)
        return [grip, grip]

    @property
    def expected_period(self):
        return math.tau / self.natural_rate

    @property
    def top_speed(self):
        return self.amplitude * self.natural_rate

    def formulas(self):
        k = self.params["k"]
        return [
            Formula(r"T = 2\pi\sqrt{\frac{m}{k}}", "period", lambda: f"{self.expected_period:.3f} s"),
            Formula(r"v_{max} = A\sqrt{\frac{k}{m}}", "speed through the middle",
                    lambda: f"{self.top_speed:.2f} m/s"),
            Formula(r"E = \frac{1}{2} k A^2", "energy stored at the start",
                    lambda: f"{k * self.amplitude ** 2 / 2:.1f} J"),
            Formula(r"x = A\,\cos(\sqrt{k/m}\;t)", "distance from the middle",
                    lambda: f"{self.q:.2f} m", live=True),
            Formula(r"F = -k x", "force from the spring", lambda: f"{-k * self.q:.1f} N", live=True),
        ]

    def result(self):
        return (f"Simulated period {self.period:.3f} s, theory {self.expected_period:.3f} s.   "
                f"Top speed {self.fastest:.2f} m/s, theory {self.top_speed:.2f} m/s.")

    def bounds(self, phase):
        return -self.REST - 0.8, self.params["A"] + 2.0, 2.8

    def draw(self, surface, camera, phase):
        at = camera.to_screen
        wall = at((-self.REST, 1.3))
        width = 0.35 * camera.ppm
        box = pygame.Rect(wall.x - width, wall.y, width, c.GROUND_Y - wall.y)
        pygame.draw.rect(surface, (45, 45, 50), box)
        pygame.draw.rect(surface, c.WHITE, box, 2)
        draw.dashes(surface, c.DIM, at((0, 1.3)), at((0, 0)))
        text(surface, "x = 0", at((0, 1.35)), 17, c.DIM, "midbottom")

        left, right, coils = -self.REST, self.q - self.HALF, 22
        points = [at((left, self.HALF)), at((left + 0.15, self.HALF))]
        for i in range(coils):
            x = left + 0.15 + (right - left - 0.3) * (i + 0.5) / coils
            points.append(at((x, self.HALF + (0.14 if i % 2 else -0.14))))
        points += [at((right - 0.15, self.HALF)), at((right, self.HALF))]
        for a, b in zip(points, points[1:]):
            draw.line(surface, c.WHITE, a, b, 2)

        self.figure.draw(surface, camera)
        block = at(self.ball.position)
        draw.block(surface, camera, block, (1, 0), self.HALF, "m")
        above = block - (0, self.HALF * camera.ppm + 16)
        draw.arrow(surface, c.VEC_Y, above, (-self.q / self.amplitude * 90, 0), "F")
        draw.arrow(surface, c.VEC_X, above - (0, 26), (self.rate / self.top_speed * 90, 0), "v")
