# Physics Scenario Simulator

Pick a scenario, see its formulas, set your own values, then watch a stick
figure act it out while the numbers update live. The visual style is inspired
by Alan Becker's *Animation vs. Physics*; the character and code are original.

![A ball sliding through a valley while its speed updates live](docs/screenshot.png)

## Run

    pip install -r requirements.txt
    python main.py

If you have the original `pygame` installed, uninstall it first: `pygame-ce`
replaces it and the two conflict.

## Controls

| Input | Action |
|---|---|
| Space or Enter | Continue, run, pause, resume |
| R | Replay |
| Mouse wheel, drag | Zoom, pan |
| F | Return to automatic framing |
| F11 | Full screen |
| Esc | Back to menu, or quit from the menu |

## Scenarios

Angled projectile, projectile off a cliff, projectile on a slope, down a smooth slope, through a smooth
valley (with adjustable height and gradients), block on a rough slope, simple
pendulum, mass on a spring, two-ball collision, bouncing off a wall, torque on a wheel.

## Layout

- `config.py`: window size and colours, including the stick figure's
- `core/`: bodies, integrators, camera, scenario contract, main loop
- `mechanics/`: the scenarios; `topics.py` is the menu
- `ui/`: stick figure, formulas, sliders, drawing helpers
- `tests/`: run with `python -m pytest`

## Add a scenario

Subclass `Scene` (see `mechanics/systems_rotational/torque_scene.py` for a short
example), then add the class to its topic in `mechanics/topics.py`.
