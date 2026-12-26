"""The menu. To publish a new scenario, import it and add it to its topic."""

from mechanics.kinematics.projectile import (
    CliffProjectileScene, ProjectileScene, SlopeProjectileScene)
from mechanics.kinematics.slopes import SlopeScene, ValleyScene
from mechanics.systems_rotational.collision_scenes import CollisionScene, WallCollisionScene
from mechanics.systems_rotational.torque_scene import TorqueScene

TOPICS = [
    ("Fundamentals", []),
    ("Kinematics", [ProjectileScene, CliffProjectileScene, SlopeProjectileScene,
                    SlopeScene, ValleyScene]),
    ("Dynamics", []),
    ("Work, Energy & Power", []),
    ("Momentum & Rotation", [CollisionScene, WallCollisionScene, TorqueScene]),
    ("Gravitation", []),
    ("Oscillations & Waves", []),
    ("Fluids & Materials", []),
    ("Advanced Mechanics", []),
]
