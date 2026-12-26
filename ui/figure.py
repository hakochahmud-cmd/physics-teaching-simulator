"""The stick figure: an original character, posed by joint angles.

Limb angles are measured from straight down, positive toward the way the
figure faces. Poses blend by angle, so limbs keep their length.
"""

import math

import pygame

import config as c

HEAD, TORSO, ARM, LEG = 0.19, 0.50, 0.26, 0.36  # metres; limbs have two segments

IDLE = dict(lean=0.02, head=0, sh1=0.2, el1=0.2, sh2=-0.2, el2=0.15,
            hip1=0.13, kn1=-0.04, hip2=-0.14, kn2=-0.04, lift=0, stretch=1)


def pose(**changes):
    return {**IDLE, **changes}


POSES = {
    "idle": IDLE,
    "watch": pose(lean=-0.08, head=-0.15, sh1=1.75, el1=1.75, sh2=-0.35, el2=0.9),
    "cheer": pose(sh1=1.95, el1=0.55, sh2=-1.95, el2=-0.55, hip1=0.35, hip2=-0.35),
    "shock": pose(lean=-0.3, head=-0.1, sh1=1.7, el1=0.5, sh2=1.3, el2=0.6,
                  hip1=0.45, kn1=-0.2, hip2=-0.25, kn2=-0.35),
    "pull": pose(lean=-0.38, hip1=0.62, kn1=-0.25, hip2=-0.05, kn2=-0.65),
}

KICK_CONTACT = 0.5  # seconds into the kick when the foot meets the ball
KICK_REACH = 0.52   # metres from the hips to the centre of the ball
TAP_REACH = 0.42    # as above, for the gentle tap
KICK = [
    (0.00, IDLE),
    (0.32, pose(lean=0.2, sh1=0.9, el1=0.5, sh2=-0.9, hip1=-0.95, kn1=-1.1,
                hip2=0.12, kn2=-0.25, stretch=0.94)),
    (KICK_CONTACT, pose(lean=-0.1, sh1=-0.3, sh2=0.5, hip1=0.48, kn1=0, hip2=-0.1)),
    (0.68, pose(lean=-0.35, sh1=-0.8, sh2=1.0, hip1=1.35, kn1=-0.1, hip2=-0.12,
                lift=0.05, stretch=1.06)),
    (1.05, IDLE),
]

TAP = [  # a gentle nudge with the foot
    (0.00, IDLE),
    (0.28, pose(lean=0.05, hip1=-0.25, kn1=-0.5, sh1=0.4, sh2=-0.4)),
    (KICK_CONTACT, pose(lean=-0.04, hip1=0.36, kn1=0, sh2=0.1)),
    (0.85, IDLE),
]


def _blend(a, b, k):
    return {key: a[key] + (b[key] - a[key]) * k for key in a}


def _bend(start, target, length, side):
    """Elbow and hand positions for an arm reaching toward target."""
    offset = target - start
    distance = max(0.01, min(offset.length(), 2 * length * 0.999))
    unit = offset.normalize() if offset.length() > 0.001 else pygame.Vector2(1, 0)
    height = math.sqrt(length ** 2 - (distance / 2) ** 2)
    elbow = start + unit * distance / 2 + pygame.Vector2(-unit.y, unit.x) * height * side
    return elbow, start + unit * distance


