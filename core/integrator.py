"""Shared time stepping for every scenario, for both motion and rotation."""

from typing import Callable, Iterable

from core.body import Body, RigidBody


def semi_implicit_euler(bodies: Iterable[Body], dt: float) -> None:
    """Step bodies using the forces and torques already applied to them."""
    for body in bodies:
        if not body.fixed:
            body.velocity += body.acceleration * dt
            body.position += body.velocity * dt
            if isinstance(body, RigidBody):
                body.angular_velocity += body.angular_acceleration * dt
                body.angle += body.angular_velocity * dt
        body.clear_forces()


def velocity_verlet(bodies: Iterable[Body], dt: float,
                    apply_forces: Callable[[Body], None]) -> None:
    """Second-order step; exact when forces and torques are constant.

    apply_forces(body) must apply every force and torque for the body's
    current state. It is called before and after the position update.
    """
    moving = [b for b in bodies if not b.fixed]
    before = []
    for body in moving:
        body.clear_forces()
        apply_forces(body)
        spin = body.angular_acceleration if isinstance(body, RigidBody) else 0.0
        before.append((body.acceleration, spin))

    for body, (accel, spin) in zip(moving, before):
        body.position += body.velocity * dt + 0.5 * accel * dt * dt
        if isinstance(body, RigidBody):
            body.angle += body.angular_velocity * dt + 0.5 * spin * dt * dt

    for body in moving:
        body.clear_forces()
        apply_forces(body)

    for body, (accel, spin) in zip(moving, before):
        body.velocity += (accel + body.acceleration) * 0.5 * dt
        if isinstance(body, RigidBody):
            body.angular_velocity += (spin + body.angular_acceleration) * 0.5 * dt
        body.clear_forces()
