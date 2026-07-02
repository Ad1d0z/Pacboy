"""Pacboy — a Pac-Man-style maze game.

Enter your name, then move with the arrow keys or WASD. Collect every coin to
win and rack up points; eat a cherry to turn the enemies blue and hunt them for
bonus points. Avoid the enemies that emerge from the central spawn room (never
more than five at once). Use the teleporters on the left and right edges to warp
across the maze. Touching an enemy costs a life; lose all three and it's game
over. Win or lose, your score is saved to a persistent high-score table.

Run:  python main.py
"""

import math

import pygame

import settings as S
import scoreboard
import sound
from maze import Maze, WALL, TELEPORT, DOOR, SPAWN, COIN
from entities import Player, Enemy

# Game states
(INTRO, ENTER_NAME, CHOOSE_DIFFICULTY, PLAYING, LIFE_LOST, LEVEL_CLEAR,
 GAME_OVER, WIN) = (
    "intro", "enter_name", "choose_difficulty", "playing", "life_lost",
    "level_clear", "game_over", "win")


class Game:
    def __init__(self):
        pygame.init()
        sound.init()
        pygame.display.set_caption("Pacboy")
        self.maze = Maze()
        self.width_px = self.maze.width * S.TILE
        self.height_px = self.maze.height * S.TILE
        self.screen = pygame.display.set_mode(
            (self.width_px, self.height_px + S.HUD_HEIGHT))
        self.clock = pygame.time.Clock()
        self.font = pygame.font.SysFont("consolas", 22, bold=True)
        self.big_font = pygame.font.SysFont("consolas", 48, bold=True)
        self.small_font = pygame.font.SysFont("consolas", 16)
        self.player_name = ""
        self.name_input = ""
        self.scores = scoreboard.load_scores()
        self.last_entry = None          # the player's most recent saved result
        self.diff_index = S.DIFFICULTY_ORDER.index("MEDIUM")
        self.difficulty = S.DIFFICULTY_ORDER[self.diff_index]
        self.setup_hud_loop()           # decorative mascot animation
        self.new_run()                  # build a world to sit behind the menus
        self.intro_t = 0                # startup zoom-into-arcade timer
        self.state = INTRO              # open with the arcade intro

    # --- lifecycle ---
    def compute_params(self):
        """Derive this level's tuning from the chosen difficulty + level."""
        p = S.DIFFICULTIES[self.difficulty]
        spawn = max(p["min_spawn"],
                    p["spawn_interval"] - (self.level - 1) * p["spawn_step"])
        speed = 4 if self.level >= p["speed_bump_level"] else p["enemy_speed"]
        return {"spawn_interval": spawn, "enemy_speed": speed,
                "power_ms": p["power_ms"], "cherry_count": p["cherry_count"]}

    def new_run(self):
        """Start a brand-new run at level 1 with the current difficulty."""
        self.level = 1
        self.score = 0
        self.elapsed_ms = 0             # game clock (counts up during play)
        self.lives = S.DIFFICULTIES[self.difficulty]["lives"]
        self.params = self.compute_params()
        self.reset_world()

    def next_level(self):
        """Advance to a fresh, harder maze; keep score, lives and the clock."""
        self.level += 1
        self.params = self.compute_params()
        self.reset_world()
        sound.play("next")

    def reset_world(self):
        """Rebuild the maze/entities for the current level (score etc. kept)."""
        self.maze = Maze(cherry_count=self.params["cherry_count"])
        self.player = Player(self.maze)
        self.enemies = []
        self.spawn_timer = 0
        self.spawn_index = 0
        self.power_timer = 0        # >0 while a cherry is active
        self.dead_timers = []       # countdowns for killed enemies to respawn
        self.kill_chain = 0         # consecutive ghosts eaten this power window
        self.state = PLAYING
        self.state_timer = 0

    # Backwards-compatible alias.
    reset_game = new_run

    def start_game(self):
        """Begin a fresh run using the typed name and chosen difficulty."""
        self.player_name = (self.name_input.strip() or "Player")[:S.MAX_NAME_LEN]
        self.difficulty = S.DIFFICULTY_ORDER[self.diff_index]
        self.new_run()
        sound.play("start")

    def on_game_end(self):
        """Record the finished run into the persistent high-score table."""
        self.scores, self.last_entry = scoreboard.add_score(
            self.player_name, self.score, self.elapsed_ms,
            level=self.level, difficulty=self.difficulty)

    def reset_positions(self):
        """After losing a life: send the player home and clear the maze."""
        self.player.reset()
        self.enemies = []
        self.dead_timers = []
        self.power_timer = 0
        self.spawn_timer = 0

    # --- enemy spawning ---
    def spawn_one(self):
        """Release one enemy from the spawn room if under the active cap."""
        if len(self.enemies) >= S.MAX_ENEMIES:
            return
        col, row = self.maze.spawn_cells[
            self.spawn_index % len(self.maze.spawn_cells)]
        behavior, color = S.ENEMY_TYPES[self.spawn_index % len(S.ENEMY_TYPES)]
        corners = self.maze.corner_cells or [self.maze.player_start]
        corner = corners[self.spawn_index % len(corners)]
        self.spawn_index += 1
        self.enemies.append(Enemy(
            self.maze, col, row, color, behavior=behavior,
            base_speed=self.params["enemy_speed"], scatter_corner=corner))

    def try_spawn_enemy(self, dt):
        if len(self.enemies) >= S.MAX_ENEMIES:
            return
        self.spawn_timer += dt
        if self.spawn_timer >= self.params["spawn_interval"]:
            self.spawn_timer = 0
            self.spawn_one()

    # --- input ---
    def handle_input(self, event):
        if event.type != pygame.KEYDOWN:
            return
        if self.state == INTRO:
            self.state = ENTER_NAME     # any key skips the intro
            return
        if self.state == ENTER_NAME:
            self.handle_name_input(event)
            return
        if self.state == CHOOSE_DIFFICULTY:
            self.handle_difficulty_input(event)
            return
        if event.key == pygame.K_ESCAPE:
            self.running = False
        elif event.key == pygame.K_r and self.state in (WIN, GAME_OVER):
            self.state = CHOOSE_DIFFICULTY      # play again (name kept)
        elif self.state == PLAYING and event.key in S.KEYS_UP:
            self.player.next_direction = S.UP
        elif self.state == PLAYING and event.key in S.KEYS_DOWN:
            self.player.next_direction = S.DOWN
        elif self.state == PLAYING and event.key in S.KEYS_LEFT:
            self.player.next_direction = S.LEFT
        elif self.state == PLAYING and event.key in S.KEYS_RIGHT:
            self.player.next_direction = S.RIGHT

    def handle_name_input(self, event):
        if event.key == pygame.K_ESCAPE:
            self.running = False
        elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            self.player_name = (self.name_input.strip() or "Player")[:S.MAX_NAME_LEN]
            self.state = CHOOSE_DIFFICULTY
        elif event.key == pygame.K_BACKSPACE:
            self.name_input = self.name_input[:-1]
        else:
            ch = event.unicode
            if (ch and (ch.isalnum() or ch in " -_")
                    and len(self.name_input) < S.MAX_NAME_LEN):
                self.name_input += ch

    def handle_difficulty_input(self, event):
        n = len(S.DIFFICULTY_ORDER)
        if event.key == pygame.K_ESCAPE:
            self.running = False
        elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            self.start_game()
        elif event.key in S.KEYS_UP or event.key in S.KEYS_LEFT:
            self.diff_index = (self.diff_index - 1) % n
        elif event.key in S.KEYS_DOWN or event.key in S.KEYS_RIGHT:
            self.diff_index = (self.diff_index + 1) % n

    # --- update ---
    def update(self, dt):
        self.tick_hud(dt)               # decorative HUD mascot (all states)

        if self.state == INTRO:
            self.intro_t += dt
            if self.intro_t >= S.INTRO_DURATION_MS:
                self.state = ENTER_NAME
            return

        # Game clock runs through active play (incl. the brief pauses).
        if self.state in (PLAYING, LIFE_LOST, LEVEL_CLEAR):
            self.elapsed_ms += dt

        if self.state == LIFE_LOST:
            self.state_timer -= dt
            if self.state_timer <= 0:
                self.state = PLAYING
            return
        if self.state == LEVEL_CLEAR:
            self.state_timer -= dt
            if self.state_timer <= 0:
                self.next_level()
            return
        if self.state != PLAYING:
            return

        self.player.update(dt)
        if self.maze.eat_coin(self.player.col, self.player.row):
            self.score += S.COIN_POINTS
            sound.play("chomp")
        if self.maze.eat_cherry(self.player.col, self.player.row):
            self.power_timer = self.params["power_ms"]
            self.kill_chain = 0
            self.score += S.CHERRY_POINTS
            sound.play("cherry")

        if self.maze.coins_remaining == 0:
            # Maze cleared — advance to the next (harder) level.
            self.state = LEVEL_CLEAR
            self.state_timer = S.LEVEL_CLEAR_PAUSE_MS
            sound.play("level")
            return

        # Power countdown + frightened state for this frame.
        if self.power_timer > 0:
            self.power_timer = max(0, self.power_timer - dt)
        powered = self.power_timer > 0

        # Respawn previously killed enemies once their delay elapses.
        if self.dead_timers:
            self.dead_timers = [t - dt for t in self.dead_timers]
            ready = [t for t in self.dead_timers if t <= 0]
            self.dead_timers = [t for t in self.dead_timers if t > 0]
            for _ in ready:
                self.spawn_one()

        self.try_spawn_enemy(dt)
        for enemy in self.enemies:
            enemy.frightened = powered
            enemy.aim(self.player, dt)
            enemy.update(dt)

        touched = self.check_collision()
        if touched:
            if powered:
                # Eat the enemies; score escalates per ghost in this window.
                for enemy in touched:
                    self.enemies.remove(enemy)
                    self.dead_timers.append(S.ENEMY_RESPAWN_MS)
                    self.score += S.GHOST_POINTS * (2 ** min(self.kill_chain, 3))
                    self.kill_chain += 1
                sound.play("ghost")
            else:
                self.lives -= 1
                sound.play("death")
                if self.lives <= 0:
                    self.state = GAME_OVER
                    self.on_game_end()
                else:
                    self.reset_positions()
                    self.state = LIFE_LOST
                    self.state_timer = S.LIFE_LOST_PAUSE_MS

    def check_collision(self):
        """Return the list of enemies currently overlapping the player."""
        hit_radius = S.TILE * 0.55
        px, py = self.player.center
        hits = []
        for enemy in self.enemies:
            ex, ey = enemy.center
            if math.hypot(px - ex, py - ey) < hit_radius:
                hits.append(enemy)
        return hits

    # --- rendering ---
    def draw(self):
        if self.state == INTRO:
            self.draw_intro()
            pygame.display.flip()
            return
        self.screen.fill(S.COLOR_BG)
        self.draw_maze()
        self.draw_player()
        for enemy in self.enemies:
            self.draw_enemy(enemy)
        self.draw_hud()
        if self.state == ENTER_NAME:
            self.draw_name_entry()
        elif self.state == CHOOSE_DIFFICULTY:
            self.draw_difficulty()
        elif self.state == LEVEL_CLEAR:
            self.draw_level_clear()
        elif self.state == GAME_OVER:
            self.draw_end_screen("GAME OVER", (255, 90, 90))
        elif self.state == WIN:
            self.draw_end_screen("YOU WIN!", (120, 255, 120))
        pygame.display.flip()

    # --- startup intro: zoom into an arcade cabinet ---
    def draw_intro(self):
        w, h = self.screen.get_size()
        scene = pygame.Surface((w, h))
        fx, fy, sw, sh = self.render_cabinet(scene, w, h)
        p = min(1.0, self.intro_t / S.INTRO_DURATION_MS)
        eased = p ** S.INTRO_EASE
        s_end = max(w / sw, h / sh)
        s = 1.0 + (s_end - 1.0) * eased
        scaled = pygame.transform.scale(scene, (max(1, int(w * s)), max(1, int(h * s))))
        self.screen.fill((0, 0, 0))
        self.screen.blit(scaled, (int(w / 2 - fx * s), int(h / 2 - fy * s)))
        if p < 0.85:
            hint = self.small_font.render("press any key to skip", True,
                                          S.COLOR_HUD_TEXT)
            self.screen.blit(hint, hint.get_rect(center=(w // 2, h - 16)))

    def render_cabinet(self, scene, w, h):
        """Draw the arcade cabinet onto `scene`; return its screen-rect focus."""
        scene.fill((8, 8, 16))
        cx = w // 2

        body = pygame.Rect(cx - 135, 64, 270, 540)
        pygame.draw.rect(scene, (44, 32, 96), body, border_radius=26)
        pygame.draw.rect(scene, S.COLOR_WALL_EDGE, body, width=3, border_radius=26)

        # Marquee.
        marquee = pygame.Rect(cx - 120, 74, 240, 46)
        pygame.draw.rect(scene, (12, 12, 28), marquee, border_radius=8)
        mt = self.font.render("PACBOY", True, S.COLOR_PLAYER)
        scene.blit(mt, mt.get_rect(center=marquee.center))

        # Monitor bezel + screen (this is the zoom focus).
        bezel = pygame.Rect(cx - 118, 134, 236, 200)
        pygame.draw.rect(scene, (10, 10, 10), bezel, border_radius=12)
        pygame.draw.rect(scene, S.COLOR_TELEPORT, bezel, width=2, border_radius=12)
        screen_rect = bezel.inflate(-16, -16)
        pygame.draw.rect(scene, (0, 0, 0), screen_rect)
        self._draw_cabinet_screen(scene, screen_rect)

        # Slanted control panel with joystick + buttons.
        panel = pygame.Rect(cx - 130, 348, 260, 64)
        pygame.draw.rect(scene, (60, 44, 120), panel, border_radius=10)
        pygame.draw.circle(scene, (20, 20, 20), (cx - 56, 388), 11)
        pygame.draw.line(scene, (190, 190, 190), (cx - 56, 388), (cx - 56, 368), 5)
        pygame.draw.circle(scene, (220, 60, 60), (cx - 56, 366), 7)
        for i, bx in enumerate((cx + 20, cx + 54, cx + 88)):
            col = (230, 80, 80) if i % 2 == 0 else (90, 200, 90)
            pygame.draw.circle(scene, col, (bx, 386), 9)

        # Coin slot + label, then legs.
        pygame.draw.rect(scene, (10, 10, 20), pygame.Rect(cx - 12, 440, 24, 8))
        ic = self.small_font.render("INSERT COIN", True, S.COLOR_COIN)
        scene.blit(ic, ic.get_rect(center=(cx, 470)))
        for lx in (cx - 132, cx + 102):
            pygame.draw.rect(scene, (28, 20, 64), pygame.Rect(lx, 600, 30, 34))

        return (screen_rect.centerx, screen_rect.centery,
                screen_rect.width, screen_rect.height)

    def _draw_cabinet_screen(self, scene, rect):
        """The little game preview shown on the cabinet's monitor."""
        title = self.font.render("PACBOY", True, S.COLOR_PLAYER)
        scene.blit(title, title.get_rect(center=(rect.centerx, rect.top + 28)))

        row_y = rect.centery + 28
        travel = min(1.0, self.intro_t / S.INTRO_DURATION_MS)
        mx = rect.left + 16 + travel * (rect.width - 32)
        for i in range(7):
            dx = rect.left + 22 + i * 28
            if dx > mx:
                pygame.draw.circle(scene, S.COLOR_COIN, (int(dx), row_y), 3)
        # Mascot chomping rightward.
        r = 9
        pygame.draw.circle(scene, S.COLOR_PLAYER, (int(mx), row_y), r)
        opening = 0.18 + 0.22 * abs(math.sin(self.intro_t * 0.02))
        p1 = (mx + r * math.cos(-opening), row_y + r * math.sin(-opening))
        p2 = (mx + r * math.cos(opening), row_y + r * math.sin(opening))
        pygame.draw.polygon(scene, (0, 0, 0), [(mx, row_y), p1, p2])
        # A trailing ghost.
        gx = mx - 34
        if gx > rect.left + 4:
            self._draw_mini_ghost(int(gx), row_y, S.ENEMY_TYPES[0][1])

    def draw_maze(self):
        t = S.TILE
        for r in range(self.maze.height):
            for c in range(self.maze.width):
                ch = self.maze.char(c, r)
                x, y = c * t, r * t
                if ch == WALL:
                    rect = pygame.Rect(x + 2, y + 2, t - 4, t - 4)
                    pygame.draw.rect(self.screen, self.maze.wall_color, rect,
                                     border_radius=6)
                    pygame.draw.rect(self.screen, self.maze.wall_edge_color, rect,
                                     width=2, border_radius=6)
                elif ch == TELEPORT:
                    pygame.draw.rect(self.screen, S.COLOR_TELEPORT,
                                     pygame.Rect(x + 3, y + 3, t - 6, t - 6),
                                     border_radius=8)
                elif ch == DOOR:
                    pygame.draw.rect(self.screen, S.COLOR_DOOR,
                                     pygame.Rect(x + 4, y + t // 2 - 2, t - 8, 4))
                elif ch == SPAWN:
                    pygame.draw.rect(self.screen, (20, 20, 40),
                                     pygame.Rect(x, y, t, t))
                if self.maze.has_coin(c, r):
                    pygame.draw.circle(self.screen, S.COLOR_COIN,
                                       (x + t // 2, y + t // 2), 3)
                elif self.maze.has_cherry(c, r):
                    self.draw_cherry(x + t // 2, y + t // 2)

    def draw_cherry(self, cx, cy):
        # Two red berries with a little green stem.
        pygame.draw.line(self.screen, S.COLOR_CHERRY_STEM,
                         (cx, cy - 6), (cx + 4, cy - 1), 2)
        pygame.draw.circle(self.screen, S.COLOR_CHERRY, (cx - 3, cy + 3), 5)
        pygame.draw.circle(self.screen, S.COLOR_CHERRY, (cx + 4, cy + 4), 5)
        pygame.draw.circle(self.screen, (255, 160, 160), (cx - 5, cy + 1), 1)

    def draw_player(self):
        cx, cy = self.player.center
        radius = S.TILE // 2 - 3
        pygame.draw.circle(self.screen, S.COLOR_PLAYER, (cx, cy), radius)
        # Mouth wedge facing the direction of travel.
        dc, dr = self.player.direction
        if (dc, dr) != S.NONE:
            base = math.atan2(dr, dc)
            half = 0.5
            p1 = (cx + radius * math.cos(base - half),
                  cy + radius * math.sin(base - half))
            p2 = (cx + radius * math.cos(base + half),
                  cy + radius * math.sin(base + half))
            pygame.draw.polygon(self.screen, S.COLOR_BG, [(cx, cy), p1, p2])

    def draw_enemy(self, enemy):
        cx, cy = enemy.center
        radius = S.TILE // 2 - 3
        color = enemy.color
        if enemy.frightened:
            # Blue while killable; flash white in the final stretch of power mode.
            flashing = (self.power_timer <= S.POWER_FLASH_MS
                        and (self.power_timer // 200) % 2 == 0)
            color = S.COLOR_FRIGHTENED_FLASH if flashing else S.COLOR_FRIGHTENED
        body = pygame.Rect(cx - radius, cy - radius, radius * 2, radius * 2)
        pygame.draw.circle(self.screen, color, (cx, cy - 1), radius)
        pygame.draw.rect(self.screen, color,
                         pygame.Rect(body.left, cy, radius * 2, radius))
        # Eyes
        for ex in (cx - radius // 2, cx + radius // 2):
            pygame.draw.circle(self.screen, (255, 255, 255), (ex, cy - 2), 4)
            pygame.draw.circle(self.screen, (20, 20, 60), (ex, cy - 2), 2)

    @staticmethod
    def format_time(ms):
        total = ms // 1000
        return f"{total // 60:02d}:{total % 60:02d}"

    # --- decorative HUD mascot ---
    def setup_hud_loop(self):
        """Precompute the rectangular loop the HUD mascot runs around."""
        m = S.HUD_LANE_MARGIN
        self.hud_left = m
        self.hud_right = self.width_px - m
        self.hud_top = self.height_px + m
        self.hud_bottom = self.height_px + S.HUD_HEIGHT - m
        w = self.hud_right - self.hud_left
        h = self.hud_bottom - self.hud_top
        # Clockwise segments: (length, start_xy, direction_xy).
        self._hud_segs = [
            (w, (self.hud_left, self.hud_top), (1, 0)),    # top, →
            (h, (self.hud_right, self.hud_top), (0, 1)),   # right, ↓
            (w, (self.hud_right, self.hud_bottom), (-1, 0)),  # bottom, ←
            (h, (self.hud_left, self.hud_bottom), (0, -1)),   # left, ↑
        ]
        self.hud_perimeter = 2 * (w + h)
        n = max(1, int(self.hud_perimeter // S.HUD_DOT_SPACING))
        step = self.hud_perimeter / n
        self.hud_dot_dist = [i * step for i in range(n)]
        self.hud_d = 0.0
        self.hud_lap_eaten = set()
        self.hud_chomp = 0.0

    def hud_perimeter_pos(self, d):
        """Map a loop distance to (x, y, direction) around the HUD border."""
        d %= self.hud_perimeter
        for length, (sx, sy), (dx, dy) in self._hud_segs:
            if d <= length:
                return sx + dx * d, sy + dy * d, (dx, dy)
            d -= length
        return self.hud_left, self.hud_top, (1, 0)

    def tick_hud(self, dt):
        """Advance the decorative mascot; runs every frame in every state."""
        self.hud_d += S.HUD_MASCOT_SPEED * dt
        if self.hud_d >= self.hud_perimeter:
            self.hud_d -= self.hud_perimeter
            self.hud_lap_eaten.clear()   # dots refill each lap
        for i, dd in enumerate(self.hud_dot_dist):
            if dd <= self.hud_d:
                self.hud_lap_eaten.add(i)
        self.hud_chomp += dt

    def draw_hud_mascot(self):
        # Dot trail not yet eaten this lap.
        for i, dd in enumerate(self.hud_dot_dist):
            if i in self.hud_lap_eaten:
                continue
            x, y, _ = self.hud_perimeter_pos(dd)
            pygame.draw.circle(self.screen, S.COLOR_COIN,
                               (int(x), int(y)), S.HUD_DOT_RADIUS)
        # Ghost trailing behind Pac-Boy.
        gx, gy, _ = self.hud_perimeter_pos(self.hud_d - S.HUD_GHOST_GAP)
        self._draw_mini_ghost(int(gx), int(gy), S.ENEMY_TYPES[0][1])
        # Pac-Boy with a chomping mouth facing the travel direction.
        px, py, (dx, dy) = self.hud_perimeter_pos(self.hud_d)
        self._draw_mini_pac(int(px), int(py), dx, dy)

    def _draw_mini_pac(self, cx, cy, dx, dy):
        r = S.HUD_MASCOT_RADIUS
        pygame.draw.circle(self.screen, S.COLOR_PLAYER, (cx, cy), r)
        opening = 0.18 + 0.22 * abs(math.sin(self.hud_chomp * 0.012))
        base = math.atan2(dy, dx)
        p1 = (cx + r * math.cos(base - opening), cy + r * math.sin(base - opening))
        p2 = (cx + r * math.cos(base + opening), cy + r * math.sin(base + opening))
        pygame.draw.polygon(self.screen, (15, 15, 25), [(cx, cy), p1, p2])

    def _draw_mini_ghost(self, cx, cy, color):
        r = S.HUD_MASCOT_RADIUS
        pygame.draw.circle(self.screen, color, (cx, cy - 1), r)
        pygame.draw.rect(self.screen, color, pygame.Rect(cx - r, cy - 1, 2 * r, r))
        for ex in (cx - r // 2, cx + r // 2):
            pygame.draw.circle(self.screen, (255, 255, 255), (ex, cy - 1), 2)

    def draw_hud(self):
        y0 = self.height_px
        pygame.draw.rect(self.screen, (15, 15, 25),
                         pygame.Rect(0, y0, self.width_px, S.HUD_HEIGHT))
        self.draw_hud_mascot()

        # Top line: Lives / Score / Time (inset clear of the mascot loop).
        lives = f"Lives: {self.lives}"
        score = f"Score: {self.score}"
        clock = f"Time: {self.format_time(self.elapsed_ms)}"
        self.screen.blit(self.font.render(lives, True, S.COLOR_HUD_TEXT),
                         (26, y0 + 20))
        self.screen.blit(self.font.render(score, True, S.COLOR_PLAYER),
                         (self.width_px // 2 - 90, y0 + 20))
        self.screen.blit(self.font.render(clock, True, S.COLOR_HUD_TEXT),
                         (self.width_px - 150, y0 + 20))

        # Second line: Level/Difficulty / Coins / Cherries / Enemies / POWER.
        lvl = f"Lv{self.level} {self.difficulty}"
        coins = f"Coins:{self.maze.coins_total - self.maze.coins_remaining}/{self.maze.coins_total}"
        cherries = f"Cherry:{self.maze.cherries_remaining}"
        foes = f"Foes:{len(self.enemies)}/{S.MAX_ENEMIES}"
        self.screen.blit(self.small_font.render(lvl, True, S.COLOR_TELEPORT),
                         (26, y0 + 50))
        self.screen.blit(self.small_font.render(coins, True, S.COLOR_HUD_TEXT),
                         (132, y0 + 50))
        self.screen.blit(self.small_font.render(cherries, True, S.COLOR_CHERRY),
                         (252, y0 + 50))
        self.screen.blit(self.small_font.render(foes, True, S.COLOR_HUD_TEXT),
                         (360, y0 + 50))
        if self.power_timer > 0:
            label = self.small_font.render(
                f"POWER {self.power_timer / 1000:0.1f}s", True,
                S.COLOR_FRIGHTENED_FLASH)
            self.screen.blit(label, (self.width_px - 120, y0 + 50))

    # --- overlay helpers ---
    def _dim_background(self):
        overlay = pygame.Surface((self.width_px, self.height_px), pygame.SRCALPHA)
        overlay.fill(S.COLOR_OVERLAY)
        self.screen.blit(overlay, (0, 0))

    def _blit_center(self, surf, cy):
        self.screen.blit(surf, surf.get_rect(center=(self.width_px // 2, cy)))

    def _draw_score_table(self, top_y):
        """Render the high-score list; highlight the player's latest entry."""
        self._blit_center(self.font.render("HIGH SCORES", True, S.COLOR_TELEPORT),
                          top_y)
        y = top_y + 28
        if not self.scores:
            self._blit_center(
                self.small_font.render("(no scores yet)", True, S.COLOR_HUD_TEXT), y)
            return
        for i, e in enumerate(self.scores):
            mine = e is self.last_entry
            color = S.COLOR_PLAYER if mine else S.COLOR_HUD_TEXT
            name = str(e.get("name", "?"))[:10]
            diff = str(e.get("difficulty", ""))[:4]
            line = (f"{i + 1:2d}. {name:<10}{e.get('score', 0):>6}  "
                    f"Lv{e.get('level', 1):<2} {diff:<4} {self.format_time(e.get('time_ms', 0))}")
            self._blit_center(self.small_font.render(line, True, color), y)
            y += 20

    def draw_name_entry(self):
        self._dim_background()
        self._blit_center(self.big_font.render("PACBOY", True, S.COLOR_PLAYER), 70)
        self._blit_center(
            self.font.render("Enter your name:", True, S.COLOR_HUD_TEXT), 140)
        # Typed name with a blinking cursor.
        cursor = "_" if (pygame.time.get_ticks() // 500) % 2 == 0 else " "
        box = self.big_font.render(self.name_input + cursor, True, S.COLOR_COIN)
        self._blit_center(box, 190)
        self._blit_center(
            self.small_font.render("Press ENTER  (then choose difficulty)   -   Esc to quit",
                                   True, S.COLOR_HUD_TEXT), 250)
        self._draw_score_table(310)

    def draw_difficulty(self):
        self._dim_background()
        self._blit_center(
            self.big_font.render("DIFFICULTY", True, S.COLOR_PLAYER), 90)
        y = 180
        for i, name in enumerate(S.DIFFICULTY_ORDER):
            selected = i == self.diff_index
            color = S.COLOR_COIN if selected else S.COLOR_HUD_TEXT
            p = S.DIFFICULTIES[name]
            label = f"{'> ' if selected else '   '}{name}"
            self._blit_center(self.font.render(label, True, color), y)
            detail = (f"{p['lives']} lives    enemies every "
                      f"{p['spawn_interval'] / 1000:.1f}s    power {p['power_ms'] / 1000:.0f}s")
            self._blit_center(self.small_font.render(detail, True, color), y + 24)
            y += 76
        self._blit_center(self.small_font.render(
            f"Player: {self.player_name}    Up/Down to choose, ENTER to start",
            True, S.COLOR_HUD_TEXT), self.height_px - 24)

    def draw_level_clear(self):
        self._dim_background()
        self._blit_center(self.big_font.render(
            f"LEVEL {self.level}", True, S.COLOR_PLAYER), self.height_px // 2 - 28)
        self._blit_center(self.font.render(
            "CLEAR!", True, S.COLOR_COIN), self.height_px // 2 + 24)

    def draw_end_screen(self, title, color):
        self._dim_background()
        self._blit_center(self.big_font.render(title, True, color), 60)
        summary = self.font.render(
            f"{self.player_name}: {self.score} pts   {self.difficulty}  Lv{self.level}   {self.format_time(self.elapsed_ms)}",
            True, S.COLOR_PLAYER)
        self._blit_center(summary, 110)
        self._draw_score_table(160)
        self._blit_center(
            self.small_font.render("Press R to play again   -   Esc to quit",
                                   True, S.COLOR_HUD_TEXT), self.height_px - 24)

    # --- main loop ---
    def run(self):
        self.running = True
        while self.running:
            dt = self.clock.tick(S.FPS)
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.running = False
                self.handle_input(event)
            self.update(dt)
            self.draw()
        pygame.quit()


if __name__ == "__main__":
    Game().run()
