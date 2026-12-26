import math

import pytest
from pygame import Vector2 as V

from core.body import Body, RigidBody
from core.integrator import semi_implicit_euler, velocity_verlet
from mechanics.dynamics.friction import RoughSlopeScene
from mechanics.kinematics.projectile import (
    CliffProjectileScene, ProjectileScene, SlopeProjectileScene)
from mechanics.kinematics.slopes import SlopeScene, ValleyScene
from mechanics.oscillations.oscillators import PendulumScene, SpringScene
from mechanics.systems_rotational.collision_scenes import CollisionScene, WallCollisionScene
from mechanics.systems_rotational.collisions import (
    resolve_elastic_1d, resolve_inelastic, resolve_perfectly_inelastic)
from mechanics.systems_rotational.torque_scene import TorqueScene

DT = 1 / 240


def finish(scene, limit=60):
    scene.start()
    for _ in range(int(limit / DT)):
        if scene.is_concluded():
            return scene
        scene.update(DT)
    pytest.fail("scenario never concluded")


def test_free_fall_is_exact_with_verlet():
    body = Body(V(0, 0), mass=3)
    for _ in range(240):
        velocity_verlet([body], DT, lambda b: b.apply_force(V(0, -9.8 * b.mass)))
    assert body.position.y == pytest.approx(-4.9)
    assert body.velocity.y == pytest.approx(-9.8)


def test_pendulum_period():
    """Release a small swing and time it, rather than checking the formula."""
    g, length = 9.8, 1.0
    bob = RigidBody(V(0, 0), angle=0.05, moment_of_inertia=length ** 2, pinned=True)
    crossings, t = [], 0.0
    while len(crossings) < 3:
        before = bob.angle
        velocity_verlet([bob], 1e-3, lambda b: b.apply_torque(-g * length * math.sin(b.angle)))
        t += 1e-3
        if before * bob.angle < 0:
            crossings.append(t)
    assert crossings[2] - crossings[0] == pytest.approx(math.tau * math.sqrt(length / g), rel=0.003)


def test_fixed_and_massless_bodies_do_not_accelerate():
    fixed, massless = Body(V(5, 5), fixed=True), Body(V(0, 0), mass=0)
    for body in (fixed, massless):
        body.apply_force(V(10, 10))
        semi_implicit_euler([body], 0.1)
        assert body.velocity == V(0, 0)


@pytest.mark.parametrize("step", ["euler", "verlet"])
def test_torque_spins_a_body(step):
    wheel = RigidBody(V(0, 0), moment_of_inertia=2.0, pinned=True)
    for _ in range(240):
        if step == "euler":
            wheel.apply_torque(4)
            semi_implicit_euler([wheel], DT)
        else:
            velocity_verlet([wheel], DT, lambda w: w.apply_torque(4))
    assert wheel.angular_velocity == pytest.approx(2)
    assert wheel.angle == pytest.approx(1, rel=0.01)
    assert wheel.position == V(0, 0)


def test_elastic_collision_conserves_momentum_and_energy():
    a, b = Body(V(0, 0), V(3, 0), 2), Body(V(1, 0), V(-1, 0), 1)
    r = resolve_elastic_1d(a, b)
    assert r.momentum_after.x == pytest.approx(r.momentum_before.x)
    assert r.kinetic_energy_after == pytest.approx(r.kinetic_energy_before)


def test_perfectly_inelastic_bodies_move_together():
    a, b = Body(V(0, 0), V(3, 0), 2), Body(V(1, 0), V(0, 0), 1)
    resolve_perfectly_inelastic(a, b)
    assert a.velocity.x == pytest.approx(2) and b.velocity.x == pytest.approx(2)


@pytest.mark.parametrize("e, expected", [(1, -3), (0.5, -1.5), (0, 0)])
@pytest.mark.parametrize("ball_first", [True, False])
def test_ball_rebounds_from_a_fixed_wall(e, expected, ball_first):
    ball, wall = Body(V(0, 0), V(3, 0), 2), Body(V(1, 0), fixed=True)
    resolve_inelastic(*((ball, wall) if ball_first else (wall, ball)), e)
    assert ball.velocity.x == pytest.approx(expected)
    assert wall.velocity == V(0, 0)


