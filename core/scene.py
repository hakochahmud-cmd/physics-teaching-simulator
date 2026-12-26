"""The contract every teaching scenario follows.

A scenario declares its parameters and formulas next to its physics. The app
handles the menu, sliders, formula display, camera and phase changes.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum, auto
from typing import Callable, List, Tuple


class Phase(Enum):
    FORMULAS = auto()
    INPUT = auto()
    RUNNING = auto()
    CONCLUDED = auto()


@dataclass
class Param:
    key: str
    label: str
    unit: str
    default: float
    low: float
    high: float
    step: float


@dataclass
class Formula:
    latex: str
    caption: str
    value: Callable[[], str]  # the current number, with its unit
    live: bool = False        # True if the number changes during the run


class Scene(ABC):
    title = "Untitled"
    parameters: List[Param] = []
    recorded = "Results recorded."  # shown once the results are locked
    hilly = False     # True lets the view move up and down, to look around hills
    coast_time = 0.0  # seconds since the results were locked; zero it in reset()

    def __init__(self):
        self.params = {p.key: p.default for p in self.parameters}
        self.reset()

    def set_param(self, key: str, value: float) -> None:
        if key not in self.params:
            raise KeyError(f"Unknown parameter '{key}' for scene '{self.title}'")
        self.params[key] = value
        self.reset()

    @abstractmethod
    def reset(self) -> None:
        """Rebuild the starting state from self.params."""

    @abstractmethod
    def formulas(self) -> List[Formula]:
        """This scenario's formulas, in display order."""

    def start(self) -> None:
        """Called once when the user presses Run."""

    @abstractmethod
    def update(self, dt: float) -> None:
        """Advance the physics by one fixed step."""

    def animate(self, dt: float) -> None:
        """Advance character animation. Must never affect the physics."""

    @abstractmethod
    def is_concluded(self) -> bool:
        """True once the scenario has reached its natural end."""

    def coast(self, dt: float) -> None:
        """Keep the world moving after the end, until it settles by itself.

        The app has already locked the formulas and results, so this can
        change any body freely. Extend it to add bouncing, rolling and so on.
        """
        self.coast_time += dt

    @abstractmethod
    def bounds(self, phase: Phase) -> Tuple[float, float, float]:
        """(left, right, top) in metres that the camera should show."""

    @abstractmethod
    def draw(self, surface, camera, phase: Phase) -> None:
        """Draw the world."""

    def result(self) -> str:
        """One line comparing the simulation with the theory."""
        return ""