class Figure:
    def __init__(self, x, y=0.0, facing=1):
        self.x, self.y = x, y    # y is the height of the ground underfoot
        self.facing = facing
        self.pose = dict(IDLE)
        self.mood = "calm"       # calm, curious, shock or happy
        self.look = None         # world point the eyes follow
        self.hands = None        # two world points for the hands to hold
        self.time = 0.0
        self._name = "idle"
        self._clip_time = None

    def set(self, name, mood="calm"):
        self._name, self.mood = name, mood

    def celebrate(self, elapsed):
        """Cheer for a moment, then relax and keep watching."""
        self.set("cheer" if elapsed < 2.2 else "idle", "happy")

    def kick(self, clip=KICK):
        self._clip = clip
        self._clip_time = 0.0
        self.mood = "curious"

    def update(self, dt):
        self.time += dt
        if self._clip_time is not None:
            self._clip_time += dt
            for (t0, a), (t1, b) in zip(self._clip, self._clip[1:]):
                if self._clip_time <= t1:
                    k = (self._clip_time - t0) / (t1 - t0)
                    self.pose = _blend(a, b, k * k * (3 - 2 * k))
                    return
            self._clip_time = None
        target = dict(POSES[self._name])
        target["stretch"] += 0.012 * math.sin(self.time * 2.4)  # breathing
        if self._name == "cheer":
            hop = abs(math.sin(self.time * 6))
            target["lift"] = 0.22 * hop
            target["stretch"] = 0.93 + 0.13 * hop
        self.pose = _blend(self.pose, target, 1 - math.exp(-12 * dt))

    def joints(self):
        """World positions of every joint."""
        p, V = self.pose, pygame.Vector2

        def swing(start, angle, length):
            return start + V(math.sin(angle) * self.facing, -math.cos(angle)) * length

        depth = max(math.cos(p[f"hip{i}"]) + math.cos(p[f"hip{i}"] + p[f"kn{i}"]) for i in (1, 2))
        hip = V(self.x, self.y + depth * LEG * p["stretch"] + p["lift"])
        neck = swing(hip, math.pi - p["lean"], TORSO * p["stretch"])
        head = swing(neck, math.pi - p["lean"] - p["head"], HEAD * 1.05)
        shoulder = neck.lerp(hip, 0.12)
        out = {"hip": hip, "neck": neck, "head": head, "shoulder": shoulder}
        for i in (1, 2):
            knee = swing(hip, p[f"hip{i}"], LEG * p["stretch"])
            out[f"leg{i}"] = (hip, knee, swing(knee, p[f"hip{i}"] + p[f"kn{i}"], LEG * p["stretch"]))
            if self.hands:
                elbow, hand = _bend(shoulder, V(self.hands[i - 1]), ARM, -self.facing)
            else:
                elbow = swing(shoulder, p[f"sh{i}"], ARM)
                hand = swing(elbow, p[f"sh{i}"] + p[f"el{i}"], ARM)
            out[f"arm{i}"] = (shoulder, elbow, hand)
        return out

    def draw(self, surface, camera):
        """Draw oversized, then shrink, which gives smooth edges at any zoom."""
        j = self.joints()
        ppm = camera.ppm
        half = 1.15 * ppm
        box = pygame.Rect(0, 0, max(8, round(2 * half)), max(8, round(2 * half + 0.2 * ppm)))
        box.center = camera.to_screen((self.x, self.y + 1.0))
        if not box.colliderect(surface.get_rect()):
            return
        ss = 3 if ppm < 170 else 1
        canvas = pygame.Surface((box.width * ss, box.height * ss), pygame.SRCALPHA)
        # Transparent outline colour, so shrinking does not darken the edges.
        canvas.fill((*c.FIGURE_OUTLINE, 0))

        def at(point):
            return (camera.to_screen(point) - box.topleft) * ss

        limbs = [j["arm2"], j["leg2"], (j["hip"], j["neck"]), j["leg1"], j["arm1"]]
        outline = max(1.0, 0.024 * ppm) * ss
        thick = max(1.0, 0.075 * ppm) * ss
        head, radius = at(j["head"]), HEAD * ppm * ss
        for color, extra in ((c.FIGURE_OUTLINE, outline), (c.FIGURE_BODY, 0)):
            width = thick + 2 * extra
            for limb in limbs:
                points = [at(p) for p in limb]
                for a, b in zip(points, points[1:]):
                    self._stroke(canvas, color, a, b, width)
            pygame.draw.circle(canvas, color, head, radius + extra)
        if ppm > 14:
            self._face(canvas, head, radius, at)
        if ss > 1:
            canvas = pygame.transform.smoothscale(canvas, box.size)
        surface.blit(canvas, box)

    @staticmethod
    def _stroke(canvas, color, a, b, width):
        pygame.draw.circle(canvas, color, a, width / 2)
        pygame.draw.circle(canvas, color, b, width / 2)
        offset = b - a
        if offset.length() > 0.1:
            side = pygame.Vector2(-offset.y, offset.x).normalize() * width / 2
            pygame.draw.polygon(canvas, color, [a + side, b + side, b - side, a - side])

    def _face(self, canvas, head, r, at):
        V = pygame.Vector2
        gaze = V(self.facing, 0)
        if self.look is not None:
            offset = at(self.look) - head
            if offset.length() > 1:
                gaze = offset.normalize()
        center = head + V(gaze.x * 0.3, gaze.y * 0.22) * r
        blink = self.time % 3.7 < 0.12 and self.mood != "shock"
        size = r * (0.17 if self.mood == "shock" else 0.13)
        for side in (-1, 1):
            eye = center + V(side * 0.3, -0.12) * r
            if blink:
                pygame.draw.line(canvas, c.FIGURE_FACE, eye - V(size, 0), eye + V(size, 0),
                                 max(1, round(r * 0.07)))
            else:
                pygame.draw.circle(canvas, c.FIGURE_FACE, eye, size)
        mouth = center + V(0, 0.36) * r
        width = max(1, round(r * 0.09))
        if self.mood == "shock":
            pygame.draw.circle(canvas, c.FIGURE_FACE, mouth, r * 0.15, width)
        elif self.mood == "happy":
            points = [mouth + V(t * 0.32, 0.12 - 0.2 * t * t) * r
                      for t in (-1, -0.6, -0.2, 0.2, 0.6, 1)]
            pygame.draw.lines(canvas, c.FIGURE_FACE, False, points, width)
        else:
            tilt = 0.06 if self.mood == "curious" else 0
            pygame.draw.line(canvas, c.FIGURE_FACE, mouth + V(-0.15, tilt) * r,
                             mouth + V(0.15, -tilt) * r, width)