@pytest.mark.parametrize("v0", [5, 20, 40])
@pytest.mark.parametrize("angle", [10, 45, 90])
@pytest.mark.parametrize("g", [1.6, 9.8, 25])
def test_projectile_matches_theory(v0, angle, g):
    scene = ProjectileScene()
    for key, value in (("v0", v0), ("angle", angle), ("g", g)):
        scene.set_param(key, value)
    finish(scene, 90)
    assert scene.ball.position.x == pytest.approx(scene.range, abs=0.01)
    assert scene.time == pytest.approx(scene.flight_time, abs=0.001)
    assert scene.ball.velocity.y == pytest.approx(-scene.launch.y, abs=0.001)
    assert scene.peak == pytest.approx(scene.max_height, abs=0.01)


def test_range_stays_put_while_distance_grows():
    scene = ProjectileScene()
    values = lambda: {f.caption: f.value() for f in scene.formulas()}
    start = values()
    scene.start()
    for _ in range(360):
        scene.update(DT)
    middle = values()
    assert middle["total range"] == start["total range"] == "40.8 m"
    assert start["distance so far"] == "0.0 m" != middle["distance so far"] != "40.8 m"


@pytest.mark.parametrize("cls", [CollisionScene, WallCollisionScene])
@pytest.mark.parametrize("e", [0, 0.5, 1])
@pytest.mark.parametrize("m1", [0.5, 10])
def test_collision_scenes_match_theory(cls, e, m1):
    scene = cls()
    scene.set_param("e", e)
    scene.set_param("m1", m1)
    finish(scene)
    assert (scene.a.velocity.x, scene.b.velocity.x) == pytest.approx(scene.predicted())


def test_torque_scene_matches_theory():
    scene = finish(TorqueScene())
    alpha = scene.expected_acceleration
    assert scene.wheel.angular_velocity == pytest.approx(alpha * scene.time)
    assert scene.wheel.angle == pytest.approx(alpha * scene.time ** 2 / 2)


def configured(cls, **values):
    scene = cls()
    for name, value in values.items():
        scene.set_param(name, value)
    return scene


@pytest.mark.parametrize("slope", [-30, -10, 0, 15, 30])
@pytest.mark.parametrize("angle", [15, 40, 60])
@pytest.mark.parametrize("v0, g", [(5, 25), (25, 9.8)])
def test_slope_projectile_matches_textbook_formula(slope, angle, v0, g):
    scene = finish(configured(SlopeProjectileScene, slope=slope, angle=angle, v0=v0, g=g))
    a, p = math.radians(slope), math.radians(angle)
    expected = 2 * v0 ** 2 * math.sin(p) * math.cos(a + p) / (g * math.cos(a) ** 2)
    assert scene.ball.position.distance_to(scene.origin) == pytest.approx(expected, abs=0.01)
    assert scene.slope_range == pytest.approx(expected, abs=1e-6)
    assert scene.time == pytest.approx(2 * v0 * math.sin(p) / (g * math.cos(a)), abs=0.001)


@pytest.mark.parametrize("slope", [5, 25, 60])
@pytest.mark.parametrize("length", [3, 30])
def test_slope_matches_theory(slope, length):
    scene = finish(configured(SlopeScene, slope=slope, length=length))
    a = 9.8 * math.sin(math.radians(slope))
    assert scene.time == pytest.approx(math.sqrt(2 * length / a), abs=0.001)
    assert scene.speed == pytest.approx(math.sqrt(2 * a * length), abs=0.001)


@pytest.mark.parametrize("left, right", [(10, 10), (10, 60), (60, 10), (30, 45), (60, 60)])
@pytest.mark.parametrize("h", [1, 10])
def test_valley_ball_climbs_back_to_its_starting_height(left, right, h):
    scene = configured(ValleyScene, left=left, right=right, h=h)
    ground = scene.terrain
    assert min(p.y for p in ground.points) == pytest.approx(0, abs=0.01)
    assert ground.rise(ground.s_at(0) + 0.01) == pytest.approx(-math.sin(math.radians(left)))
    assert ground.rise(ground._s[-2] - 0.01) == pytest.approx(math.sin(math.radians(right)))
    finish(scene)
    assert scene.fastest == pytest.approx(math.sqrt(2 * 9.8 * h), rel=0.005)
    assert scene.ball.position.y == pytest.approx(h, rel=0.01)
    assert scene.ball.position.x > scene.lowest.x


