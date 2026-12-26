"""Linear momentum and impulse."""

import pygame

from core.body import Body


def momentum(body: Body) -> pygame.Vector2:
    return body.velocity * body.mass


def total_momentum(bodies) -> pygame.Vector2:
    return sum((momentum(b) for b in bodies), pygame.Vector2())


def impulse(force: pygame.Vector2, dt: float) -> pygame.Vector2:
    """Change in momentum from a force that is constant over dt."""
    return force * dt


def apply_impulse(body: Body, j: pygame.Vector2) -> None:
    """Change a body's velocity instantly, for kicks and collisions."""
    if not body.fixed and body.mass != 0:
        body.velocity += j / body.mass
