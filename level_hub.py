"""Level 2 - 'Choose a Challenge': five mini games, win ONE to open Level 3."""
import math
import random

import pygame

from core import (Scene, PauseMenu, W, H, GOLD, WHITE, GREEN, BLUE, PURPLE, RED, draw_text, draw_button, draw_dim,
                  draw_hearts, draw_pill, clamp)

HS = W / 1170.0  # hub art is 1170 x 658


def hr(x0, y0, x1, y1):
    return pygame.Rect(round(x0 * HS), round(y0 * HS), round((x1 - x0) * HS), round((y1 - y0) * HS))


DOORS = [
    ("puzzle", (163, 215, 348, 460)),
    ("memory", (348, 215, 522, 460)),
    ("maze", (524, 210, 718, 465)),
    ("math", (720, 215, 892, 460)),
    ("find", (898, 215, 1090, 460)),
]
CHEST = (945, 495, 1135, 615)
PAUSE_HUB = (1085, 10, 1160, 85)


# =========================================================================== HUB
class HubScene(Scene):
    def __init__(self, game):
        super().__init__(game)
        self.pause = PauseMenu()
        self.paused = False
        self.lives = 3
        self.lost = 0
        self.coins = 0
        self.done = set()
        self.toast, self.toast_t = "", 0.0
        self.t = 0.0
        self.finished = False
        game.hub = self

    def say(self, m, t=2.0):
        self.toast, self.toast_t = m, t

    def lose_life(self):
        self.lives -= 1
        self.lost += 1
        self.snd.play("hurt")
        if self.lives <= 0:
            from screens import GameOverScene
            self.game.scene = GameOverScene(self.game, 2)
            return True
        return False

    def start(self, name):
        cls = {"puzzle": Match3, "memory": Memory, "maze": MazeAdventure, "math": MathChallenge,
               "find": FindDifference}[name]
        self.game.scene = cls(self.game, self, name)

    def returned(self, name, won):
        """Called by a mini game when the player leaves it."""
        if won:
            self.done.add(name)
            self.coins += 15
            from screens import CompleteScene      # one win is enough: Level 2 is complete, Level 3 opens
            stars = 3 if self.lost == 0 else (2 if self.lost == 1 else 1)
            self.game.scene = CompleteScene(self.game, 2, stars, self.coins)
            return
        self.game.scene = self

    def handle(self, e):
        if e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE:
            self.paused = not self.paused
            return
        if e.type != pygame.MOUSEBUTTONDOWN or e.button != 1:
            return
        if self.paused:
            act = self.pause.click(e.pos)
            if act == "resume":
                self.paused = False
            elif act == "restart":
                self.game.scene = HubScene(self.game)
            elif act == "home":
                self.game.go_menu()
            return
        if hr(*PAUSE_HUB).collidepoint(e.pos):
            self.paused = True
            return
        for name, box in DOORS:
            if hr(*box).collidepoint(e.pos):
                self.snd.play("click")
                self.start(name)
                return
        if hr(*CHEST).collidepoint(e.pos):
            self.snd.play("bad")
            self.say("Choose a door and win ONE challenge to open Level 3!")

    def update(self, dt):
        self.t += dt
        self.toast_t = max(0, self.toast_t - dt)

    def draw(self, surf):
        A = self.A
        surf.blit(pygame.transform.smoothscale(A.img("bg_hub"), (W, H)), (0, 0))
        # hearts + coins drawn over the artwork so they show the real values
        surf.blit(A.get("plaque_blank", w=hr(105, 20, 296, 80).w, h=hr(105, 20, 296, 80).h), hr(105, 20, 296, 80))
        for i in range(3):
            img = A.get("heart", w=46, dim=(i >= self.lives))
            surf.blit(img, img.get_rect(center=(round((135 + i * 52) * HS), round(50 * HS))))
        surf.blit(A.get("plaque_blank", w=hr(912, 18, 1068, 78).w, h=hr(912, 18, 1068, 78).h), hr(912, 18, 1068, 78))
        surf.blit(A.get("coin_icon", h=66), hr(906, 12, 960, 84).topleft)
        draw_text(surf, "x %d" % self.coins, 36, (round(978 * HS), round(48 * HS)), outline=(70, 35, 10), anchor="midleft")
        # doors that are done
        for name, box in DOORS:
            r = hr(*box)
            if name in self.done:
                c = (r.centerx, r.bottom - 12)
                pygame.draw.circle(surf, (40, 170, 60), c, 28)
                pygame.draw.circle(surf, WHITE, c, 28, 4)
                pygame.draw.lines(surf, WHITE, False, [(c[0] - 12, c[1]), (c[0] - 3, c[1] + 10), (c[0] + 14, c[1] - 10)], 6)
        # cover the old "complete all challenges" sign: one win is enough now
        sr = hr(6, 496, 324, 652)
        surf.blit(A.get("plaque_blank", w=sr.w, h=sr.h), sr)
        draw_text(surf, "Win ONE challenge", 25, (sr.centerx, sr.centery - 15), outline=(70, 35, 10))
        draw_text(surf, "to open Level 3!", 25, (sr.centerx, sr.centery + 14), outline=(70, 35, 10))
        if self.toast_t > 0:
            draw_text(surf, self.toast, 38, (W // 2, H - 40))
        if self.paused:
            self.pause.draw(surf)


# =========================================================================== mini game base
class Mini(Scene):
    TITLE = ""

    def __init__(self, game, hub, name):
        super().__init__(game)
        self.hub, self.name = hub, name
        self.state = "play"  # play / won / lost
        self.t = 0.0
        self.back = pygame.Rect(18, 18, 130, 60)
        self.again = pygame.Rect(W // 2 - 150, 430, 300, 70)
        self.cont = pygame.Rect(W // 2 - 150, 430, 300, 70)
        self.setup()

    def setup(self):
        pass

    # ----- shared background
    _bg = None

    def background(self, surf):
        if Mini._bg is None:
            img = self.A.img("bg_menu_clean").convert()   # bright daylight scene, same as the menu
            small = pygame.transform.smoothscale(img, (64, 36))
            big = pygame.transform.smoothscale(small, (W, H))
            shade = pygame.Surface((W, H), pygame.SRCALPHA)
            shade.fill((255, 244, 214, 70))
            big.blit(shade, (0, 0))
            Mini._bg = big
        surf.blit(Mini._bg, (0, 0))
        A = self.A
        tp = A.get("plaque_blank", w=420, h=78)
        surf.blit(tp, tp.get_rect(midtop=(W // 2, 12)))
        draw_text(surf, self.TITLE, 40, (W // 2, 50), outline=(70, 35, 10))
        draw_button(surf, self.back, "Back", BLUE, 28)
        hp = A.get("plaque_blank", w=210, h=62)
        surf.blit(hp, (W - 240, 22))
        draw_hearts(surf, A, self.hub.lives, W - 240 + 22, 29, 38, gap=8)

    def win(self):
        if self.state == "play":
            self.state = "won"
            self.snd.play("win")

    def lose(self):
        if self.state == "play":
            self.state = "lost"
            if self.hub.lose_life():
                self.state = "dead"

    def handle(self, e):
        if e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE:
            self.hub.returned(self.name, False)
            return
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            if self.state == "won":
                if self.cont.collidepoint(e.pos):
                    self.hub.returned(self.name, True)
                return
            if self.state == "lost":
                if self.again.collidepoint(e.pos):
                    self.game.scene = type(self)(self.game, self.hub, self.name)
                elif self.back.collidepoint(e.pos):
                    self.hub.returned(self.name, False)
                return
            if self.back.collidepoint(e.pos):
                self.hub.returned(self.name, False)
                return
            self.click(e.pos)
        elif e.type == pygame.KEYDOWN and self.state == "play":
            self.key(e.key)

    def click(self, pos):
        pass

    def key(self, k):
        pass

    def overlay(self, surf):
        if self.state == "won":
            draw_dim(surf, 150)
            draw_text(surf, "Great job!", 80, (W // 2, 300), color=GOLD)
            surf.blit(self.A.get("star_gold", w=110), (W // 2 - 55, 340))
            draw_button(surf, self.cont, "Continue", GREEN)
        elif self.state == "lost":
            draw_dim(surf, 150)
            draw_text(surf, self.lose_text(), 56, (W // 2, 330), color=(255, 120, 120))
            draw_button(surf, self.again, "Try again", PURPLE)

    def lose_text(self):
        return "Oh no!"


# =========================================================================== 1) Puzzle Match 3
GEM_COLORS = [(230, 40, 60), (40, 200, 80), (50, 120, 240), (170, 70, 220), (250, 200, 40)]


def draw_gem(surf, kind, rect):
    c = GEM_COLORS[kind]
    cx, cy = rect.center
    r = rect.w // 2 - 7
    dark = tuple(int(v * 0.55) for v in c)
    light = tuple(min(255, int(v * 0.5 + 130)) for v in c)
    if kind == 0:  # ruby: diamond
        pts = [(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)]
    elif kind == 1:  # emerald: hexagon
        pts = [(cx + r * math.cos(a), cy + r * math.sin(a)) for a in [i * math.pi / 3 for i in range(6)]]
    elif kind == 2:  # sapphire: octagon
        pts = [(cx + r * math.cos(a), cy + r * math.sin(a)) for a in [math.pi / 8 + i * math.pi / 4 for i in range(8)]]
    elif kind == 3:  # amethyst: triangle-ish kite
        pts = [(cx, cy - r), (cx + r, cy + r * 0.6), (cx - r, cy + r * 0.6)]
    else:  # topaz: square
        pts = [(cx - r, cy - r), (cx + r, cy - r), (cx + r, cy + r), (cx - r, cy + r)]
    pygame.draw.polygon(surf, dark, [(x, y + 3) for x, y in pts])
    pygame.draw.polygon(surf, c, pts)
    pygame.draw.polygon(surf, light, pts, 3)
    pygame.draw.ellipse(surf, (255, 255, 255), (cx - r // 2, cy - r // 2 - 2, r // 2, r // 3))


class Match3(Mini):
    TITLE = "Puzzle Match 3"
    N = 6
    CELL = 80
    GOAL = 400
    MOVES = 14

    def setup(self):
        self.rnd = random.Random()
        self.score = 0
        self.moves = self.MOVES
        self.sel = None
        self.phase = "idle"
        self.timer = 0.0
        self.user_swap = None
        self.ox = (W - self.N * self.CELL) // 2
        self.oy = 120
        while True:
            self.g = [[self.rnd.randrange(5) for _ in range(self.N)] for _ in range(self.N)]
            if not self.matches() and self.has_move():
                break

    def matches(self):
        g, n = self.g, self.N
        out = set()
        for r in range(n):
            for c in range(n - 2):
                if g[r][c] is not None and g[r][c] == g[r][c + 1] == g[r][c + 2]:
                    out |= {(r, c), (r, c + 1), (r, c + 2)}
        for c in range(n):
            for r in range(n - 2):
                if g[r][c] is not None and g[r][c] == g[r + 1][c] == g[r + 2][c]:
                    out |= {(r, c), (r + 1, c), (r + 2, c)}
        return out

    def has_move(self):
        n = self.N
        for r in range(n):
            for c in range(n):
                for dr, dc in ((0, 1), (1, 0)):
                    r2, c2 = r + dr, c + dc
                    if r2 < n and c2 < n:
                        self.g[r][c], self.g[r2][c2] = self.g[r2][c2], self.g[r][c]
                        ok = bool(self.matches())
                        self.g[r][c], self.g[r2][c2] = self.g[r2][c2], self.g[r][c]
                        if ok:
                            return True
        return False

    def cell_at(self, pos):
        c = (pos[0] - self.ox) // self.CELL
        r = (pos[1] - self.oy) // self.CELL
        if 0 <= r < self.N and 0 <= c < self.N:
            return int(r), int(c)
        return None

    def click(self, pos):
        if self.phase != "idle":
            return
        cell = self.cell_at(pos)
        if not cell:
            self.sel = None
            return
        if self.sel is None:
            self.sel = cell
            self.snd.play("click")
            return
        (r, c), (r2, c2) = self.sel, cell
        if abs(r - r2) + abs(c - c2) == 1:
            self.g[r][c], self.g[r2][c2] = self.g[r2][c2], self.g[r][c]
            self.user_swap = ((r, c), (r2, c2))
            self.phase = "check"
            self.timer = 0.18
            self.sel = None
        else:
            self.sel = cell

    def update(self, dt):
        self.t += dt
        if self.state != "play" or self.phase == "idle":
            return
        self.timer -= dt
        if self.timer > 0:
            return
        n = self.N
        if self.phase == "check":
            m = self.matches()
            if not m:
                if self.user_swap:  # invalid move: swap back
                    (r, c), (r2, c2) = self.user_swap
                    self.g[r][c], self.g[r2][c2] = self.g[r2][c2], self.g[r][c]
                    self.snd.play("bad")
                self.user_swap = None
                self.phase = "idle"
                self.after_settle()
                return
            if self.user_swap:
                self.moves -= 1
                self.user_swap = None
            self.score += 10 * len(m) + (10 * (len(m) - 3) if len(m) > 3 else 0)
            for r, c in m:
                self.g[r][c] = None
            self.snd.play("coin")
            self.phase = "clear"
            self.timer = 0.2
        elif self.phase == "clear":
            for c in range(n):
                col = [self.g[r][c] for r in range(n - 1, -1, -1) if self.g[r][c] is not None]
                col += [self.rnd.randrange(5) for _ in range(n - len(col))]
                for i, v in enumerate(col):
                    self.g[n - 1 - i][c] = v
            self.phase = "check"
            self.timer = 0.2

    def after_settle(self):
        if self.score >= self.GOAL:
            self.win()
        elif self.moves <= 0:
            self.lose()
        elif not self.has_move():
            for _ in range(50):
                flat = [v for row in self.g for v in row]
                self.rnd.shuffle(flat)
                self.g = [flat[i * self.N:(i + 1) * self.N] for i in range(self.N)]
                if not self.matches() and self.has_move():
                    break

    def lose_text(self):
        return "Out of moves!"

    def draw(self, surf):
        self.background(surf)
        board = pygame.Rect(self.ox - 10, self.oy - 10, self.N * self.CELL + 20, self.N * self.CELL + 20)
        pygame.draw.rect(surf, (40, 24, 80), board, border_radius=20)
        pygame.draw.rect(surf, GOLD, board, 5, border_radius=20)
        for r in range(self.N):
            for c in range(self.N):
                rect = pygame.Rect(self.ox + c * self.CELL, self.oy + r * self.CELL, self.CELL, self.CELL)
                pygame.draw.rect(surf, (62, 40, 110) if (r + c) % 2 else (52, 32, 96), rect.inflate(-4, -4), border_radius=10)
                if self.g[r][c] is not None:
                    draw_gem(surf, self.g[r][c], rect)
        if self.sel:
            r, c = self.sel
            rect = pygame.Rect(self.ox + c * self.CELL, self.oy + r * self.CELL, self.CELL, self.CELL)
            pygame.draw.rect(surf, WHITE, rect.inflate(-2, -2), 5, border_radius=12)
        draw_text(surf, "Score", 30, (150, 200))
        draw_text(surf, "%d / %d" % (self.score, self.GOAL), 40, (150, 245), color=GOLD)
        draw_text(surf, "Moves", 30, (W - 150, 200))
        draw_text(surf, str(self.moves), 60, (W - 150, 255), color=GOLD)
        self.overlay(surf)


# =========================================================================== 2) Memory
class Memory(Mini):
    TITLE = "Memory Game"
    ICONS = ["coin", "key", "chest", "banner_lamp", "bat_small", "slime", "crate", "star_gold"]

    def setup(self):
        deck = list(range(8)) * 2
        random.shuffle(deck)
        self.deck = deck
        self.up = [False] * 16
        self.matched = [False] * 16
        self.flipped = []
        self.wait = 0.0
        self.moves = 0
        cw, ch, gap = 118, 128, 14
        self.rects = []
        x0 = (W - (4 * cw + 3 * gap)) // 2
        for i in range(16):
            r, c = divmod(i, 4)
            self.rects.append(pygame.Rect(x0 + c * (cw + gap), 100 + r * (ch + gap), cw, ch))

    def click(self, pos):
        if self.wait > 0:
            return
        for i, r in enumerate(self.rects):
            if r.collidepoint(pos) and not self.up[i] and not self.matched[i]:
                self.up[i] = True
                self.flipped.append(i)
                self.snd.play("click")
                if len(self.flipped) == 2:
                    self.moves += 1
                    a, b = self.flipped
                    if self.deck[a] == self.deck[b]:
                        self.matched[a] = self.matched[b] = True
                        self.flipped = []
                        self.snd.play("good")
                        if all(self.matched):
                            self.win()
                    else:
                        self.wait = 0.8
                return

    def update(self, dt):
        self.t += dt
        if self.wait > 0:
            self.wait -= dt
            if self.wait <= 0:
                for i in self.flipped:
                    self.up[i] = False
                self.flipped = []

    def draw(self, surf):
        self.background(surf)
        for i, r in enumerate(self.rects):
            if self.up[i] or self.matched[i]:
                pygame.draw.rect(surf, (250, 246, 232), r, border_radius=16)
                pygame.draw.rect(surf, (60, 200, 90) if self.matched[i] else GOLD, r, 5, border_radius=16)
                img = self.fit(self.ICONS[self.deck[i]], 80)
                surf.blit(img, img.get_rect(center=r.center))
            else:
                pygame.draw.rect(surf, (60, 40, 140), r, border_radius=16)
                pygame.draw.rect(surf, GOLD, r, 5, border_radius=16)
                pygame.draw.rect(surf, (90, 66, 180), r.inflate(-22, -22), border_radius=12)
                draw_text(surf, "?", 64, r.center, color=GOLD)
        draw_text(surf, "Moves: %d" % self.moves, 34, (170, 150))
        self.overlay(surf)

    def fit(self, name, box):
        img = self.A.img(name)
        w, h = img.get_size()
        k = box / max(w, h)
        return self.A.get(name, w=max(1, int(w * k)), h=max(1, int(h * k)))


# =========================================================================== 3) Maze adventure
class MazeAdventure(Mini):
    TITLE = "Maze Adventure"
    COLS, ROWS, CELL = 13, 7, 64
    TIME = 80.0

    def setup(self):
        c, r = self.COLS, self.ROWS
        self.walls = {(x, y): {"N", "E", "S", "W"} for x in range(c) for y in range(r)}
        stack, seen = [(0, 0)], {(0, 0)}
        opp = {"N": "S", "S": "N", "E": "W", "W": "E"}
        dv = {"N": (0, -1), "S": (0, 1), "E": (1, 0), "W": (-1, 0)}
        while stack:
            x, y = stack[-1]
            opts = [(d, (x + dx, y + dy)) for d, (dx, dy) in dv.items()
                    if 0 <= x + dx < c and 0 <= y + dy < r and (x + dx, y + dy) not in seen]
            if not opts:
                stack.pop()
                continue
            d, n = random.choice(opts)
            self.walls[(x, y)].discard(d)
            self.walls[n].discard(opp[d])
            seen.add(n)
            stack.append(n)
        for _ in range(10):  # a few shortcuts
            x, y = random.randrange(c - 1), random.randrange(r)
            self.walls[(x, y)].discard("E")
            self.walls[(x + 1, y)].discard("W")
        self.pos = (0, 0)
        self.goal = (c - 1, r - 1)
        self.left = self.TIME
        self.ox = (W - c * self.CELL) // 2
        self.oy = 100
        self.dv = dv
        self.btns = {}
        for i, n in enumerate(("left", "right", "up", "down")):
            self.btns[n] = pygame.Rect(W // 2 - 200 + i * 106, H - 112, 88, 88)

    def lose_text(self):
        return "Time is up!"

    def move(self, d):
        if self.state != "play":
            return
        letter = {(1, 0): "E", (-1, 0): "W", (0, -1): "N", (0, 1): "S"}[d]
        if letter in self.walls[self.pos]:
            return
        self.pos = (self.pos[0] + d[0], self.pos[1] + d[1])
        self.snd.play("click")
        if self.pos == self.goal:
            self.win()

    def key(self, k):
        m = {pygame.K_LEFT: (-1, 0), pygame.K_a: (-1, 0), pygame.K_RIGHT: (1, 0), pygame.K_d: (1, 0),
             pygame.K_UP: (0, -1), pygame.K_w: (0, -1), pygame.K_DOWN: (0, 1), pygame.K_s: (0, 1)}
        if k in m:
            self.move(m[k])

    def click(self, pos):
        d = {"left": (-1, 0), "right": (1, 0), "up": (0, -1), "down": (0, 1)}
        for n, r in self.btns.items():
            if r.collidepoint(pos):
                self.move(d[n])

    def update(self, dt):
        self.t += dt
        if self.state == "play":
            self.left -= dt
            if self.left <= 0:
                self.left = 0
                self.lose()

    def draw(self, surf):
        self.background(surf)
        c, r, cs = self.COLS, self.ROWS, self.CELL
        board = pygame.Rect(self.ox - 8, self.oy - 8, c * cs + 16, r * cs + 16)
        pygame.draw.rect(surf, (236, 214, 150), board, border_radius=12)
        pygame.draw.rect(surf, (120, 70, 30), board, 6, border_radius=12)
        for (x, y), ws in self.walls.items():
            px, py = self.ox + x * cs, self.oy + y * cs
            for w in ws:
                if w == "N":
                    pygame.draw.line(surf, (110, 60, 24), (px, py), (px + cs, py), 6)
                elif w == "S":
                    pygame.draw.line(surf, (110, 60, 24), (px, py + cs), (px + cs, py + cs), 6)
                elif w == "W":
                    pygame.draw.line(surf, (110, 60, 24), (px, py), (px, py + cs), 6)
                elif w == "E":
                    pygame.draw.line(surf, (110, 60, 24), (px + cs, py), (px + cs, py + cs), 6)
        gx, gy = self.ox + self.goal[0] * cs, self.oy + self.goal[1] * cs
        surf.blit(self.A.get("banner_lamp", h=cs - 8), (gx + 12, gy + 4))
        hx, hy = self.ox + self.pos[0] * cs, self.oy + self.pos[1] * cs
        surf.blit(self.A.get("hero_head", h=cs - 10), (hx + 5, hy + 5))
        frac = self.left / self.TIME
        bar = pygame.Rect(self.ox, self.oy + r * cs + 22, c * cs, 22)
        pygame.draw.rect(surf, (30, 20, 60), bar, border_radius=11)
        fill = bar.copy()
        fill.w = max(2, int(bar.w * frac))
        pygame.draw.rect(surf, (230, 70, 70) if frac < 0.25 else (80, 200, 90), fill, border_radius=11)
        for n, rect in self.btns.items():
            surf.blit(self.A.get("mbtn_" + n, w=88), rect)
        self.overlay(surf)


# =========================================================================== 4) Math challenge
class MathChallenge(Mini):
    TITLE = "Math Challenge"
    NEED = 6

    def setup(self):
        self.correct = 0
        self.flash = 0.0
        self.flash_ok = True
        self.new_q()
        self.opt_rects = []
        for i in range(4):
            r, c = divmod(i, 2)
            self.opt_rects.append(pygame.Rect(W // 2 - 330 + c * 350, 360 + r * 110, 310, 90))

    def new_q(self):
        op = random.choice("+-x/")
        if op == "+":
            a, b = random.randint(5, 60), random.randint(5, 60)
            ans = a + b
        elif op == "-":
            a, b = random.randint(20, 90), random.randint(3, 19)
            ans = a - b
        elif op == "x":
            a, b = random.randint(2, 12), random.randint(2, 12)
            ans = a * b
        else:
            b, ans = random.randint(2, 10), random.randint(2, 12)
            a = b * ans
        self.q = "%d %s %d = ?" % (a, {"x": "x", "/": "/"}.get(op, op), b)
        opts = {ans}
        while len(opts) < 4:
            v = ans + random.choice([-10, -5, -3, -2, -1, 1, 2, 3, 5, 10])
            if v > 0:
                opts.add(v)
        self.opts = random.sample(sorted(opts), 4)
        self.ans = ans

    def click(self, pos):
        if self.flash > 0:
            return
        for i, r in enumerate(self.opt_rects):
            if r.collidepoint(pos):
                if self.opts[i] == self.ans:
                    self.correct += 1
                    self.snd.play("good")
                    self.flash_ok = True
                    self.flash = 0.35
                    if self.correct >= self.NEED:
                        self.win()
                    else:
                        self.new_q()
                else:
                    self.snd.play("bad")
                    self.flash_ok = False
                    self.flash = 0.35
                    self.lose()
                return

    def lose_text(self):
        return "Wrong answer!"

    def update(self, dt):
        self.t += dt
        self.flash = max(0, self.flash - dt)

    def draw(self, surf):
        self.background(surf)
        box = pygame.Rect(W // 2 - 360, 110, 720, 200)
        pygame.draw.rect(surf, (30, 70, 150), box, border_radius=28)
        pygame.draw.rect(surf, GOLD, box, 6, border_radius=28)
        draw_text(surf, self.q, 90, box.center, color=WHITE)
        for i, r in enumerate(self.opt_rects):
            draw_button(surf, r, str(self.opts[i]), [GREEN, PURPLE, BLUE, (200, 110, 30)][i], 48)
        draw_text(surf, "Correct: %d / %d" % (self.correct, self.NEED), 34, (W // 2, 640), color=GOLD)
        if self.flash > 0 and self.state == "play":
            col = (60, 220, 90) if self.flash_ok else (230, 70, 70)
            pygame.draw.rect(surf, col, box.inflate(16, 16), 6, border_radius=34)
        self.overlay(surf)


# =========================================================================== 5) Find the difference
class FindDifference(Mini):
    TITLE = "Find the Difference"
    TIME = 70.0
    PW, PH = 520, 380

    # (sprite, cx, cy, height)
    ITEMS = [("chest", 100, 300, 80), ("slime", 250, 320, 56), ("crate", 410, 300, 74), ("key", 120, 120, 70),
             ("coin", 280, 95, 54), ("bat_small", 420, 110, 60), ("star_gold", 60, 205, 60),
             ("banner_lamp", 470, 200, 96), ("torch", 330, 205, 76)]
    # difference list: (index of item, kind)
    DIFFS = [(4, "missing"), (1, "tint_r"), (3, "vflip"), (6, "swap_heart"), (0, "tint_b")]

    def setup(self):
        self.left = self.TIME
        self.found = set()
        self.miss = 0.0
        self.lx, self.rx, self.py = 70, 690, 150
        self.scene_bg = self.make_scene_bg()

    def make_scene_bg(self):
        s = pygame.Surface((self.PW, self.PH))
        for y in range(self.PH):
            t = y / self.PH
            pygame.draw.line(s, (int(90 + 100 * t), int(60 + 70 * t), int(170 - 20 * t)), (0, y), (self.PW, y))
        castle = self.A.get("castle", h=210)
        s.blit(castle, castle.get_rect(midbottom=(self.PW // 2, 270)))
        pygame.draw.rect(s, (110, 80, 50), (0, 330, self.PW, 60))
        pygame.draw.rect(s, (60, 170, 60), (0, 326, self.PW, 14))
        return s

    def render_panel(self, right):
        p = self.scene_bg.copy()
        mods = {i: k for i, k in self.DIFFS} if right else {}
        for i, (name, cx, cy, h) in enumerate(self.ITEMS):
            kind = mods.get(i)
            if kind == "missing":
                continue
            img_name = "heart" if kind == "swap_heart" else name
            img = self.A.get(img_name, h=h, vflip=(kind == "vflip"),
                             tint=(110, 0, 0) if kind == "tint_r" else ((0, 20, 120) if kind == "tint_b" else None))
            p.blit(img, img.get_rect(center=(cx, cy)))
        return p

    def click(self, pos):
        for ox in (self.lx, self.rx):
            lx, ly = pos[0] - ox, pos[1] - self.py
            if 0 <= lx < self.PW and 0 <= ly < self.PH:
                for i, _k in self.DIFFS:
                    _n, cx, cy, h = self.ITEMS[i]
                    if i not in self.found and math.hypot(lx - cx, ly - cy) < max(46, h * 0.65):
                        self.found.add(i)
                        self.snd.play("good")
                        if len(self.found) == len(self.DIFFS):
                            self.win()
                        return
                self.miss = 0.4
                self.snd.play("bad")
                return

    def lose_text(self):
        return "Time is up!"

    def update(self, dt):
        self.t += dt
        self.miss = max(0, self.miss - dt)
        if self.state == "play":
            self.left -= dt
            if self.left <= 0:
                self.left = 0
                self.lose()

    def draw(self, surf):
        self.background(surf)
        if not hasattr(self, "_panels"):
            self._panels = (self.render_panel(False), self.render_panel(True))
        for ox, panel in ((self.lx, self._panels[0]), (self.rx, self._panels[1])):
            surf.blit(panel, (ox, self.py))
            pygame.draw.rect(surf, GOLD, (ox - 4, self.py - 4, self.PW + 8, self.PH + 8), 6, border_radius=6)
            for i in self.found:
                _n, cx, cy, h = self.ITEMS[i]
                pygame.draw.circle(surf, (240, 50, 50), (ox + cx, self.py + cy), max(40, int(h * 0.65)), 5)
        draw_text(surf, "Found: %d / %d" % (len(self.found), len(self.DIFFS)), 38, (W // 2, 560), color=GOLD)
        frac = self.left / self.TIME
        bar = pygame.Rect(W // 2 - 300, 600, 600, 24)
        pygame.draw.rect(surf, (30, 20, 60), bar, border_radius=12)
        pygame.draw.rect(surf, (230, 70, 70) if frac < 0.25 else (80, 200, 90),
                         (bar.x, bar.y, max(2, int(bar.w * frac)), bar.h), border_radius=12)
        if self.miss > 0:
            draw_text(surf, "Not here!", 36, (W // 2, 120), color=(255, 120, 120))
        self.overlay(surf)
