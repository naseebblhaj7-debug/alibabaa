"""Level 3 - the temple maze: collect the keys, push crates, press buttons, dodge slimes and bats."""
import math
import random

import pygame

from core import Config, Colors, Hero, LevelScene, TouchButton
from temple_logic import Temple


class TempleArt:
    """Builds the two static pictures of the level: the wall background and the floor tiles."""

    @staticmethod
    def background():
        W, H = Config.W, Config.H
        s = pygame.Surface((W, H))
        for y in range(H):
            t = y / H
            pygame.draw.line(s, (int(226 - 34 * t), int(190 - 38 * t), int(132 - 36 * t)), (0, y), (W, y))
        rnd = random.Random(3)
        for row in range(0, H, 48):
            off = 0 if (row // 48) % 2 == 0 else 48
            for col in range(-96, W, 96):
                pygame.draw.rect(s, (176, 134, 84), (col + off, row, 94, 46), 2, border_radius=4)
        for _ in range(90):
            x, y = rnd.randint(0, W), rnd.randint(0, H)
            pygame.draw.circle(s, (240, 214, 160), (x, y), rnd.randint(1, 3))
        return s

    @staticmethod
    def board(logic, tile):
        T = tile
        surf = pygame.Surface((logic.w * T, logic.h * T), pygame.SRCALPHA)
        rnd = random.Random(11)
        for y in range(logic.h):
            for x in range(logic.w):
                if (x, y) in logic.walls:
                    continue
                r = pygame.Rect(x * T + 2, y * T + 2, T - 4, T - 4)
                pygame.draw.rect(surf, (96, 80, 150), r.move(0, 3), border_radius=9)
                pygame.draw.rect(surf, (156, 136, 204), r, border_radius=9)
                pygame.draw.rect(surf, (196, 178, 232), (r.x + 3, r.y + 3, r.w - 6, 9), border_radius=6)
                if rnd.random() < 0.5:
                    cx, cy = r.x + rnd.randint(10, T - 24), r.y + rnd.randint(16, T - 18)
                    pygame.draw.line(surf, (120, 102, 170), (cx, cy),
                                     (cx + rnd.randint(6, 12), cy + rnd.randint(-4, 8)), 2)
        return surf


class DirectionButton(TouchButton):
    """An arrow button of the on-screen d-pad."""

    def __init__(self, name, direction, rect):
        super().__init__(rect, "mbtn_" + name, 88)
        self.name, self.direction = name, direction


class TempleHero:
    """Ali Baba on the maze: a smoothly moving sprite that follows the logical grid position."""

    def __init__(self, tile_pos):
        self.vis = [float(tile_pos[0]), float(tile_pos[1])]
        self.facing = 1

    def follow(self, target, dt):
        k = min(1.0, dt * 16)
        self.vis[0] += (target[0] - self.vis[0]) * k
        self.vis[1] += (target[1] - self.vis[1]) * k

    def draw(self, surf, A, scene):
        if Hero.blinking(scene.invul):
            return
        T = scene.T
        x, y = scene.tile_pos(self.vis[0], self.vis[1])
        img = A.get("hero_maze", h=T + 30, flip=(self.facing < 0))
        surf.blit(img, img.get_rect(midbottom=(x + T // 2, y + T + 2)))


class TempleScene(LevelScene):
    LEVEL = 3
    SAY_TIME = 1.8
    T = 56
    OX = (Config.W - 15 * T) // 2
    OY = 100
    KEY_COINS = 10
    MOVE_KEYS = {pygame.K_LEFT: (-1, 0), pygame.K_a: (-1, 0), pygame.K_RIGHT: (1, 0), pygame.K_d: (1, 0),
                 pygame.K_UP: (0, -1), pygame.K_w: (0, -1), pygame.K_DOWN: (0, 1), pygame.K_s: (0, 1)}
    ARROW_ANGLES = {(1, 0): 0, (0, -1): 90, (-1, 0): 180, (0, 1): 270}

    def __init__(self, game):
        super().__init__(game)
        self.logic = Temple()
        self.en_timer = 0.0
        self.prev = self.logic.hero
        self.hero = TempleHero(self.logic.hero)
        self.rep = None  # [direction, timer] for held buttons
        names = [("left", (-1, 0)), ("right", (1, 0)), ("up", (0, -1)), ("down", (0, 1))]
        total = 4 * 88 + 3 * 18
        x0 = (Config.W - total) // 2
        self.btns = [DirectionButton(n, d, (x0 + i * 106, Config.H - 102, 88, 88))
                     for i, (n, d) in enumerate(names)]
        self.board = TempleArt.board(self.logic, self.T)
        self.bg = TempleArt.background()
        self.hint_t = 7.0

    # ------------------------------------------------------------------ helpers
    def tile_pos(self, x, y):
        return self.OX + x * self.T, self.OY + y * self.T

    def hurt(self, pushback):
        if not self.take_damage():
            return
        if pushback:
            self.logic.hero = self.prev
        self.check_game_over()

    def try_move(self, d):
        if self.paused or self.done:
            return
        lg = self.logic
        self.prev = lg.hero
        if d[0]:
            self.hero.facing = d[0]
        ev = lg.hero_move(*d)
        for e in ev:
            if e == "key":
                self.coins += self.KEY_COINS
                self.snd.play("coin")
                self.say("Key %d / %d" % (lg.total_keys - len(lg.keys_left), lg.total_keys))
            elif e == "push":
                self.snd.play("stomp")
            elif e == "red":
                self.snd.play("good")
                self.say("Red gate opened!")
            elif e == "blue":
                self.snd.play("good")
                self.say("Blue gate opened!")
            elif e == "hurt":
                self.hurt(True)
        if "goal" in ev and not self.done:
            self.win()
        elif lg.hero == lg.goal and lg.keys_left and "moved" in ev:
            self.say("Collect all the keys first!")

    # ------------------------------------------------------------------ input
    def key_dir(self):
        inp = self.input.poll()
        if inp.pressed(pygame.K_LEFT, pygame.K_a):
            return (-1, 0)
        if inp.pressed(pygame.K_RIGHT, pygame.K_d):
            return (1, 0)
        if inp.pressed(pygame.K_UP, pygame.K_w):
            return (0, -1)
        if inp.pressed(pygame.K_DOWN, pygame.K_s):
            return (0, 1)
        if inp.mouse is not None:
            for b in self.btns:
                if inp.touching(b):
                    return b.direction
        return None

    def handle_input(self, e):
        if e.type == pygame.KEYDOWN:
            if e.key in self.MOVE_KEYS:
                d = self.MOVE_KEYS[e.key]
                self.try_move(d)
                self.rep = [d, 0.28]
            elif e.key == pygame.K_r:
                self.restart()
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            for b in self.btns:
                if b.hit(e.pos):
                    self.try_move(b.direction)
                    self.rep = [b.direction, 0.28]

    # ------------------------------------------------------------------ update
    def update_level(self, dt):
        self.hint_t = max(0, self.hint_t - dt)
        if self.rep:
            if self.key_dir() == self.rep[0]:
                self.rep[1] -= dt
                if self.rep[1] <= 0:
                    self.try_move(self.rep[0])
                    self.rep[1] = 0.14
            else:
                self.rep = None
        self.en_timer += dt
        if self.en_timer >= 0.65:
            self.en_timer = 0
            if "hurt" in self.logic.step_enemies():
                self.hurt(False)
        self.hero.follow(self.logic.hero, dt)
        # standing on spikes or sharing a tile with an enemy after invulnerability ended
        if self.invul <= 0 and self.logic.hero in self.logic.spikes:
            self.hurt(True)

    # ------------------------------------------------------------------ drawing
    def draw(self, surf):
        A, lg, T = self.A, self.logic, self.T
        surf.blit(self.bg, (0, 0))
        self.draw_decor(surf)
        surf.blit(self.board, (self.OX, self.OY))
        self.draw_goal(surf)
        # floor items
        for p in lg.spikes:
            x, y = self.tile_pos(*p)
            img = A.get("spikes_floor", w=T - 6, h=T - 14)
            surf.blit(img, (x + 3, y + 8))
        if lg.red:
            self.draw_button(surf, "btn_red", lg.red, lg.red_open)
        if lg.blue:
            self.draw_button(surf, "btn_blue", lg.blue, lg.blue_open)
        for p, d in lg.arrows.items():
            x, y = self.tile_pos(*p)
            img = pygame.transform.rotate(A.get("arrow_right", w=T - 6, h=T - 6), self.ARROW_ANGLES[d])
            surf.blit(img, img.get_rect(center=(x + T // 2, y + T // 2)))
        for p in lg.red_gates:
            self.draw_gate(surf, p, (220, 60, 60), lg.red_open)
        for p in lg.blue_gates:
            self.draw_gate(surf, p, (70, 140, 240), lg.blue_open)
        for p in lg.keys_left:
            x, y = self.tile_pos(*p)
            bob = math.sin(self.t * 4 + p[0]) * 3
            glow = pygame.Surface((T, T), pygame.SRCALPHA)
            pygame.draw.circle(glow, (255, 230, 120, 70), (T // 2, T // 2), T // 2 - 2)
            surf.blit(glow, (x, y))
            surf.blit(A.get("key1", h=T - 12), (x + 8, y + 6 + bob))
        for p in lg.crates_now:
            x, y = self.tile_pos(*p)
            surf.blit(A.get("crate", w=T - 6, h=T - 8), (x + 3, y + 2))
        for e in lg.en:
            self.draw_enemy(surf, e)
        self.hero.draw(surf, A, self)
        # hud
        self.ui.draw_hud(surf, self.lives, self.coins, "Level 3",
                         key_slots=(lg.total_keys - len(lg.keys_left), lg.total_keys))
        for b in self.btns:
            b.draw(surf, A)
        if self.hint_t > 0:
            surf.blit(A.get("bubble_hint", h=72), (24, 104))
        if self.msg_t > 0:
            self.ui.draw_text(surf, self.msg, 38, (Config.W // 2, 108))
        if self.paused:
            self.pause.draw(surf)

    def draw_decor(self, surf):
        A, W, H = self.A, Config.W, Config.H
        for sx in (70, W - 130):
            surf.blit(A.get("torch", h=110), (sx, 300))
            fl = pygame.Surface((120, 120), pygame.SRCALPHA)
            pygame.draw.circle(fl, (255, 170, 60, 50 + int(20 * math.sin(self.t * 9 + sx))), (60, 60), 58)
            surf.blit(fl, (sx - 30, 262))
        surf.blit(A.get("crystal_l", h=130), (6, H - 150))
        surf.blit(A.get("crystal_r", h=120), (W - 112, H - 140))

    def draw_goal(self, surf):
        lg, T = self.logic, self.T
        x, y = self.tile_pos(*lg.goal)
        locked = bool(lg.keys_left)
        img = self.A.get("lamp_portal", h=170, dim=locked)
        surf.blit(img, img.get_rect(midbottom=(x + T // 2, y + T + 18)))
        if locked:
            self.ui.draw_text(surf, "%d keys left" % len(lg.keys_left), 22, (x + T // 2, y + T + 28))

    def draw_button(self, surf, name, p, pressed):
        T = self.T
        x, y = self.tile_pos(*p)
        img = self.A.get(name, w=T - 10)
        surf.blit(img, img.get_rect(center=(x + T // 2, y + T // 2 + (4 if pressed else 0))))

    def draw_gate(self, surf, p, color, opened):
        T = self.T
        x, y = self.tile_pos(*p)
        if opened:
            pygame.draw.rect(surf, color, (x + 6, y + 6, T - 12, T - 12), 2, border_radius=8)
            return
        pygame.draw.rect(surf, (30, 24, 50), (x + 3, y + 3, T - 6, T - 6), border_radius=8)
        for i in range(4):
            bx = x + 9 + i * 12
            pygame.draw.rect(surf, color, (bx, y + 4, 7, T - 8), border_radius=3)
            pygame.draw.rect(surf, Colors.WHITE, (bx + 1, y + 6, 2, T - 14))
        pygame.draw.rect(surf, (200, 190, 120), (x + 3, y + 3, T - 6, T - 6), 3, border_radius=8)

    def draw_enemy(self, surf, e):
        A, T = self.A, self.T
        x, y = self.tile_pos(e.x, e.y)
        if e.kind == "slime":
            sq = 1 + 0.08 * math.sin(self.t * 8 + e.x)
            img = A.get("slime", w=int((T - 8) * sq))
            surf.blit(img, img.get_rect(midbottom=(x + T // 2, y + T - 4)))
        else:
            wdt = int(T + 14 + 8 * math.sin(self.t * 14))
            img = A.get("bat_small", w=wdt)
            surf.blit(img, img.get_rect(center=(x + T // 2, y + T // 2 + math.sin(self.t * 5) * 3)))
