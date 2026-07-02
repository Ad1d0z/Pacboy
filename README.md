# Pacboy

A Pac-Man-style maze game built with Python + Pygame.

Collect every coin scattered through the maze while dodging enemies that emerge
from the central spawn room. Use the teleporters on the left and right edges to
warp across the maze.

## Controls

- **Enter name:** type on the start screen, then **Enter**
- **Choose difficulty:** Up/Down (or W/S) to pick **Easy / Medium / Hard**, **Enter** to start
- **Move:** Arrow keys or **W A S D**
- **Play again** (after game over): **R** (returns to the difficulty screen)
- **Quit:** **Esc**

## Gameplay

- **Goal:** clear every coin to advance to the next level — the game is an
  **endless, escalating run**. Each level is a fresh maze with faster enemies;
  your score and lives carry over. It ends only when you run out of lives.
- **Difficulty:** pick **Easy / Medium / Hard** before playing — this sets your
  starting lives, how fast enemies spawn, and how long cherries last.
- **Enemy personalities:** enemies come in four flavours (never more than **5**
  active): a **chaser** (red) that comes straight at you, an **ambusher** (pink)
  that cuts ahead of where you're heading, a **shy** one (orange) that backs off
  to a corner when you get close, and a **roamer** (cyan) that wanders.
- **Teleporters** sit on the middle of the left and right edges — walk into one
  to instantly appear at the other.
- **Lives:** you start with **3**. Touching an enemy costs a life and resets
  everyone's position. Lose all three lives and it's game over.
- **Cherries:** four cherries sit near the corners of the maze. Eat one and, for
  a few seconds, the enemies turn **blue, slow down, and flee** — touch them now
  to **eat them** instead of losing a life. A killed enemy **respawns** from the
  center room after a short delay. The HUD shows the power countdown.
- **Scoring:** +10 per coin, +50 per cherry, and **200 → 400 → 800 → 1600** for
  eating ghosts in a row during one cherry. A game timer ticks in the HUD.
- **Scoreboard:** enter your name before playing; when the run ends, your score,
  time, **level reached**, and **difficulty** are saved to a persistent
  **high-score table** (`scores.json`) shown on the end screen, your row
  highlighted.

## Setup & run

```bash
pip install -r requirements.txt
python main.py
```

## Browser version

`pacboy.html` is a self-contained HTML/JavaScript port of the game — no
dependencies or assets, just open it in a browser. Sound is synthesized with
WebAudio and high scores persist in `localStorage`. Handy for embedding in a
presentation:

```html
<iframe src="pacboy.html" width="600" height="690" style="border:0"></iframe>
```

(Click the game once so it has keyboard focus and sound is unlocked.)

## Files

| File          | Purpose                                                        |
|---------------|----------------------------------------------------------------|
| `main.py`     | Game loop, state machine, spawning, collision, rendering, HUD. |
| `maze.py`     | Maze layout, tile logic, coin tracking, BFS pathfinding.       |
| `entities.py` | `Player` and `Enemy` movement (grid-aligned, smooth).          |
| `settings.py` | Tunable constants (sizes, speeds, colors, timings).            |
| `scoreboard.py` | Load/save the persistent high-score table (`scores.json`).   |
| `pacboy.html` | Self-contained browser port of the whole game.                 |
