import pygame
import pytest

import config as c
from core.app import App
from core.scene import Phase
from mechanics.topics import TOPICS
from ui.text import formula_image

SCENES = [scene for _, scenes in TOPICS for scene in scenes]


@pytest.fixture(scope="module")
def app():
    return App()


def key(app, k):
    app.handle_event(pygame.event.Event(pygame.KEYDOWN, key=k))


def click(app, pos):
    app.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=pos))
    app.handle_event(pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=pos))


@pytest.mark.parametrize("scene", SCENES, ids=lambda s: s.__name__)
def test_full_flow(app, scene):
    app.open_scene(scene)
    seen = []
    for _ in range(60 * 30):
        if not seen or seen[-1] is not app.phase:
            seen.append(app.phase)
        if app.phase is Phase.INPUT:
            key(app, pygame.K_SPACE)
        if app.phase is Phase.CONCLUDED:
            break
        app.update(1 / 60)
        app.draw()
    assert seen == [Phase.FORMULAS, Phase.INPUT, Phase.RUNNING, Phase.CONCLUDED] or \
        seen == [Phase.FORMULAS, Phase.INPUT, Phase.CONCLUDED]
    app.draw()
    key(app, pygame.K_r)
    assert app.phase is Phase.RUNNING


@pytest.mark.parametrize("scene", SCENES, ids=lambda s: s.__name__)
@pytest.mark.parametrize("end", ["low", "high"])
def test_sliders_reach_both_ends(app, scene, end):
    app.open_scene(scene)
    app.advance()
    for slider in app.sliders:
        x = slider.rect.left if end == "low" else slider.rect.right
        click(app, (x, slider.rect.centery))
        assert app.scene.params[slider.param.key] == getattr(slider.param, end)
        app.draw()


@pytest.mark.parametrize("v0, angle, g", [(40, 45, 1.6), (40, 90, 1.6), (40, 10, 9.8), (5, 45, 25)])
def test_ball_never_leaves_the_screen(app, v0, angle, g):
    from mechanics.kinematics.projectile import ProjectileScene
    app.open_scene(ProjectileScene)
    app.advance()
    for name, value in (("v0", v0), ("angle", angle), ("g", g)):
        app.scene.set_param(name, value)
    app.advance()
    while app.phase is Phase.RUNNING:
        app.update(1 / 60)
        p = app.camera.to_screen(app.scene.ball.position)
        assert 0 < p.x < c.WIDTH and c.SKY_TOP - 45 < p.y <= c.GROUND_Y
    for _ in range(600):  # and while it bounces afterwards
        app.update(1 / 60)
        p = app.camera.to_screen(app.scene.ball.position)
        assert 0 < p.x < c.WIDTH and c.SKY_TOP - 45 < p.y <= c.GROUND_Y


@pytest.mark.parametrize("scene", SCENES, ids=lambda s: s.__name__)
def test_world_moves_on_but_results_stay_locked(app, scene):
    app.open_scene(scene)
    app.advance()
    app.advance()
    while app.phase is Phase.RUNNING:
        app.update(1 / 60)
    values, result = list(app.locked), app.result
    state = lambda: [(tuple(b.position), getattr(b, "angle", 0)) for b in
                     ([app.scene.wheel] if hasattr(app.scene, "wheel") else
                      [app.scene.ball] if hasattr(app.scene, "ball") else [app.scene.a, app.scene.b])]
    at_end = state()
    app.update(1 / 60)
    app.update(1 / 60)
    assert state() != at_end  # no freeze, even for a moment
    for _ in range(60 * 25):
        app.update(1 / 60)
    app.draw()
    settled = state()
    app.update(1 / 60)
    assert state() == settled
    assert (app.locked, app.result) == (values, result)
    key(app, pygame.K_r)
    assert app.locked is None and app.scene.coast_time == 0


def test_pause_freezes_the_simulation(app):
    app.open_scene(SCENES[0])
    app.advance()
    app.advance()
    for _ in range(60):
        app.update(1 / 60)
    key(app, pygame.K_SPACE)
    before = app.scene.time
    app.update(1 / 60)
    assert app.paused and app.scene.time == before


def test_zoom_keeps_the_point_under_the_mouse(app):
    app.open_scene(SCENES[0])
    x = app.camera.to_world_x(300)
    app.camera.zoom_at(300, 2)
    assert app.camera.to_world_x(300) == pytest.approx(x)


def test_formulas_are_typeset_only_once(app):
    app.open_scene(SCENES[0])
    app.advance()
    app.draw()
    before = formula_image.cache_info().misses
    for _ in range(30):
        app.update(1 / 60)
        app.draw()
    assert formula_image.cache_info().misses == before


def test_hills_can_be_explored_up_close(app):
    from mechanics.kinematics.projectile import SlopeProjectileScene
    app.open_scene(SlopeProjectileScene)
    app.scene.set_param("slope", -30)
    app.camera.snap(app.scene.bounds(Phase.INPUT))
    spot = app.camera.to_screen(app.scene.origin)
    app.camera.zoom_at(spot.x, 4, spot.y)
    assert tuple(app.camera.to_screen(app.scene.origin)) == pytest.approx(tuple(spot), abs=0.01)
    app.draw()
    app.camera.pan(0, -99999)
    assert app.camera.user_rise == 0  # never drops below the ground
