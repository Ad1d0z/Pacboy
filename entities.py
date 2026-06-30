"""Player and Enemy entities for Pacboy.

Movement is grid-based with smooth pixel interpolation: an entity always heads
toward an adjacent cell, snapping exactly onto cell boundaries (speeds are
chosen in settings.py to divide TILE evenly). Decisions — turning for the
player, pathfinding for the enemy — happen only when an entity is cell-aligned.
"""

import random

from settings import (
    TILE, NONE, UP, DOWN, LEFT, RIGHT,
    PLAYER_SPEED, ENEMY_SPEED, FRIGHT_SPEED, TELEPORT_COOLDOWN_MS,
    BEHAVIOR_CHASER, BEHAVIOR_AMBUSHER, BEHAVIOR_SHY, BEHAVIOR_ROAMER,
    AMBUSH_LOOKAHEAD, SHY_DISTANCE, ROAM_REFRESH_MS,
)


def _sign(n):
    return (n > 0) - (n < 0)


class Entity:
    def __init__(self, maze, col, row, speed, is_enemy):
        self.maze = maze
        self.speed = speed
        self.is_enemy = is_enemy
        self.direction = NONE
        self.teleport_cooldown = 0
        self.set_cell(col, row)

    # --- position helpers ---
    def set_cell(self, col, row):
        """Snap the entity exactly onto cell (col, row)."""
        self.col = col
        self.row = row
        self.x = col * TILE
        self.y = row * TILE

    @property
    def aligned(self):
        return self.x == self.col * TILE and self.y == self.row * TILE

    @property
    def center(self):
        return (self.x + TILE // 2, self.y + TILE // 2)

    def _can_move(self, direction):
        dc, dr = direction
        if direction == NONE:
            return False
        return self.maze.passable(self.col + dc, self.row + dr, self.is_enemy)

    # --- per-frame update ---
    def update(self, dt_ms):
        if self.teleport_cooldown > 0:
            self.teleport_cooldown -= dt_ms

        if self.aligned:
            self._maybe_teleport()
            self._on_aligned()
            if not self._can_move(self.direction):
                self.direction = NONE

        dc, dr = self.direction
        self.x += dc * self.speed
        self.y += dr * self.speed

        # Snap onto the next cell once we have fully crossed into it.
        if dc > 0 and self.x >= (self.col + 1) * TILE:
            self.col += 1
            self.x = self.col * TILE
        elif dc < 0 and self.x <= (self.col - 1) * TILE:
            self.col -= 1
            self.x = self.col * TILE
        if dr > 0 and self.y >= (self.row + 1) * TILE:
            self.row += 1
            self.y = self.row * TILE
        elif dr < 0 and self.y <= (self.row - 1) * TILE:
            self.row -= 1
            self.y = self.row * TILE

    def _maybe_teleport(self):
        if (self.direction != NONE
                and self.teleport_cooldown <= 0
                and self.maze.is_teleporter(self.col, self.row)):
            tc, tr = self.maze.teleport_target(self.col, self.row)
            self.set_cell(tc, tr)
            self.teleport_cooldown = TELEPORT_COOLDOWN_MS

    def _on_aligned(self):
        """Hook for subclasses to choose a direction at a cell boundary."""


class Player(Entity):
    def __init__(self, maze):
        col, row = maze.player_start
        super().__init__(maze, col, row, PLAYER_SPEED, is_enemy=False)
        self.next_direction = NONE

    def reset(self):
        self.set_cell(*self.maze.player_start)
        self.direction = NONE
        self.next_direction = NONE
        self.teleport_cooldown = 0

    def _on_aligned(self):
        # Apply the buffered turn as soon as it becomes legal.
        if self.next_direction != NONE and self._can_move(self.next_direction):
            self.direction = self.next_direction


class Enemy(Entity):
    def __init__(self, maze, col, row, color,
                 behavior=BEHAVIOR_CHASER, base_speed=ENEMY_SPEED,
                 scatter_corner=None):
        super().__init__(maze, col, row, base_speed, is_enemy=True)
        self.color = color
        self.behavior = behavior
        self.base_speed = base_speed
        self.scatter_corner = scatter_corner or maze.player_start
        self.target = maze.player_start
        self.frightened = False
        self.roam_target = None
        self.roam_timer = 0

    def set_target(self, cell):
        self.target = cell

    def aim(self, player, dt):
        """Pick a target cell according to this enemy's personality."""
        here = (player.col, player.row)
        if self.behavior == BEHAVIOR_AMBUSHER:
            dc, dr = player.direction
            ahead = (player.col + dc * AMBUSH_LOOKAHEAD,
                     player.row + dr * AMBUSH_LOOKAHEAD)
            self.target = ahead if self.maze.passable(*ahead, is_enemy=True) else here
        elif self.behavior == BEHAVIOR_SHY:
            dist = abs(self.col - player.col) + abs(self.row - player.row)
            self.target = here if dist > SHY_DISTANCE else self.scatter_corner
        elif self.behavior == BEHAVIOR_ROAMER:
            self.roam_timer -= dt
            reached = (self.col, self.row) == self.roam_target
            if self.roam_target is None or reached or self.roam_timer <= 0:
                pool = (list(self.maze.coins) or list(self.maze.corner_cells)
                        or [self.maze.player_start])
                self.roam_target = random.choice(pool)
                self.roam_timer = ROAM_REFRESH_MS
            self.target = self.roam_target
        else:  # BEHAVIOR_CHASER
            self.target = here

    def _on_aligned(self):
        # Speed only changes on a cell boundary, so grid alignment is preserved.
        self.speed = FRIGHT_SPEED if self.frightened else self.base_speed
        if self.frightened:
            self._flee()
        else:
            self._chase()

    def _chase(self):
        step = self.maze.next_step_toward(
            (self.col, self.row), self.target, is_enemy=True)
        if step == (self.col, self.row):
            return
        new_dir = (_sign(step[0] - self.col), _sign(step[1] - self.row))
        if self._can_move(new_dir):
            self.direction = new_dir

    def _flee(self):
        """Pick the passable neighbour that maximises distance to the target.

        Reversing is avoided unless it's the only option, and ties are broken
        randomly so frightened enemies scatter rather than move in lockstep.
        """
        reverse = (-self.direction[0], -self.direction[1])
        tcol, trow = self.target
        options = []
        for d in (UP, DOWN, LEFT, RIGHT):
            if not self._can_move(d):
                continue
            dist = abs(self.col + d[0] - tcol) + abs(self.row + d[1] - trow)
            options.append((d == reverse, -dist, random.random(), d))
        if not options:
            return
        # Sort: non-reverse first, then farthest from player, then random.
        options.sort()
        self.direction = options[0][3]
