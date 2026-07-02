"""Game-wide constants for Pacboy."""

import pygame

# --- Grid / tiles ---
TILE = 28                      # pixel size of one maze cell
HUD_HEIGHT = 82                # height of the HUD strip below the maze

# --- HUD decorative mascot (a Pac-Boy looping the HUD, chased by a ghost) ---
HUD_LANE_MARGIN = 11           # inset of the mascot's loop from the HUD edge
HUD_MASCOT_SPEED = 0.10        # loop speed in pixels per millisecond
HUD_MASCOT_RADIUS = 7
HUD_GHOST_GAP = 40             # how far behind the ghost trails (pixels of path)
HUD_DOT_SPACING = 22           # spacing of the dot trail around the loop
HUD_DOT_RADIUS = 2

# --- Frame timing ---
FPS = 60

# --- Startup intro (zoom into an arcade cabinet) ---
INTRO_DURATION_MS = 2600       # length of the opening zoom
INTRO_EASE = 2.4               # ease-in exponent (higher = slower start, faster end)

# --- Movement speeds (pixels per frame) ---
# Both should divide TILE evenly so entities land exactly on cell boundaries.
PLAYER_SPEED = 4
ENEMY_SPEED = 2

# --- Gameplay ---
START_LIVES = 3                # fallback; difficulty preset overrides this
MAX_ENEMIES = 5               # hard cap on simultaneously active enemies (always)
SPAWN_INTERVAL_MS = 3000       # fallback; difficulty/level computes the real value
LIFE_LOST_PAUSE_MS = 1200      # freeze duration after losing a life
LEVEL_CLEAR_PAUSE_MS = 1600    # "LEVEL n CLEAR" pause before the next level
TELEPORT_COOLDOWN_MS = 400     # prevents instant warp back-and-forth

# --- Difficulty presets ---
# Per-level scaling is derived from these by Game.compute_params(). The 5-enemy
# cap is never exceeded; difficulty scales spawn rate, speed, lives and power.
DIFFICULTY_ORDER = ["EASY", "MEDIUM", "HARD"]
DIFFICULTIES = {
    "EASY":   {"lives": 5, "enemy_speed": 2, "spawn_interval": 3800,
               "min_spawn": 2200, "spawn_step": 120, "power_ms": 9000,
               "cherry_count": 5, "speed_bump_level": 999},
    "MEDIUM": {"lives": 3, "enemy_speed": 2, "spawn_interval": 3000,
               "min_spawn": 1500, "spawn_step": 180, "power_ms": 7000,
               "cherry_count": 4, "speed_bump_level": 8},
    "HARD":   {"lives": 2, "enemy_speed": 2, "spawn_interval": 2200,
               "min_spawn": 900, "spawn_step": 220, "power_ms": 5000,
               "cherry_count": 3, "speed_bump_level": 5},
}

# --- Enemy personalities ---
BEHAVIOR_CHASER = "chaser"      # heads straight for the player's cell
BEHAVIOR_AMBUSHER = "ambusher"  # aims a few tiles ahead of the player
BEHAVIOR_SHY = "shy"            # chases when far, retreats to a corner when close
BEHAVIOR_ROAMER = "roamer"      # wanders to random cells
ENEMY_TYPES = [
    (BEHAVIOR_CHASER, (255, 0, 0)),       # red
    (BEHAVIOR_AMBUSHER, (255, 184, 222)),  # pink
    (BEHAVIOR_SHY, (255, 184, 82)),        # orange
    (BEHAVIOR_ROAMER, (0, 255, 222)),      # cyan
]
AMBUSH_LOOKAHEAD = 4            # tiles ahead the ambusher targets
SHY_DISTANCE = 8               # within this Manhattan distance the shy ghost flees
ROAM_REFRESH_MS = 4000         # how often a roamer picks a new wander target

# --- Scoreboard ---
MAX_NAME_LEN = 12              # longest player name accepted on the entry screen

# --- Scoring ---
COIN_POINTS = 10               # points per coin collected
CHERRY_POINTS = 50             # points per cherry eaten
GHOST_POINTS = 200             # base points per ghost eaten (doubles per chain)

# --- Cherry power-up ---
CHERRY_COUNT = 4               # cherries placed (four corners, then centre)
POWER_DURATION_MS = 7000       # how long enemies stay killable after eating one
POWER_FLASH_MS = 1500          # frightened enemies flash during the final stretch
ENEMY_RESPAWN_MS = 5000        # delay before a killed enemy returns
FRIGHT_SPEED = 1               # frightened enemy speed (must divide TILE)

# --- Colors (R, G, B) ---
COLOR_BG = (0, 0, 0)
COLOR_WALL = (33, 33, 222)          # fallback; each maze in maze.LAYOUTS has its own
COLOR_WALL_EDGE = (88, 88, 255)     # fallback edge colour (see maze.LAYOUTS themes)
COLOR_COIN = (255, 214, 153)
COLOR_PLAYER = (255, 225, 0)
COLOR_TELEPORT = (0, 220, 220)
COLOR_DOOR = (255, 150, 200)
COLOR_HUD_TEXT = (255, 255, 255)
COLOR_OVERLAY = (0, 0, 0, 200)
COLOR_CHERRY = (255, 40, 40)
COLOR_CHERRY_STEM = (0, 200, 60)
COLOR_FRIGHTENED = (40, 70, 255)        # enemy body while killable
COLOR_FRIGHTENED_FLASH = (230, 230, 255)  # flash near the end of power mode

# Enemy body colors, cycled as enemies spawn (classic ghost palette).
ENEMY_COLORS = [
    (255, 0, 0),       # red
    (255, 184, 222),   # pink
    (0, 255, 222),     # cyan
    (255, 184, 82),    # orange
    (170, 100, 255),   # purple
]

# --- Direction vectors (dcol, drow) ---
UP = (0, -1)
DOWN = (0, 1)
LEFT = (-1, 0)
RIGHT = (1, 0)
NONE = (0, 0)

# --- Key bindings (arrow keys + WASD) ---
KEYS_UP = (pygame.K_UP, pygame.K_w)
KEYS_DOWN = (pygame.K_DOWN, pygame.K_s)
KEYS_LEFT = (pygame.K_LEFT, pygame.K_a)
KEYS_RIGHT = (pygame.K_RIGHT, pygame.K_d)
