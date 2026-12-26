"""Collision rules for two bodies, either of which may be immovable."""

from dataclasses import dataclass

import pygame

from core.body import Body
from mechanics.systems_rotational.momentum import total_momentum


@dataclass
class CollisionResult:
    """Totals for the two bodies. If one is fixed, it is anchored to the
    Earth, which absorbs momentum, so before and after will differ."""
    momentum_before: pygame.Vector2
    momentum_after: pygame.Vector2
    kinetic_energy_before: float
    kinetic_energy_after: float


def kinetic_energy(*bodies: Body) -> float:
    return sum(0.5 * b.mass * b.velocity.length_squared() for b in bodies)


def _shares(a: Body, b: Body):
    """How the velocity change is split: a fixed body takes none of it."""
    if a.fixed and b.fixed:
        return 0.0, 0.0
    if a.fixed:
        return 0.0, 1.0
    if b.fixed:
        return 1.0, 0.0
    total = a.mass + b.mass
    return (b.mass / total, a.mass / total) if total else (0.0, 0.0)


def resolve_inelastic(a: Body, b: Body, restitution: float) -> CollisionResult:
    """Head-on collision; restitution runs from 0 (stick) to 1 (elastic).

    For a glancing 2D hit, split velocities along the contact normal first
    and use this on the normal parts only.
    """
    e = max(0.0, min(1.0, restitution))
    p_before, ke_before = total_momentum([a, b]), kinetic_energy(a, b)
    change = (a.velocity - b.velocity) * (1 + e)
    share_a, share_b = _shares(a, b)
    a.velocity = a.velocity - change * share_a
    b.velocity = b.velocity + change * share_b
    return CollisionResult(p_before, total_momentum([a, b]), ke_before, kinetic_energy(a, b))


def resolve_elastic_1d(a: Body, b: Body) -> CollisionResult:
    return resolve_inelastic(a, b, 1.0)


def resolve_perfectly_inelastic(a: Body, b: Body) -> CollisionResult:
    return resolve_inelastic(a, b, 0.0)
