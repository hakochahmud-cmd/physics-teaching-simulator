"""The window, main loop, and the step from formulas to input to simulation."""

import pygame

import config as c
from core.camera import Camera
from core.scene import Phase
from mechanics.topics import TOPICS
from ui import draw
from ui.menu import Menu
from ui.text import formula_image, spaced, text
from ui.widgets import Button, Slider

REVEAL_EACH = 0.7  # seconds for each formula to appear
MENU_VIEW = (-10.2, 1.4, 3.2)


class App:
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((c.WIDTH, c.HEIGHT), pygame.SCALED | pygame.RESIZABLE)
        pygame.display.set_caption(c.TITLE)
        self.clock = pygame.time.Clock()
        self.camera = Camera()
        self.menu = Menu(TOPICS, self.open_scene)
        formula_image(r"\frac{x}{y}")  # load the maths fonts now, not mid-scene
        self.running = True
        self.show_menu()

    # -- moving between screens ----------------------------------------------
    def show_menu(self):
        self.scene = None
        self.sliders, self.buttons = [], []
        self.panning = False
        self.camera.reset_user()
        self.camera.snap(MENU_VIEW)

    def open_scene(self, scene_class):
        self.scene = scene_class()
        self.paused = False
        self.accumulator = 0.0
        self.reveal = 0.0
        self.locked = None
        self.cards = self.scene.formulas()
        self.camera.reset_user()
        self.camera.snap(self.scene.bounds(Phase.FORMULAS))
        params = self.scene.parameters
        width = (c.WIDTH - 110) / len(params)
        self.sliders = [Slider((80 + i * width, 605, width - 50, 12), p, self.scene.params[p.key])
                        for i, p in enumerate(params)]
        self._set_phase(Phase.FORMULAS)

    def _set_phase(self, phase):
        self.phase = phase
        self.panning = False
        forward = {Phase.FORMULAS: "Continue", Phase.INPUT: "Run", Phase.CONCLUDED: "Replay",
                   Phase.RUNNING: "Resume" if self.paused else "Pause"}[phase]
        self.buttons = [Button(forward, (c.WIDTH - 155, 680), self.advance),
                        Button("Menu", (155, 680), self.show_menu)]
        if phase in (Phase.RUNNING, Phase.CONCLUDED):
            self.buttons.append(Button("Change values", (c.WIDTH - 365, 680), self.edit, 210))

    def advance(self):
        """What Space and the main button do."""
        if self.phase is Phase.FORMULAS:
            self.reveal = 999.0
            self._set_phase(Phase.INPUT)
        elif self.phase is Phase.RUNNING:
            self.paused = not self.paused
            self._set_phase(Phase.RUNNING)
        else:
            self._run()

    def _run(self):
        self.scene.reset()
        self.cards = self.scene.formulas()
        self.accumulator = 0.0
        self.paused = False
        self.locked = None
        self.scene.start()
        self._set_phase(Phase.RUNNING)

    def edit(self):
        self.scene.reset()
        self.cards = self.scene.formulas()
        self.paused = False
        self.locked = None
        self._set_phase(Phase.INPUT)

    # -- input ---------------------------------------------------------------
    def handle_event(self, event):
        if event.type == pygame.QUIT:
            self.running = False
        elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            if self.scene:
                self.show_menu()
            else:
                self.running = False
        elif event.type == pygame.KEYDOWN and event.key == pygame.K_F11:
            pygame.display.toggle_fullscreen()
        elif self.scene is None:
            self.menu.handle_event(event)
        else:
            self._handle_scene_event(event)

    def _handle_scene_event(self, event):
        if any(button.handle_event(event) for button in self.buttons):
            return
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_SPACE, pygame.K_RETURN):
                self.advance()
            elif event.key == pygame.K_r and self.phase in (Phase.RUNNING, Phase.CONCLUDED):
                self._run()
            elif event.key == pygame.K_f:
                self.camera.reset_user()
        if self.phase is Phase.INPUT:
            for slider in self.sliders:
                if slider.handle_event(event):
                    self.scene.set_param(slider.param.key, slider.value)
                    self.cards = self.scene.formulas()
        if event.type == pygame.MOUSEWHEEL:
            x, y = pygame.mouse.get_pos()
            self.camera.zoom_at(x, 1.12 ** event.y, min(y, c.GROUND_Y) if self.scene.hilly else None)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self.panning = event.pos[1] < c.GROUND_Y
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self.panning = False
        elif event.type == pygame.MOUSEMOTION and self.panning:
            self.camera.pan(event.rel[0], event.rel[1] if self.scene.hilly else 0)

    # -- time ----------------------------------------------------------------
    def update(self, dt):
        if self.scene is None:
            self.menu.update(dt, self.camera)
            return
        if self.phase is Phase.FORMULAS:
            self.reveal += dt
            if self.reveal > REVEAL_EACH * len(self.cards) + 0.4:
                self._set_phase(Phase.INPUT)
        if self.phase is Phase.RUNNING:
            if self.paused:
                return
            self.accumulator += dt
            while self.accumulator >= c.PHYSICS_DT and not self.scene.is_concluded():
                self.scene.update(c.PHYSICS_DT)
                self.accumulator -= c.PHYSICS_DT
            if self.scene.is_concluded():
                self.locked = [card.value() for card in self.cards]
                self.result = self.scene.result()
                self._set_phase(Phase.CONCLUDED)
        elif self.phase is Phase.CONCLUDED:
            self.accumulator += dt
            while self.accumulator >= c.PHYSICS_DT:
                self.scene.coast(c.PHYSICS_DT)
                self.accumulator -= c.PHYSICS_DT
        self.scene.animate(dt)
        self.camera.follow(self.scene.bounds(self.phase), dt)

    # -- drawing -------------------------------------------------------------
    def draw(self):
        draw.background(self.screen, self.camera)
        if self.scene is None:
            self.menu.draw(self.screen, self.camera)
            return
        top = c.SKY_TOP - 15  # keep the formulas clear
        bottom = c.GROUND_Y if self.camera.user_rise else c.HEIGHT
        self.screen.set_clip((0, top, c.WIDTH, bottom - top))
        self.scene.draw(self.screen, self.camera, self.phase)
        self.screen.set_clip(None)
        self._draw_formulas()
        if self.phase is Phase.INPUT:
            for slider in self.sliders:
                slider.draw(self.screen)
        elif self.phase is Phase.CONCLUDED:
            text(self.screen, self.result, (c.WIDTH / 2, 585), 22, c.INK, "center")
            text(self.screen, self.scene.recorded, (c.WIDTH / 2, 615), 17, c.INK_DIM, "center")
        elif self.phase is Phase.RUNNING:
            summary = "      ".join(f"{p.label}: {self.scene.params[p.key]:g} {p.unit}".strip()
                                    for p in self.scene.parameters)
            text(self.screen, summary, (c.WIDTH / 2, 585), 20, c.INK_DIM, "center")
        text(self.screen, "Scroll to zoom, drag to pan, F to refit",
             (c.WIDTH / 2 - 60, 680), 16, c.INK_DIM, "center")
        for button in self.buttons:
            button.draw(self.screen)

    def _draw_formulas(self):
        text(self.screen, spaced(self.scene.title), (40, 16), 17, c.DIM)
        width = (c.WIDTH - 80) / len(self.cards)
        for i, card in enumerate(self.cards):
            progress = min(1.0, self.reveal / REVEAL_EACH - i)
            if progress <= 0:
                continue
            x = 40 + i * width
            image = formula_image(card.latex)
            shown = round(image.get_width() * progress)
            y = 74 - image.get_height() // 2
            self.screen.blit(image, (x, y), (0, 0, shown, image.get_height()))
            if progress < 1:  # a bright block leads the formula in
                pygame.draw.rect(self.screen, c.WHITE, (x + shown, 63, 12, 20))
                continue
            text(self.screen, card.caption, (x, 103), 16, c.DIM)
            value = self.locked[i] if self.locked else card.value()
            live = card.live and not self.locked
            text(self.screen, value, (x, 121), 23, c.ACCENT if live else c.WHITE)

    def run(self):
        while self.running:
            dt = min(self.clock.tick(c.FPS) / 1000, c.MAX_FRAME_TIME)
            for event in pygame.event.get():
                self.handle_event(event)
            self.update(dt)
            self.draw()
            pygame.display.flip()
        pygame.quit()
