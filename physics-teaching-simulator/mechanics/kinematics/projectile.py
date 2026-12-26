"""Projectile motion, on level ground, on a slope, or off a cliff."""

import math

import pygame

import config as c
from core.body import Body
from core.integrator import velocity_verlet
from core.scene import Formula, Param, Phase, Scene
from core.terrain import Terrain, roll
from ui import draw
from ui.figure import KICK_CONTACT, KICK_REACH, Figure
from ui.text import text

BOUNCE = 0.55     # share of speed into the ground kept at each later bounce
GRIP = 0.75       # share of speed along the ground kept at each bounce

BALL = 0.15  # drawn radius; the physics treats the ball as a point


class ProjectileScene(Scene):
    title = "Angled Projectile"
    recorded = "Results recorded at the first landing."
    parameters = [
        Param("v0", "Launch speed", "m/s", 20, 5, 40, 1),
        Param("angle", "Launch angle", "°", 45, 10, 90, 1),
        Param("g", "Gravity", "m/s²", 9.8, 1.6, 25, 0.1),
    ]
    slope = 0.0  # radians, positive uphill

    def _aim(self):
        """Launch direction in radians above horizontal."""
        return math.radians(self.params["angle"])

    def _build_ground(self):
        """Return (terrain, launch point)."""
        return Terrain([(0, 0), (1, 0)]), pygame.Vector2()

    def reset(self):
        aim = self._aim()
        self.launch = pygame.Vector2(math.cos(aim), math.sin(aim)) * self.params["v0"]
        self.terrain, self.origin = self._build_ground()
        self.ball = Body(pygame.Vector2(self.origin), pygame.Vector2(self.launch))
        self.windup = KICK_CONTACT
        self.time = 0.0
        self.peak = 0.0
        self.landed = False
        self.rolling = False
        self.coast_time = 0.0
        self.bounce_trail = []
        self.trail = [pygame.Vector2(self.origin)]
        self.figure = Figure(-KICK_REACH, self.origin.y)

    # -- theory -------------------------------------------------------------
    @property
    def flight_time(self):
        return 2 * (self.launch.y - self.launch.x * math.tan(self.slope)) / self.params["g"]

    @property
    def range(self):
        """Horizontal distance to the first landing."""
        return self.launch.x * self.flight_time

    @property
    def apex_time(self):
        return max(0.0, min(self.launch.y / self.params["g"], self.flight_time))

    @property
    def max_height(self):
        """Greatest height above the launch point."""
        return self.position_at(self.apex_time).y - self.origin.y

    def position_at(self, t):
        return self.origin + (self.launch.x * t, self.launch.y * t - self.params["g"] * t * t / 2)

    def formulas(self):
        return [
            Formula(r"x = v_0\cos\theta\; t", "distance so far",
                    lambda: f"{self.ball.position.x:.1f} m", live=True),
            Formula(r"v_y = v_0\sin\theta - g t", "vertical velocity",
                    lambda: f"{self.ball.velocity.y:.1f} m/s", live=True),
            Formula(r"h_{max} = \frac{v_0^2\,\sin^2\theta}{2g}", "maximum height",
                    lambda: f"{self.max_height:.1f} m"),
            Formula(r"T = \frac{2 v_0 \sin\theta}{g}", "time of flight",
                    lambda: f"{self.flight_time:.2f} s"),
            Formula(r"R = \frac{v_0^2\,\sin 2\theta}{g}", "total range",
                    lambda: f"{self.range:.1f} m"),
        ]

    # -- simulation ---------------------------------------------------------
    def start(self):
        self.figure.kick()

    def _gravity(self, body):
        body.apply_force(pygame.Vector2(0, -self.params["g"] * body.mass))

    def update(self, dt):
        if self.landed:
            return
        if self.windup > 0:
            self.windup -= dt
            return
        start, velocity = pygame.Vector2(self.ball.position), pygame.Vector2(self.ball.velocity)
        velocity_verlet([self.ball], dt, self._gravity)
        position = self.ball.position
        if position.y <= self.terrain.height(position.x):
            self._touch_down(start, velocity, dt)
        else:
            self.time += dt
        self.peak = max(self.peak, position.y - self.origin.y)
        if self.landed or position.distance_to(self.trail[-1]) > self.launch.length() / 60:
            self.trail.append(pygame.Vector2(position))

    def _touch_down(self, start, velocity, dt):
        """Replace the last step with the exact moment the ball lands."""
        g = self.params["g"]

        def at(t):
            return start + (velocity.x * t, velocity.y * t - g * t * t / 2)

        early, late = 0.0, dt
        for _ in range(40):
            middle = (early + late) / 2
            point = at(middle)
            if point.y > self.terrain.height(point.x):
                early = middle
            else:
                late = middle
        self.time += late
        self.ball.velocity.y = velocity.y - g * late
        point = at(late)
        self.ball.position.update(point.x, self.terrain.height(point.x))
        self.landed = True

    def coast(self, dt):
        """Bounce lower and lower, then roll until the ground lets it rest."""
        super().coast(dt)
        ball, g = self.ball, self.params["g"]
        if not self.bounce_trail:
            self.bounce_trail.append(pygame.Vector2(ball.position))
        if not self.rolling:
            self._bounce()
        if self.rolling:
            if -0.3 < ball.position.x <= 0 and self.roll_speed < 0:
                self.roll_speed *= -0.25  # stopped by the figure's foot
            self.roll_s, self.roll_speed = roll(self.terrain, self.roll_s, self.roll_speed,
                                                g, dt, friction=0.12, drag=0.5)
            ball.position = self.terrain.point(self.roll_s)
            ball.velocity = self.terrain.tangent(ball.position.x) * self.roll_speed
            return
        velocity_verlet([ball], dt, self._gravity)
        ball.position.y = max(self.terrain.height(ball.position.x), ball.position.y)
        if ball.position.distance_to(self.bounce_trail[-1]) > self.launch.length() / 100:
            self.bounce_trail.append(pygame.Vector2(ball.position))

    def _bounce(self):
        ball, x = self.ball, self.ball.position.x
        along = self.terrain.tangent(x)
        normal = pygame.Vector2(-along.y, along.x)
        into = ball.velocity.dot(normal)
        if ball.position.y > self.terrain.height(x) or into >= 0:
            return
        speed, rebound = ball.velocity.dot(along) * GRIP, -into * BOUNCE
        ball.velocity = along * speed + normal * rebound
        if rebound ** 2 / (2 * self.params["g"]) < 0.02:  # too low to see
            self.rolling = True
            self.roll_s, self.roll_speed = self.terrain.s_at(x), speed

    def is_concluded(self):
        return self.landed

    def result(self):
        return (f"Simulated range {self.ball.position.x:.2f} m, theory {self.range:.2f} m.   "
                f"Simulated time {self.time:.2f} s, theory {self.flight_time:.2f} s.")

    # -- presentation -------------------------------------------------------
    def animate(self, dt):
        self.figure.look = self.ball.position + pygame.Vector2(0, BALL)
        if self.landed:
            self.figure.celebrate(self.coast_time)
        elif self.time > 0.15:
            self.figure.set("watch", "curious")
        self.figure.update(dt)

    def bounds(self, phase):
        base = self.origin.y
        if phase is Phase.FORMULAS:
            return -3.0, 5.0, base + 3.0
        if phase is Phase.RUNNING:
            # Look slightly ahead so the ball never outruns the camera.
            ahead = min(self.time + 0.8, self.flight_time) if self.time else 0
            top = self.position_at(min(ahead, self.apex_time)).y - base
            return -2.0, max(4.0, self.position_at(ahead).x + 1), base + max(2.6, top * 1.12 + 0.5)
        x, vx = self.ball.position.x, self.ball.velocity.x if self.landed else 0
        return (min(-2.0, x - 1), max(4.0, self.range + 1, x + vx * 0.6 + 1),
                base + max(2.6, self.max_height * 1.12 + 0.5))

    def draw(self, surface, camera, phase):
        lift = BALL / math.cos(self.slope)  # rests the drawn ball on the slope
        at = lambda p: camera.to_screen((p[0], p[1] + lift))
        self._draw_ground(surface, camera, phase)
        if phase in (Phase.INPUT, Phase.RUNNING):
            steps = 120
            draw.path(surface, c.FAINT, [at(self.position_at(self.flight_time * i / steps))
                                         for i in range(steps + 1)], dashed=True)
        if phase is Phase.INPUT:
            self._draw_aim(surface, at(self.origin))
        ball = at(self.ball.position)
        if self.time > 0:
            end = [] if self.landed else [ball]
            draw.path(surface, c.WHITE, [at(p) for p in self.trail] + end)
        if self.landed:
            if self.bounce_trail:
                draw.path(surface, c.FAINT, [at(p) for p in self.bounce_trail] + [ball])
            mark = camera.to_screen(self.trail[-1])
            draw.line(surface, c.INK, mark, mark + (0, 14), 2)
            # On a slope, write toward the uphill side so the text stays inside it.
            anchor = "midtop" if not self.slope else "topleft" if self.slope > 0 else "topright"
            text(surface, self._landing_label(), mark + (0, 16), 17, c.INK, anchor)
        if 0 < self.apex_time < min(self.time, self.flight_time - 1e-6):
            highest = self.position_at(self.apex_time)
            top = at(highest)
            level = max(self.origin.y, self.terrain.height(highest.x))
            draw.dashes(surface, c.DIM, top, camera.to_screen((highest.x, level)))
            note = " above launch" if self.hilly else ""
            text(surface, f"{self.peak:.1f} m{note}", (top.x, top.y - 6), 17, c.WHITE, "midbottom")
        self.figure.draw(surface, camera)
        draw.disc(surface, c.WHITE, ball, max(4, BALL * camera.ppm))
        if self.time > 0 and not self.rolling:
            k = 90 / self.params["v0"]
            v = self.ball.velocity
            draw.arrow(surface, c.VEC_X, ball, (v.x * k, 0), "vx")
            draw.arrow(surface, c.VEC_Y, ball, (0, -v.y * k), "vy")

    def _landing_label(self):
        return f"{self.trail[-1].x:.1f} m"

    def _draw_ground(self, surface, camera, phase):
        """Level ground is already part of the background."""

    def _draw_aim(self, surface, origin):
        draw.angle(surface, c.ACCENT, origin, 0, self._aim(), 46, "θ")


