"""Slider and button controls, drawn on the pale ground."""

import pygame

import config as c
from ui.draw import disc, line
from ui.text import spaced, text


class Slider:
    def __init__(self, rect, param, value):
        self.rect = pygame.Rect(rect)
        self.param = param
        self.value = value
        self.dragging = False

    def _handle_x(self):
        p = self.param
        return self.rect.x + (self.value - p.low) / (p.high - p.low) * self.rect.width

    def handle_event(self, event) -> bool:
        """Return True if the value changed. Clicking the track also works."""
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self.dragging = self.rect.inflate(20, 28).collidepoint(event.pos)
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self.dragging = False
            return False
        elif event.type != pygame.MOUSEMOTION:
            return False
        if not self.dragging:
            return False
        p = self.param
        fraction = max(0.0, min(1.0, (event.pos[0] - self.rect.x) / self.rect.width))
        steps = round(fraction * (p.high - p.low) / p.step)
        value = min(p.high, round(p.low + steps * p.step, 6))
        changed, self.value = value != self.value, value
        return changed

    def draw(self, surface):
        y = self.rect.centery
        text(surface, self.param.label, (self.rect.x, y - 60), 17, c.INK_DIM)
        text(surface, f"{self.value:g} {self.param.unit}", (self.rect.x, y - 41), 20, c.INK)
        line(surface, c.INK_DIM, (self.rect.x, y), (self.rect.right, y), 2)
        disc(surface, c.INK, (self._handle_x(), y), 8)


class Button:
    def __init__(self, label, center, action, width=150):
        self.label = label
        self.rect = pygame.Rect(0, 0, width, 34)
        self.rect.center = center
        self.action = action

    def handle_event(self, event) -> bool:
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 \
                and self.rect.collidepoint(event.pos):
            self.action()
            return True
        return False

    def draw(self, surface):
        hover = self.rect.collidepoint(pygame.mouse.get_pos())
        if hover:
            pygame.draw.rect(surface, c.INK, self.rect)
        pygame.draw.rect(surface, c.INK, self.rect, 1)
        text(surface, spaced(self.label), self.rect.center, 16,
             c.WHITE if hover else c.INK, "center")
