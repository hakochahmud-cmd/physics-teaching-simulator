"""Motion along smooth ground: down a slope, and through a valley.

The ball is treated as sliding without friction until the results are
recorded. After that it slows down naturally.
"""

import math

import pygame

import config as c
from core.body import Body
from core.integrator import velocity_verlet
from core.scene import Formula, Param, Phase, Scene
from core.terrain import Terrain, roll
from ui import draw
from ui.figure import KICK_CONTACT, TAP, TAP_REACH, Figure
from ui.text import text

BALL = 0.18


class SurfaceScene(Scene):
    """A ball released from the edge at x = 0, which then follows the ground."""

    hilly = True
    friction, drag = 0.12, 0.5  # only used after the results are recorded
    lead = 0.0                  # starting distance past the edge
    size = BALL                 # from the surface to the middle of the object

    def _build_ground(self) -> Terrain:
        raise NotImplementedError

    def reset(self):
        self.terrain = self._build_ground()
        self.start_s = self.terrain.s_at(0) + self.lead
        self.track = Body(pygame.Vector2(self.start_s, 0))  # x is distance along the ground
        self.ball = Body(self.terrain.point(self.start_s))
        self.windup = KICK_CONTACT
        self.time = 0.0
        self.coast_time = 0.0
        self.done = False
        self.figure = Figure(-TAP_REACH, self.terrain.height(0))

    @property
    def travelled(self):
        return self.track.position.x - self.start_s

    @property
    def speed(self):
        return self.track.velocity.x

    def start(self):
        self.figure.kick(TAP)

    def _pull(self, body):
        body.apply_force(pygame.Vector2(
            -body.mass * self.params["g"] * self.terrain.rise(body.position.x), 0))

    def update(self, dt):
        if self.done:
            return
        if self.windup > 0:
            self.windup -= dt
            return
        before = self.travelled, self.speed
        velocity_verlet([self.track], dt, self._pull)
        self.time += dt
        self._check_end(*before, dt)
        self.ball.position = self.terrain.point(self.track.position.x)

    def _check_end(self, travelled, speed, dt):
        raise NotImplementedError

    def coast(self, dt):
        super().coast(dt)
        s, speed = roll(self.terrain, self.track.position.x, self.speed, self.params["g"], dt,
                        self.friction, self.drag)
        self.track.position.x, self.track.velocity.x = s, speed
        self.ball.position = self.terrain.point(s)

    def is_concluded(self):
        return self.done

    def animate(self, dt):
        self.figure.look = self.ball.position
        if self.done:
            self._react()
        elif self.time > 0.2:
            self.figure.set("watch", "curious")
        self.figure.update(dt)

    def _react(self):
        """What the figure does once the results are in."""
        self.figure.celebrate(self.coast_time)

    def draw(self, surface, camera, phase):
        draw.terrain(surface, camera, self.terrain)
        self._draw_labels(surface, camera, phase)
        self.figure.draw(surface, camera)
        s = self.track.position.x
        center = camera.to_screen(self.terrain.resting_center(s, self.size))
        self._draw_object(surface, camera, center, phase)

    def _draw_object(self, surface, camera, center, phase):
        draw.disc(surface, c.WHITE, center, max(4, BALL * camera.ppm))
        if abs(self.speed) > 0.05:
            along = self.terrain.tangent(self.ball.position.x)
            arrow = pygame.Vector2(along.x, -along.y) * self.speed * 80 / self.top_speed
            draw.arrow(surface, c.VEC_X, center, arrow)
            text(surface, f"{abs(self.speed):.1f} m/s", center - (0, 20 + BALL * camera.ppm),
                 18, c.VEC_X, "midbottom")

    def _draw_labels(self, surface, camera, phase):
        """Angles and lengths marked on the ground."""


def _slope_label(surface, camera, foot, angle, name, side):
    """Mark a slope's angle inside the hill, at its foot. side: -1 left, 1 right."""
    corner = camera.to_screen(foot)
    end = math.pi - angle if side < 0 else angle
    start = math.pi if side < 0 else 0
    draw.angle(surface, c.INK, corner, start, end, 60, "")
    clear = max(70, 28 / math.tan(angle))  # far enough in for the text to fit
    place = corner + (side * clear, -2)
    text(surface, f"{name} = {math.degrees(angle):.0f}°   gradient {math.tan(angle):.2f}", place, 18,
         c.INK, "bottomright" if side < 0 else "bottomleft")