class SlopeProjectileScene(ProjectileScene):
    title = "Projectile on a Slope"
    hilly = True
    parameters = [
        Param("slope", "Slope gradient (minus is downhill)", "°", 20, -30, 30, 1),
        Param("v0", "Launch speed", "m/s", 14, 5, 25, 1),
        Param("angle", "Launch angle above the slope", "°", 40, 15, 60, 1),
        Param("g", "Gravity", "m/s²", 9.8, 1.6, 25, 0.1),
    ]

    @property
    def slope(self):
        return math.radians(self.params["slope"])

    def _aim(self):
        return self.slope + math.radians(self.params["angle"])

    def _build_ground(self):
        """A ledge, then the slope, then level ground beyond the landing."""
        length = self.range * 1.5 + 4
        rise = length * math.tan(self.slope)
        base = max(0.0, -rise)
        return Terrain([(0, base), (length, base + rise)]), pygame.Vector2(0, base)

    @property
    def slope_range(self):
        return self.range / math.cos(self.slope)

    def formulas(self):
        return [
            Formula(r"m = \tan\alpha", "gradient of the slope", lambda: f"{math.tan(self.slope):.2f}"),
            Formula(r"v_y = v_0\sin(\alpha + \varphi) - g t", "vertical velocity",
                    lambda: f"{self.ball.velocity.y:.1f} m/s", live=True),
            Formula(r"T = \frac{2 v_0 \sin\varphi}{g\,\cos\alpha}", "time of flight",
                    lambda: f"{self.flight_time:.2f} s"),
            Formula(r"R = \frac{2 v_0^2\,\sin\varphi\,\cos(\alpha + \varphi)}{g\,\cos^2\alpha}",
                    "range along the slope", lambda: f"{self.slope_range:.1f} m"),
        ]

    def result(self):
        return (f"Simulated range along the slope {self.ball.position.distance_to(self.origin):.2f} m, "
                f"theory {self.slope_range:.2f} m.   "
                f"Simulated time {self.time:.2f} s, theory {self.flight_time:.2f} s.")

    def _landing_label(self):
        return f"{self.trail[-1].distance_to(self.origin):.1f} m along the slope"

    def _draw_ground(self, surface, camera, phase):
        draw.terrain(surface, camera, self.terrain)
        if phase is Phase.INPUT and self.params["slope"]:
            corner = camera.to_screen(self.origin)
            color = c.DIM if self.slope < 0 else c.INK  # over sky, or inside the hill
            draw.dashes(surface, color, corner, corner + (150, 0))
            draw.angle(surface, color, corner, 0, self.slope, 110, "α")

    def _draw_aim(self, surface, origin):
        draw.angle(surface, c.ACCENT, origin, self.slope, self._aim(), 60, "φ")


