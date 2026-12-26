"""Topic and scenario selection."""

import pygame

import config as c
from ui.draw import line
from ui.figure import Figure
from ui.text import spaced, text


class Menu:
    def __init__(self, topics, choose):
        self.topics, self.choose = topics, choose
        self.topic = next(i for i, (_, scenes) in enumerate(topics) if scenes)
        self.row = 0
        self.figure = Figure(0)

    @property
    def scenes(self):
        return self.topics[self.topic][1]

    @staticmethod
    def _topic_rect(i):
        return pygame.Rect(90, 165 + i * 37, 370, 34)

    @staticmethod
    def _scene_rect(i):
        return pygame.Rect(560, 165 + i * 48, 420, 42)

    def handle_event(self, event):
        if event.type == pygame.MOUSEMOTION:
            for i in range(len(self.scenes)):
                if self._scene_rect(i).collidepoint(event.pos):
                    self.row = i
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for i, (_, scenes) in enumerate(self.topics):
                if scenes and self._topic_rect(i).collidepoint(event.pos):
                    self.topic, self.row = i, 0
                    return
            for i, scene in enumerate(self.scenes):
                if self._scene_rect(i).collidepoint(event.pos):
                    self.choose(scene)
                    return
        elif event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_UP, pygame.K_DOWN):
                self.row = (self.row + (1 if event.key == pygame.K_DOWN else -1)) % len(self.scenes)
            elif event.key in (pygame.K_LEFT, pygame.K_RIGHT):
                step = 1 if event.key == pygame.K_RIGHT else -1
                self.topic = (self.topic + step) % len(self.topics)
                while not self.scenes:
                    self.topic = (self.topic + step) % len(self.topics)
                self.row = 0
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                self.choose(self.scenes[self.row])

    def update(self, dt, camera):
        mouse = pygame.mouse.get_pos()
        self.figure.look = (camera.to_world_x(mouse[0]), (c.GROUND_Y - mouse[1]) / camera.ppm)
        self.figure.set("idle", "curious")
        self.figure.update(dt)

    def draw(self, surface, camera):
        text(surface, spaced(c.TITLE), (90, 62), 34)
        text(surface, spaced("Topic"), (90, 130), 15, c.DIM)
        text(surface, spaced("Scenario"), (560, 130), 15, c.DIM)
        for i, (name, scenes) in enumerate(self.topics):
            rect = self._topic_rect(i)
            color = c.ACCENT if i == self.topic else c.WHITE if scenes else c.FAINT
            text(surface, name, rect.midleft, 23, color, "midleft")
            if not scenes:
                text(surface, "coming soon", rect.midright, 15, c.FAINT, "midright", italic=True)
        line(surface, c.FAINT, (510, 135), (510, 490))
        for i, scene in enumerate(self.scenes):
            rect = self._scene_rect(i)
            selected = i == self.row
            text(surface, scene.title, rect.midleft, 26, c.WHITE if selected else c.DIM, "midleft")
            if selected:
                line(surface, c.ACCENT, (rect.x - 18, rect.y + 6), (rect.x - 18, rect.bottom - 6), 3)
        self.figure.draw(surface, camera)
        text(surface, "Click a scenario, or use the arrow keys and Enter. Esc quits.",
             (90, 610), 19, c.INK)