class SlopeScene(SurfaceScene):
    title = "Down a Smooth Slope"
    recorded = "Results recorded at the bottom of the slope."
    parameters = [
        Param("slope", "Slope gradient", "°", 25, 5, 60, 1),
        Param("length", "Slope length", "m", 10, 3, 30, 1),
        Param("g", "Gravity", "m/s²", 9.8, 1.6, 25, 0.1),
    ]

    @property
    def length(self):
        return self.params["length"]

    @property
    def angle(self):
        return math.radians(self.params["slope"])

    def _build_ground(self):
        length = self.length + self.lead
        self.foot = pygame.Vector2(length * math.cos(self.angle), 0)
        return Terrain([(0, length * math.sin(self.angle)), self.foot])

    @property
    def acceleration(self):
        return self.params["g"] * math.sin(self.angle)

    @property
    def expected_time(self):
        return math.sqrt(2 * self.length / self.acceleration)

    @property
    def top_speed(self):
        return math.sqrt(2 * self.acceleration * self.length)

    def formulas(self):
        return [
            Formula(r"a = g\,\sin\alpha", "acceleration", lambda: f"{self.acceleration:.2f} m/s²"),
            Formula(r"v = a t", "speed", lambda: f"{self.speed:.1f} m/s", live=True),
            Formula(r"s = \frac{1}{2} a t^2", "distance down the slope",
                    lambda: f"{self.travelled:.1f} m", live=True),
            Formula(r"t = \sqrt{\frac{2L}{a}}", "time to the bottom",
                    lambda: f"{self.expected_time:.2f} s"),
            Formula(r"v_f = \sqrt{2 a L}", "speed at the bottom", lambda: f"{self.top_speed:.1f} m/s"),
        ]

    def _check_end(self, travelled, speed, dt):
        left = self.length - travelled
        if self.travelled < self.length:
            return
        # Replace the last step with the exact moment of reaching the bottom.
        a = self.acceleration
        hit = (math.sqrt(speed * speed + 2 * a * left) - speed) / a
        self.time += hit - dt
        self.track.velocity.x = speed + a * hit
        self.track.position.x = self.start_s + self.length
        self.done = True

    def result(self):
        return (f"Simulated time {self.time:.2f} s, theory {self.expected_time:.2f} s.   "
                f"Simulated speed {self.speed:.2f} m/s, theory {self.top_speed:.2f} m/s.")

    def bounds(self, phase):
        top = self.terrain.height(0) + 2.6
        return -2.5, max(self.foot.x + 3, self.ball.position.x + self.speed * 0.4 + 1), top

    def _draw_labels(self, surface, camera, phase):
        _slope_label(surface, camera, self.foot, self.angle, "α", -1)


class ValleyScene(SurfaceScene):
    title = "Through a Smooth Valley"
    recorded = "Results recorded at the top of the first climb."
    friction, drag = 0.04, 0.15
    parameters = [
        Param("h", "Starting height", "m", 4, 1, 10, 0.5),
        Param("left", "Left gradient", "°", 30, 10, 60, 1),
        Param("right", "Right gradient", "°", 45, 10, 60, 1),
        Param("g", "Gravity", "m/s²", 9.8, 1.6, 25, 0.1),
    ]

    def reset(self):
        super().reset()
        self.fastest = 0.0

    def _build_ground(self):
        """Two straight slopes joined by an arc whose lowest point is y = 0."""
        h = self.params["h"]
        a, b = math.radians(self.params["left"]), math.radians(self.params["right"])
        bend = math.tan((a + b) / 2)
        radius = 0.35 * h / max(math.sin(a), math.sin(b)) / bend
        # With the slopes meeting at (0, 0), the arc's centre is on their bisector.
        reach = radius / math.cos((a + b) / 2)
        lean = (a - b) / 2
        center = pygame.Vector2(math.sin(lean), math.cos(lean)) * reach
        depth = center.y - radius
        corner = pygame.Vector2((h + depth) / math.tan(a), -depth)
        center += corner
        arc = [center + pygame.Vector2(math.sin(t), -math.cos(t)) * radius
               for t in (-a + (a + b) * i / 60 for i in range(61))]
        rim = h * 1.2 + 0.5
        self.lowest = pygame.Vector2(center.x, 0)
        self.arc_ends = arc[0], arc[-1]
        return Terrain([(0, h), *arc, (corner.x + (rim + depth) / math.tan(b), rim)])

    @property
    def top_speed(self):
        return math.sqrt(2 * self.params["g"] * self.params["h"])

    def formulas(self):
        g = self.params["g"]
        a, b = math.radians(self.params["left"]), math.radians(self.params["right"])
        return [
            Formula(r"a_1 = g\,\sin\alpha", "speeding up, left side", lambda: f"{g * math.sin(a):.2f} m/s²"),
            Formula(r"a_2 = -g\,\sin\beta", "slowing down, right side",
                    lambda: f"{-g * math.sin(b):.2f} m/s²"),
            Formula(r"v = \sqrt{2g(h - y)}", "speed", lambda: f"{abs(self.speed):.1f} m/s", live=True),
            Formula(r"v_{max} = \sqrt{2 g h}", "speed at the lowest point",
                    lambda: f"{self.top_speed:.1f} m/s"),
            Formula(r"y_{max} = \frac{v_{max}^2}{2g} = h", "height reached",
                    lambda: f"{self.params['h']:.1f} m"),
        ]

    def _check_end(self, travelled, speed, dt):
        self.fastest = max(self.fastest, self.speed)
        self.done = self.speed <= 0

    def result(self):
        return (f"Simulated top speed {self.fastest:.2f} m/s, theory {self.top_speed:.2f} m/s.   "
                f"Simulated climb {self.ball.position.y:.2f} m, theory {self.params['h']:.2f} m.")

    def bounds(self, phase):
        rim = self.terrain.points[-2]
        return -2.5, rim.x + 1.5, max(rim.y + 1, self.params["h"] + 2.6)

    def _draw_labels(self, surface, camera, phase):
        h = self.params["h"]
        across = self.terrain.points[-2].x
        draw.dashes(surface, c.DIM, camera.to_screen((0.3, h)), camera.to_screen((across, h)))
        level, low = camera.to_screen((self.lowest.x, h)), camera.to_screen(self.lowest)
        draw.dashes(surface, c.FAINT, level, low)
        text(surface, f"h = {h:g} m", (level + low) / 2 + (8, 0), 18, c.DIM, "midleft")
        for end, side, key, name in ((self.arc_ends[0], -1, "left", "α"),
                                     (self.arc_ends[1], 1, "right", "β")):
            angle = math.radians(self.params[key])
            _slope_label(surface, camera, end, angle, name, side)
