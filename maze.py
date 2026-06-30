"""Maze layout and tile logic for Pacboy.

Several hand-tuned, symmetric Pac-Man-style mazes are stored in ``LAYOUTS``; one
is chosen at random each time ``build_layout()`` is called (i.e. every new game
and every restart). Each is guaranteed to be the right shape and fully
connected: a border wall, winding corridors with loops, a central enemy spawn
room with a single top door, two side teleporters, and a player start tile.
Everything else is a coin-bearing path.

Tile legend
-----------
'#' wall            '.' path + coin       ' ' path, no coin
'T' teleporter      'P' player start      '-' spawn-room door
'='  spawn-room interior (enemies only)
"""

import random
from collections import deque

from settings import CHERRY_COUNT

WALL = "#"
COIN = "."
EMPTY = " "
TELEPORT = "T"
PLAYER = "P"
DOOR = "-"
SPAWN = "="

# Tiles a normal entity may stand on / move through.
_PLAYER_PASSABLE = {COIN, EMPTY, TELEPORT, PLAYER}
_ENEMY_PASSABLE = {COIN, EMPTY, TELEPORT, PLAYER, DOOR, SPAWN}


# Hand-tuned, symmetric Pac-Man-style mazes: 1-wide winding corridors with loops
# (few dead-ends), a central ghost house with a single top door, two side
# teleporters on the middle row, and the player start at the bottom centre.
# Each was generated and verified fully connected. One is chosen at random per
# game by build_layout(). To add another, drop in any 21x21 layout with exactly
# two 'T's, one 'P', and the '='/'-' ghost house — then run the smoke test.
LAYOUTS = [
    # --- comb top & bottom ---
    [
        "#####################",
        "#...#...#...#...#...#",
        "#.#.#.#.#.#.#.#.#.#.#",
        "#.#...#.......#...#.#",
        "#.#################.#",
        "#...................#",
        "#.#####.#.#.#.#####.#",
        "#.#.....#...#.....#.#",
        "#.#.######-######.#.#",
        "#.#....#=====#....#.#",
        "T.######=====######.T",
        "#......#=====#......#",
        "#.#################.#",
        "#.....#.......#.....#",
        "#####.#.#.#.#.#.#####",
        "#.....#.#...#.#.....#",
        "#.#####.#####.#####.#",
        "#...#...#...#...#...#",
        "###.#.#.#.#.#.#.#.###",
        "#.....#...P...#.....#",
        "#####################",
    ],
    # --- nested boxes ---
    [
        "#####################",
        "#...#...........#...#",
        "#.#.#.#########.#.#.#",
        "#.#...............#.#",
        "#.#.#####.#.#####.#.#",
        "#...#...#...#...#...#",
        "#.###.#.#.#.#.#.###.#",
        "#.....#.#...#.#.....#",
        "#####.####-####.#####",
        "#.....##=====##.....#",
        "T.######=====######.T",
        "#.#...##=====##...#.#",
        "#.#.#.#########.#.#.#",
        "#...#...........#...#",
        "#.###.###.#.###.###.#",
        "#...#...#...#...#...#",
        "###.###.#.#.#.###.###",
        "#...#...#...#...#...#",
        "#.#.#.###.#.###.#.#.#",
        "#...#.....P.....#...#",
        "#####################",
    ],
    # --- dense lattice top ---
    [
        "#####################",
        "#...................#",
        "#.#.#.#########.#.#.#",
        "#.#.#...#...#...#.#.#",
        "#.#.#.#.#.#.#.#.#.#.#",
        "#.#.#.#.......#.#.#.#",
        "#.###.###.#.###.###.#",
        "#...#...#...#...#...#",
        "###.######-######.###",
        "#.#...##=====##...#.#",
        "T.###.##=====##.###.T",
        "#.#...##=====##...#.#",
        "#.#.#############.#.#",
        "#.#.#...........#.#.#",
        "#.#.#.#.#####.#.#.#.#",
        "#.....#.......#.....#",
        "#.#####.#####.#####.#",
        "#.....#.......#.....#",
        "#####.#########.#####",
        "#.........P.........#",
        "#####################",
    ],
]


def build_layout():
    """Return a randomly chosen maze as a list of equal-length strings."""
    return list(random.choice(LAYOUTS))


