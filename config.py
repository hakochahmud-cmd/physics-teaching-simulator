"""Window, timing and colour settings. Change the look of the app here."""

TITLE = "Physics Scenario Simulator"
WIDTH, HEIGHT = 1280, 720
FPS = 60
PHYSICS_DT = 1 / 240      # fixed physics step, independent of the frame rate
MAX_FRAME_TIME = 0.1      # ignore long stalls such as dragging the window

SKY_TOP = 165             # formulas live above this line, the world below it
GROUND_Y = 520            # screen height of world y = 0; controls sit below it

BLACK = (0, 0, 0)
WHITE = (255, 255, 255)
DIM = (150, 150, 158)
FAINT = (85, 85, 92)
INK = (25, 25, 30)        # text on the light ground
INK_DIM = (95, 95, 102)
ACCENT = (70, 215, 200)   # live values
VEC_X = (90, 165, 255)
VEC_Y = (255, 105, 105)

# The stick figure: a black body with a light outline, so it reads on black.
FIGURE_BODY = (12, 12, 16)
FIGURE_OUTLINE = (245, 245, 250)
FIGURE_FACE = (245, 245, 250)