def test_ball_rolls_back_down_an_uphill_slope():
    scene = finish(configured(SlopeProjectileScene, slope=30))
    landing = scene.ball.position.x
    for _ in range(240 * 25):
        scene.coast(DT)
    assert scene.ball.position.x < landing / 2
    assert scene.roll_speed == 0


@pytest.mark.parametrize("h", [1, 10, 50])
@pytest.mark.parametrize("angle", [0, 45, 80])
@pytest.mark.parametrize("v0", [2, 30])
def test_cliff_projectile_matches_theory(h, angle, v0):
    scene = finish(configured(CliffProjectileScene, h=h, angle=angle, v0=v0))
    vx, vy = v0 * math.cos(math.radians(angle)), v0 * math.sin(math.radians(angle))
    flight = (vy + math.sqrt(vy ** 2 + 2 * 9.8 * h)) / 9.8
    assert scene.time == pytest.approx(flight, abs=0.001)
    assert scene.ball.position.x == pytest.approx(vx * flight, abs=0.01)
    assert scene.ball.position.y == 0
    assert scene.ball.velocity.length() == pytest.approx(math.sqrt(v0 ** 2 + 2 * 9.8 * h), abs=0.01)
    for _ in range(240 * 5):  # later bounces stay on the lower ground, and get lower
        scene.coast(DT)
        assert scene.ball.position.x > 0 and scene.ball.position.y < h + scene.max_height


@pytest.mark.parametrize("slope, mu", [(5, 0), (30, 0.3), (45, 0.9), (60, 1.0), (60, 0)])
@pytest.mark.parametrize("m", [1, 20])
def test_block_slides_as_theory_says(slope, mu, m):
    scene = finish(configured(RoughSlopeScene, slope=slope, mu=mu, m=m))
    angle = math.radians(slope)
    a = 9.8 * (math.sin(angle) - mu * math.cos(angle))
    assert scene.time == pytest.approx(math.sqrt(2 * scene.length / a), abs=0.001)
    assert scene.speed == pytest.approx(math.sqrt(2 * a * scene.length), abs=0.001)


@pytest.mark.parametrize("slope, mu", [(5, 0.1), (20, 0.4), (40, 1.0)])
def test_enough_friction_holds_the_block(slope, mu):
    scene = finish(configured(RoughSlopeScene, slope=slope, mu=mu))
    assert scene.travelled == 0 and scene.speed == 0
    assert scene.friction_force == pytest.approx(5 * 9.8 * math.sin(math.radians(slope)))
    assert "stays" in scene.result()
    for _ in range(480):
        scene.coast(DT)
    assert scene.travelled == 0


@pytest.mark.parametrize("length", [0.5, 3])
@pytest.mark.parametrize("swing", [5, 30, 60])
@pytest.mark.parametrize("g", [1.6, 9.8])
def test_pendulum_scene_matches_exact_period(length, swing, g):
    scene = finish(configured(PendulumScene, L=length, swing=swing, g=g))
    a, b = 1.0, math.cos(math.radians(swing) / 2)  # exact period, by averaging
    for _ in range(8):
        a, b = (a + b) / 2, math.sqrt(a * b)
    exact = math.tau * math.sqrt(length / g) / a
    assert scene.period == pytest.approx(exact, rel=0.001)
    assert scene.expected_period == pytest.approx(exact, rel=0.001)
    assert scene.fastest == pytest.approx(scene.top_speed, rel=0.001)


@pytest.mark.parametrize("k", [5, 200])
@pytest.mark.parametrize("m", [0.5, 10])
@pytest.mark.parametrize("A", [0.2, 1.5])
def test_spring_matches_theory(k, m, A):
    scene = finish(configured(SpringScene, k=k, m=m, A=A))
    assert scene.period == pytest.approx(math.tau * math.sqrt(m / k), rel=0.002)
    assert scene.fastest == pytest.approx(A * math.sqrt(k / m), rel=0.002)