class Maze:
    def __init__(self, layout=None, cherry_count=None):
        if cherry_count is None:
            cherry_count = CHERRY_COUNT
        self.grid = [list(row) for row in (layout or build_layout())]
        self.height = len(self.grid)
        self.width = len(self.grid[0])

        # Validate rectangular shape.
        for row in self.grid:
            assert len(row) == self.width, "Maze rows must be equal length"

        self.coins = set()
        self.spawn_cells = []
        self.teleporters = []
        self.player_start = None
        self.door = None

        for r in range(self.height):
            for c in range(self.width):
                ch = self.grid[r][c]
                if ch == COIN:
                    self.coins.add((c, r))
                elif ch == SPAWN:
                    self.spawn_cells.append((c, r))
                elif ch == TELEPORT:
                    self.teleporters.append((c, r))
                elif ch == PLAYER:
                    self.player_start = (c, r)
                elif ch == DOOR:
                    self.door = (c, r)

        assert self.player_start is not None, "Maze needs a player start 'P'"
        assert len(self.teleporters) == 2, "Maze needs exactly two teleporters"
        assert self.spawn_cells, "Maze needs a spawn room"

        # Power-up cherries: claim one coin cell near each corner.
        self.cherries = set()
        self.corner_cells = []      # all four corner-most cells (scatter targets)
        self._place_cherries(cherry_count)

        self.coins_total = len(self.coins)
        # Cell just above the door — where freshly spawned enemies head first.
        self.spawn_exit = (self.door[0], self.door[1] - 1) if self.door else self.player_start

    def _place_cherries(self, count):
        """Find the coin nearest each corner; turn the first `count` into cherries.

        All four corner cells are kept in ``self.corner_cells`` as stable scatter
        targets for the shy enemies (even ones that don't become cherries).
        """
        corners = [(1, 1), (self.width - 2, 1),
                   (1, self.height - 2), (self.width - 2, self.height - 2)]
        available = set(self.coins)
        for corner in corners:
            if not available:
                break
            best = min(available, key=lambda cell:
                       abs(cell[0] - corner[0]) + abs(cell[1] - corner[1]))
            available.discard(best)
            self.corner_cells.append(best)
        for cell in self.corner_cells[:count]:
            self.coins.discard(cell)
            self.cherries.add(cell)

    # --- tile queries ---
    def char(self, col, row):
        if 0 <= row < self.height and 0 <= col < self.width:
            return self.grid[row][col]
        return WALL

    def passable(self, col, row, is_enemy=False):
        ch = self.char(col, row)
        return ch in (_ENEMY_PASSABLE if is_enemy else _PLAYER_PASSABLE)

    def is_teleporter(self, col, row):
        return (col, row) in self.teleporters

    def teleport_target(self, col, row):
        """Given one teleporter cell, return the other one."""
        for t in self.teleporters:
            if t != (col, row):
                return t
        return (col, row)

    # --- coins ---
    def has_coin(self, col, row):
        return (col, row) in self.coins

    def eat_coin(self, col, row):
        """Remove a coin if present; return True if one was eaten."""
        if (col, row) in self.coins:
            self.coins.discard((col, row))
            return True
        return False

    @property
    def coins_remaining(self):
        return len(self.coins)

    # --- cherries (power-ups) ---
    def has_cherry(self, col, row):
        return (col, row) in self.cherries

    def eat_cherry(self, col, row):
        """Remove a cherry if present; return True if one was eaten."""
        if (col, row) in self.cherries:
            self.cherries.discard((col, row))
            return True
        return False

    @property
    def cherries_remaining(self):
        return len(self.cherries)

    # --- pathfinding (BFS) ---
    def neighbors(self, col, row, is_enemy=False):
        """Passable 4-neighbours, plus the paired teleporter as a shortcut."""
        result = []
        for dc, dr in ((0, -1), (0, 1), (-1, 0), (1, 0)):
            nc, nr = col + dc, row + dr
            if self.passable(nc, nr, is_enemy):
                result.append((nc, nr))
        if self.is_teleporter(col, row):
            result.append(self.teleport_target(col, row))
        return result

    def next_step_toward(self, start, goal, is_enemy=True):
        """Return the first cell on a shortest path from start to goal.

        Returns ``start`` if already there or no path exists.
        """
        if start == goal:
            return start
        prev = {start: None}
        q = deque([start])
        while q:
            cur = q.popleft()
            if cur == goal:
                break
            for nxt in self.neighbors(cur[0], cur[1], is_enemy):
                if nxt not in prev:
                    prev[nxt] = cur
                    q.append(nxt)
        if goal not in prev:
            return start
        # Walk back from goal to the cell right after start.
        node = goal
        while prev[node] is not None and prev[node] != start:
            node = prev[node]
        return node
