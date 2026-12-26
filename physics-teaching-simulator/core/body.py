"""Physics bodies. Units are SI (metres, seconds, kilograms), with y up."""

from dataclasses import dataclass, field

import pygame


@dataclass
class Body:
    """A point mass that accumulates forces until the next integration step."""

    position: pygame.Vector2
    velocity: pygame.Vector2 = field(default_factory=pygame.Vector2)
    mass: float = 1.0
    fixed: bool = False  # immovable: behaves as if it had infinite mass
    _force: pygame.Vector2 = field(default_factory=pygame.Vector2, repr=False)

    def apply_force(self, force: pygame.Vector2) -> None:
        if not self.fixed:
            self._force += force

    def clear_forces(self) -> None:
        self._force = pygame.Vector2()

    @property
    def acceleration(self) -> pygame.Vector2:
        if self.fixed or self.mass == 0:
            return pygame.Vector2()
        return self._force / self.mass


@dataclass
class RigidBody(Body):
    """A body that can also rotate. Positive angles are counter-clockwise."""

    angle: float = 0.0
    angular_velocity: float = 0.0
    moment_of_inertia: float = 1.0
    pinned: bool = False  # cannot move, but can still spin (a wheel on an axle)
    _torque: float = field(default=0.0, repr=False)

    def apply_torque(self, torque: float) -> None:
        if not self.fixed:
            self._torque += torque

    def clear_forces(self) -> None:
        super().clear_forces()
        self._torque = 0.0

    @property
    def acceleration(self) -> pygame.Vector2:
        return pygame.Vector2() if self.pinned else super().acceleration

    @property
    def angular_acceleration(self) -> float:
        if self.fixed or self.moment_of_inertia == 0:
            return 0.0
        return self._torque / self.moment_of_inertia