class CliffProjectileScene(ProjectileScene):
    title = "Projectile off a Cliff"
    hilly = True
    parameters = [
        Param("h", "Cliff height", "m", 10, 1, 50, 1),
        Param("v0", "Launch speed", "m/s", 10, 2, 30, 1),
        Param("angle", "Launch angle (0 is level)", "°", 0, 0, 80, 1),
        Param("g", "Gravity", "m/s²", 9.8, 1.6, 25, 0.1),
    ]

    def _build_ground(self):
        height = self.params["h"]
        return Terrain([(0, height), (0, 0)]), pygame.Vector2(0, height)

    @property
    def flight_time(self):
        up, g = self.launch.y, self.params["g"]
        return (up + math.sqrt(up * up + 2 * g * self.params["h"])) / g

    @property
    def impact_speed(self):
        return math.sqrt(self.params["v0"] ** 2 + 2 * self.params["g"] * self.params["h"])

    def formulas(self):
        return [
            Formula(r"x = v_0\cos\theta\; t", "distance so far",
                    lambda: f"{self.ball.position.x:.1f} m", live=True),
            Formula(r"y = h + v_{0y} t - \frac{1}{2} g t^2", "height, with v0y = v0 sin θ",
                    lambda: f"{self.ball.position.y:.1f} m", live=True),
            Formula(r"T = \frac{v_{0y} + \sqrt{v_{0y}^2 + 2gh}}{g}", "time of flight",
                    lambda: f"{self.flight_time:.2f} s"),
            Formula(r"R = v_0\cos\theta\; T", "distance from the cliff", lambda: f"{self.range:.1f} m"),
            Formula(r"v_f = \sqrt{v_0^2 + 2gh}", "speed at landing",
                    lambda: f"{self.impact_speed:.1f} m/s"),
        ]

    def result(self):
        return (f"Simulated distance {self.ball.position.x:.2f} m, theory {self.range:.2f} m.   "
                f"Time {self.time:.2f} s, theory {self.flight_time:.2f} s.   "
                f"Landing speed {self.ball.velocity.length():.2f} m/s, theory {self.impact_speed:.2f} m/s.")

    def _draw_ground(self, surface, camera, phase):
        draw.terrain(surface, camera, self.terrain)
        top, foot = camera.to_screen(self.origin) + (-22, 8), camera.to_screen((0, 0)) + (-22, 0)
        draw.line(surface, c.INK_DIM, top, foot)
        for end in (top, foot):
            draw.line(surface, c.INK_DIM, end - (5, 0), end + (5, 0))
        text(surface, f"h = {self.params['h']:g} m", (top + foot) / 2 - (10, 0), 18, c.INK, "midright")

    def _draw_aim(self, surface, origin):
        if self.params["angle"]:
            draw.dashes(surface, c.DIM, origin, origin + (90, 0))
            super()._draw_aim(surface, origin)
