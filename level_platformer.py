"""Level 1 - the platformer (coins, golden key, scorpions, bats, spiked ball, door)."""
import math
import random
from abc import ABC, abstractmethod

import pygame

from core import Config, Colors, MathUtil, Hero, LevelScene, TouchButton


class PlatformerData:
    """Static layout of level 1."""
    LEVEL_W = 6600
    DEATH_Y = 900
    SPEED = 340
    GRAV = 1700
    JUMP_V = -800
    # (x, top y, width, kind)
    PLATS = [
        (0, 560, 560, "g"), (680, 560, 420, "g"), (1220, 500, 320, "g"), (1660, 440, 260, "g"),
        (2050, 500, 380, "g"), (2560, 560, 480, "g"), (3140, 560, 300, "bridge"), (3560, 500, 320, "g"),
        (4000, 440, 260, "g"), (4380, 380, 260, "g"), (4760, 470, 320, "g"), (5200, 540, 560, "g"),
        (5880, 540, 700, "g"),
    ]
    SPIKES = []
    CRATES = []
    SCORPIONS = []
    BATS = []
    # black-clad thieves: (x_left, x_right, platform_top_y)  - they patrol that stretch and chase Ali Baba
    THIEVES = [
        (1250, 1480, 500), (2080, 2370, 500), (2600, 2960, 560), (3590, 3820, 500),
        (4790, 5020, 470), (5240, 5600, 540), (5920, 6150, 540), (6250, 6480, 540),
    ]
    THIEF_HP = 2
    MACE = (-10000, -9900, 560)
    CHECKPOINTS = [(2100, 500), (4040, 440), (5240, 540)]
    KEY_POS = (4480, 310)
    DOOR_X, DOOR_Y = 6250, 540


# =========================================================================== world objects
class Platform:
    """A floating island (or the bridge) with its solid collision rectangle."""

    def __init__(self, index, x, y, w, kind):
        self.x, self.y, self.w, self.kind = x, y, w, kind
        if kind == "bridge":
            self.name, self.ph = "bridge", 70
            self.solid = pygame.Rect(x, y, w, 30)
            self.art_dy = 8
        else:
            self.name = "plat_a" if index % 2 == 0 else "plat_b"
            self.ph = MathUtil.clamp(int(w * 0.66), 170, 260)
            self.solid = pygame.Rect(x, y, w, int(self.ph * 0.62))
            self.art_dy = 14

    def draw(self, surf, A, cam):
        if self.x - cam > Config.W or self.x + self.w - cam < 0:
            return
        surf.blit(A.get(self.name, w=self.w, h=self.ph), (self.x - cam, self.y - self.art_dy))


class Crate:
    def __init__(self, x, y):
        self.rect = pygame.Rect(x, y - 74, 74, 74)

    def draw(self, surf, A, cam):
        surf.blit(A.get("crate", w=self.rect.w), (self.rect.x - cam, self.rect.y))


class Spike:
    def __init__(self, x, y, w):
        self.x, self.y, self.w = x, y, w
        self.rect = pygame.Rect(x + 6, y - 30, w - 12, 30)

    def draw(self, surf, A, cam):
        h = max(26, int(self.w * 0.36))
        surf.blit(A.get("spikes", w=self.w, h=h), (self.x - cam, self.y - h + 4))


class Coin:
    def __init__(self, x, y):
        self.x, self.y = x, y
        self.got = False

    def touched_by(self, r):
        return r.colliderect(pygame.Rect(self.x - 22, self.y - 22, 44, 44))

    def draw(self, surf, A, cam, t):
        if self.got or self.x - cam < -40 or self.x - cam > Config.W + 40:
            return
        wdt = max(8, int(46 * abs(math.cos(t * 3 + self.x * 0.01))))
        img = A.get("coin", w=wdt, h=46)
        surf.blit(img, img.get_rect(center=(self.x - cam, self.y)))


class Checkpoint:
    def __init__(self, x, y):
        self.x, self.y = x, y
        self.on = False

    def draw(self, surf, A, cam):
        img = A.get("banner_lamp", h=130)
        surf.blit(img, (self.x - cam, self.y - 130 - 4))
        if self.on:
            pygame.draw.circle(surf, Colors.GOLD, (self.x - cam + 30, self.y - 150), 6)


class SkyBackground:
    """Sky picture + slowly scrolling castles and clouds."""
    CLOUD_NAMES = ("cloud_a", "cloud_b", "cloud_c", "cloud_d")

    def __init__(self, assets):
        self.A = assets
        self.sky = pygame.transform.smoothscale(assets.img("bg_sky").convert(), (Config.W, Config.H))
        rng = random.Random(7)
        self.clouds = [(rng.randint(0, 2400), rng.randint(110, 330), rng.uniform(.7, 1.3)) for _ in range(12)]

    def draw(self, surf, cam):
        W, H, A = Config.W, Config.H, self.A
        surf.blit(self.sky, (0, 0))
        # far castles standing on their own cloud banks (slow parallax)
        castle = A.get("castle", h=330)
        cw = castle.get_width()
        for i in range(-1, 6):
            sx = i * 1500 - cam * 0.3 + 220
            if -cw < sx < W:
                surf.blit(castle, (sx, 170 + (i % 2) * 30))
        # soft clouds in two layers (far = smaller / slower)
        names = self.CLOUD_NAMES
        for k, (cx, cy, sc) in enumerate(self.clouds):
            far = sc < 1.0
            par = 0.12 if far else 0.22
            img = A.get(names[k % 4], w=int((150 if far else 230) * sc))
            x = (cx - cam * par) % (W + 500) - 250
            surf.blit(img, (x, cy))
        # cloud sea under the islands
        for i in range(9):
            img = A.get(names[(i * 3) % 4], w=420)
            x = (i * 230 - cam * 0.45) % (W + 460) - 230
            surf.blit(img, (x, H - 96 + (i % 3) * 14))


# =========================================================================== enemies
class Enemy(ABC):
    """Base class of every enemy. Subclasses define update() and paint()."""
    SWORDABLE = True      # can Ali Baba's sword hit it?
    STOMPABLE = True      # can it be beaten by jumping on its head?
    REWARD = 2            # coins for beating it

    def __init__(self, x, y, w, h):
        self.x, self.y, self.w, self.h = x, y, w, h
        self.alive = True

    def rect(self):
        return pygame.Rect(int(self.x), int(self.y), self.w, self.h)

    def update(self, dt, t, hero):
        pass

    def alerts_hero(self, hero):
        """True when Ali Baba should hold his sword ready because of this enemy."""
        return False

    def dagger_hits(self, hero_rect):
        return False

    def on_sword_hit(self, scene):
        self.alive = False
        scene.coins += self.REWARD
        scene.snd.play("stomp")

    def draw(self, surf, A, cam, t):
        x, y = self.x - cam, self.y
        if x < -200 or x > Config.W + 200:
            return
        self.paint(surf, A, x, y, t)

    @abstractmethod
    def paint(self, surf, A, x, y, t):
        ...


class Patroller(Enemy):
    """Walks back and forth between x0 and x1."""

    def __init__(self, x, y, w, h, x0, x1, direction=1):
        super().__init__(x, y, w, h)
        self.x0, self.x1, self.dir = x0, x1, direction

    def patrol(self, speed, dt):
        self.x += self.dir * speed * dt
        if self.x > self.x1:
            self.x, self.dir = self.x1, -1
        elif self.x < self.x0:
            self.x, self.dir = self.x0, 1


class Scorpion(Patroller):
    def __init__(self, x0, x1, y):
        super().__init__(x0, y - 74, 96, 74, x0, x1)

    def update(self, dt, t, hero):
        self.patrol(80, dt)

    def paint(self, surf, A, x, y, t):
        img = A.get("scorpion", h=96, flip=(self.dir > 0))
        surf.blit(img, img.get_rect(midbottom=(x + self.w // 2, y + self.h + 8)))


class Bat(Enemy):
    def __init__(self, x0, y0, rx, amp):
        super().__init__(x0, y0, 90, 56)
        self.bx, self.by, self.rx, self.amp = x0, y0, rx, amp

    def update(self, dt, t, hero):
        self.x = self.bx + self.rx * math.sin(t * 1.1)
        self.y = self.by + self.amp * math.sin(t * 2.3)

    def paint(self, surf, A, x, y, t):
        wdt = int(118 + 16 * math.sin(t * 14))
        img = A.get("bat", w=wdt)
        surf.blit(img, img.get_rect(center=(x + self.w // 2, y + self.h // 2)))


class Mace(Patroller):
    SWORDABLE = False
    STOMPABLE = False

    def __init__(self, left, right, y):
        super().__init__(left, y - 90, 90, 90, left, right - 90)
        self.ang = 0.0

    def update(self, dt, t, hero):
        self.ang += self.dir * 240 * dt
        self.patrol(110, dt)

    def paint(self, surf, A, x, y, t):
        img = pygame.transform.rotate(A.get("mace", w=100), self.ang)
        surf.blit(img, img.get_rect(center=(x + self.w // 2, y + self.h // 2 + 4)))


class Thief(Patroller):
    """Black-clad thief: patrols, chases Ali Baba and stabs with a dagger."""
    REWARD = 3

    def __init__(self, x0, x1, y):
        super().__init__(x0 + (x1 - x0) // 2, y - 96, 56, 96, x0, x1 - 56, -1)
        self.hp = PlatformerData.THIEF_HP
        self.flash = self.atk = self.stun = 0.0
        self.cd = 1.0
        self.chase = False

    def alerts_hero(self, hero):
        return (abs((self.x + self.w / 2) - (hero.px + hero.WIDTH / 2)) < 560
                and abs((self.y + self.h) - (hero.py + hero.HEIGHT)) < 200)

    def update(self, dt, t, hero):
        self.flash = max(0, self.flash - dt)
        self.stun = max(0, self.stun - dt)
        self.cd = max(0, self.cd - dt)
        self.atk = max(0, self.atk - dt)
        if self.stun > 0:
            return
        pr = hero.rect()
        dx = pr.centerx - (self.x + self.w / 2)
        near = abs(dx) < 420 and abs(pr.bottom - (self.y + self.h)) < 150 \
            and self.x0 - 60 <= pr.centerx <= self.x1 + self.w + 60
        if near:
            self.dir = 1 if dx > 0 else -1
            if abs(dx) > 70 and self.atk <= 0:
                self.x = MathUtil.clamp(self.x + self.dir * 150 * dt, self.x0, self.x1)
            elif abs(dx) <= 100 and self.cd <= 0 and self.atk <= 0:
                self.atk = 0.4
                self.cd = 1.4
        else:
            self.patrol(70, dt)

    def dagger_hits(self, hero_rect):
        if self.atk > 0.1 and self.stun <= 0:
            dg = pygame.Rect(int(self.x + self.w) if self.dir > 0 else int(self.x) - 54, int(self.y) + 22, 54, 40)
            return hero_rect.colliderect(dg)
        return False

    def on_sword_hit(self, scene):
        self.hp -= 1
        self.flash = 0.2
        self.stun = 0.35
        self.x = MathUtil.clamp(self.x + scene.player.facing * 46, self.x0, self.x1)
        if self.hp <= 0:
            self.alive = False
            scene.coins += self.REWARD
            scene.snd.play("good")
        else:
            scene.snd.play("stomp")

    def paint(self, surf, A, x, y, t):
        flash = self.flash > 0
        blk = (235, 235, 235) if flash else (18, 18, 24)
        cloth = (255, 255, 255) if flash else (45, 45, 58)
        d = self.dir
        cx = x + self.w / 2
        step = math.sin(t * 12 + self.x0) * 8 if self.stun <= 0 else 0
        # legs
        pygame.draw.rect(surf, blk, (cx - 16 + step * 0.5, y + 70, 13, 26), border_radius=4)
        pygame.draw.rect(surf, blk, (cx + 3 - step * 0.5, y + 70, 13, 26), border_radius=4)
        # robe
        pygame.draw.polygon(surf, blk, [(cx - 22, y + 74), (cx + 22, y + 74), (cx + 17, y + 30), (cx - 17, y + 30)])
        pygame.draw.rect(surf, (150, 30, 40), (cx - 19, y + 52, 38, 8))
        # head: hood + eye slit
        pygame.draw.circle(surf, blk, (int(cx), int(y + 20)), 19)
        pygame.draw.rect(surf, cloth, (cx - 14, y + 13, 28, 12), border_radius=5)
        for ex in (-6, 6):
            pygame.draw.circle(surf, (255, 255, 255), (int(cx + ex + d * 2), int(y + 19)), 4)
            pygame.draw.circle(surf, (200, 30, 30), (int(cx + ex + d * 3), int(y + 19)), 2)
        # arm + dagger
        swing = 0.0
        if self.atk > 0:
            swing = 1 - self.atk / 0.4
        hx = cx + d * (20 + 26 * swing)
        hy = y + 46
        pygame.draw.line(surf, blk, (cx + d * 10, y + 38), (hx, hy), 6)
        pygame.draw.polygon(surf, (215, 220, 230),
                            [(hx, hy - 4), (hx + d * 40, hy - 2), (hx + d * 46, hy + 2), (hx, hy + 5)])
        pygame.draw.rect(surf, (200, 160, 40), (hx - 3, hy - 7, 6, 14))
        hp_max = PlatformerData.THIEF_HP
        if hp_max > self.hp > 0:
            for i in range(hp_max):
                pygame.draw.rect(surf, (230, 60, 60) if i < self.hp else (70, 70, 70),
                                 (cx - 16 + i * 18, y - 14, 14, 6), border_radius=3)


# =========================================================================== hero + sword
class Sword:
    """Ali Baba's sword: held ready while a thief is close, swung when attacking."""
    SWING = 0.28
    COOLDOWN = 0.4
    READY = 2.5

    def __init__(self):
        self.out = 0.0         # > 0: the sword is in his hand
        self.swing = 0.0       # sword swing timer
        self.cooldown = 0.0
        self.hit_set = set()   # enemies already hit by the current swing

    @property
    def swinging(self):
        return self.swing > 0

    @property
    def visible(self):
        return self.swing > 0 or self.out > 0

    def tick(self, dt):
        self.swing = max(0, self.swing - dt)
        self.out = max(0, self.out - dt)

    def tick_cooldown(self, dt):
        self.cooldown = max(0, self.cooldown - dt)

    def start(self):
        if self.cooldown > 0:
            return False
        self.swing = self.SWING
        self.out = self.READY
        self.cooldown = self.COOLDOWN
        self.hit_set = set()
        return True

    def reach(self, hero):
        r = hero.rect()
        if hero.facing > 0:
            return pygame.Rect(r.right - 6, r.y + 4, 92, r.h - 8)
        return pygame.Rect(r.left - 86, r.y + 4, 92, r.h - 8)

    def draw(self, surf, A, hero, cam, t):
        r = hero.rect()
        f = hero.facing
        img = A.get("sword", h=104)
        w, h = img.get_size()
        px_img, py_img = w / 2, h * 0.80          # grip point inside the sprite
        if f < 0:
            img = pygame.transform.flip(img, True, False)
        hand = (r.centerx - cam + f * 13, r.bottom + 6 - 46)   # his front hand (chest height)
        if self.swing > 0:
            p = 1 - self.swing / self.SWING
            ang = 55 - 165 * p                    # raised behind -> slashed forward/down (degrees, ccw)
        else:
            ang = -24 + 3 * math.sin(t * 6)       # ready pose, blade pointing up and forward
        if f < 0:
            ang = -ang
        # rotate around the grip point
        rot = pygame.transform.rotate(img, ang)
        centre = pygame.math.Vector2(w / 2, h / 2)
        pivot = pygame.math.Vector2(px_img if f > 0 else w - px_img, py_img)
        off = (centre - pivot).rotate(-ang)
        surf.blit(rot, rot.get_rect(center=(hand[0] + off.x, hand[1] + off.y)))
        # fist wrapped around the grip so the sword really is in his hand
        hx, hy = int(hand[0]), int(hand[1])
        pygame.draw.circle(surf, (92, 52, 30), (hx, hy), 8)
        pygame.draw.circle(surf, (246, 204, 160), (hx, hy), 6)
        pygame.draw.arc(surf, (200, 150, 110), (hx - 4, hy - 4, 8, 8), 3.6, 5.6, 2)
        if self.swing > 0:                         # slash arc
            p = 1 - self.swing / self.SWING
            pts = []
            for k in range(8):
                a2 = math.radians(-20 + 110 * k / 7 * p)
                pts.append((hand[0] + f * math.cos(a2) * 92, hand[1] + math.sin(a2) * 92 - 20))
            pygame.draw.lines(surf, (255, 255, 255), False, pts, 3)


class Player(Hero):
    """Ali Baba in the platformer."""
    WIDTH, HEIGHT = 44, 86

    def __init__(self, spawn):
        super().__init__(*spawn)
        self.spawn = spawn
        self.sword = Sword()

    def respawn(self):
        self.px, self.py = self.spawn
        self.vx = self.vy = 0

    def step(self, dt, direction, solids):
        """Physics step. Returns True when a jump started this frame."""
        D = PlatformerData
        if direction:
            self.facing = direction
        self.accelerate(direction, dt, D.SPEED)
        self.update_coyote(dt)
        jumped = False
        if self.jump_buf > 0 and self.coyote > 0:
            self.vy = D.JUMP_V
            self.jump_buf = 0
            self.coyote = 0
            jumped = True
        self.vy = min(self.vy + D.GRAV * dt, 1100)
        # horizontal move + collision
        self.px = MathUtil.clamp(self.px + self.vx * dt, 0, D.LEVEL_W - self.WIDTH)
        r = self.rect()
        for s in solids:
            if r.colliderect(s):
                if self.vx > 0:
                    self.px = s.left - self.WIDTH
                elif self.vx < 0:
                    self.px = s.right
                r = self.rect()
        # vertical move + collision
        self.py += self.vy * dt
        r = self.rect()
        for s in solids:
            if r.colliderect(s):
                if self.vy > 0:
                    self.py = s.top - self.HEIGHT
                    self.vy = 0
                elif self.vy < 0:
                    self.py = s.bottom
                    self.vy = 0
                r = self.rect()
        probe = self.rect().move(0, 2)
        self.on_ground = self.vy >= 0 and any(probe.colliderect(s) for s in solids)
        return jumped

    def draw(self, surf, A, cam, t, invul):
        if self.blinking(invul):
            return
        if not self.on_ground:
            name = "hero_jump"
        elif abs(self.vx) > 40:
            name = "hero_run"
        else:
            name = "hero_idle"
        h = 112 if name != "hero_jump" else 116
        img = A.get(name, h=h, flip=(self.facing < 0))
        bob = 0
        if name == "hero_run":
            bob = int(abs(math.sin(t * 14)) * 5)
        r = self.rect()
        surf.blit(img, img.get_rect(midbottom=(r.centerx - cam, r.bottom + 6 - bob)))
        if self.sword.visible:
            self.sword.draw(surf, A, self, cam, t)


# =========================================================================== the level
class PlatformerScene(LevelScene):
    LEVEL = 1
    START_LIVES = 10

    def __init__(self, game):
        super().__init__(game)
        self.has_key = False
        self.slashes = []     # (x, y, life) small hit sparks
        self.build_world()
        self.player = Player((60, 560 - Hero.HEIGHT))
        self.cam = 0
        self.background = SkyBackground(self.A)
        H, W = Config.H, Config.W
        self.btn_left = TouchButton((24, H - 134, 110, 110), "btn_left")
        self.btn_right = TouchButton((150, H - 134, 110, 110), "btn_right")
        self.btn_jump = TouchButton((W - 150, H - 144, 120, 120), "btn_jump")
        self.btn_attack = TouchButton((W - 290, H - 134, 110, 110), "btn_hit")
        self.say("Thieves ahead!  Press F / tap HIT to fight them", 4.0)

    # ------------------------------------------------------------------ world
    def build_world(self):
        D = PlatformerData
        self.plats = [Platform(i, *p) for i, p in enumerate(D.PLATS)]
        self.solids = [p.solid for p in self.plats]
        self.crates = [Crate(x, y) for x, y in D.CRATES]
        self.solids += [c.rect for c in self.crates]
        self.spikes = [Spike(x, y, w) for x, y, w in D.SPIKES]
        self.build_coins()
        self.enemies = []
        self.enemies += [Scorpion(x0, x1, y) for x0, x1, y in D.SCORPIONS]
        self.enemies += [Bat(x0, y0, rx, amp) for x0, y0, rx, amp in D.BATS]
        self.enemies += [Thief(x0, x1, y) for x0, x1, y in D.THIEVES]
        self.enemies.append(Mace(*D.MACE[:2], D.MACE[2]))
        self.checks = [Checkpoint(x, y) for x, y in D.CHECKPOINTS]
        self.door_rect = pygame.Rect(D.DOOR_X + 40, D.DOOR_Y - 250, 130, 250)

    def build_coins(self):
        plats = PlatformerData.PLATS
        self.coin_list = []
        for i, (x, y, w, kind) in enumerate(plats):
            if i % 2 == 0 and kind != "bridge":
                n = max(1, (w - 160) // 80 + 1)
                for k in range(n):
                    self.coin_list.append(Coin(x + 80 + k * 80, y - 150))
            if i + 1 < len(plats):
                gx0 = x + w
                nx, ny = plats[i + 1][0], plats[i + 1][1]
                for k in range(1, 4):
                    cx = gx0 + (nx - gx0) * k / 4
                    cy = min(y, ny) - 130 - (30 if k == 2 else 0)
                    self.coin_list.append(Coin(cx, cy))

    # ------------------------------------------------------------------ input
    def handle_input(self, e):
        p = self.player
        if e.type == pygame.KEYDOWN and not self.paused:
            if e.key in (pygame.K_SPACE, pygame.K_UP, pygame.K_w):
                p.request_jump()
            elif e.key in (pygame.K_f, pygame.K_j, pygame.K_x, pygame.K_k, pygame.K_LCTRL):
                self.attack()
        elif e.type == pygame.KEYUP:
            if e.key in (pygame.K_SPACE, pygame.K_UP, pygame.K_w) and p.vy < -250:
                p.vy *= 0.5
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            if self.btn_jump.hit(e.pos):
                p.request_jump()
            elif self.btn_attack.hit(e.pos):
                self.attack()
        elif e.type == pygame.MOUSEBUTTONUP and e.button == 1:
            if p.vy < -250 and self.btn_jump.hit(e.pos):
                p.vy *= 0.5

    def attack(self):
        if self.done:
            return
        if self.player.sword.start():
            self.snd.play("stomp")

    def read_dir(self):
        inp = self.input.poll()
        left = inp.pressed(pygame.K_LEFT, pygame.K_a) or inp.touching(self.btn_left)
        right = inp.pressed(pygame.K_RIGHT, pygame.K_d) or inp.touching(self.btn_right)
        return (1 if right else 0) - (1 if left else 0)

    # ------------------------------------------------------------------ logic
    def hurt(self, knock=True):
        if not self.take_damage():
            return
        if knock:
            self.player.vy = -480
            self.player.vx = -self.player.facing * 260
        self.check_game_over()

    def respawn(self):
        self.player.respawn()
        self.invul = 1.2

    def update_level(self, dt):
        D = PlatformerData
        p = self.player
        sword = p.sword
        sword.tick(dt)
        for e in self.enemies:
            if e.alive and e.alerts_hero(p):
                sword.out = 1.5
        sword.tick_cooldown(dt)
        self.slashes = [(x, y, l - dt) for x, y, l in self.slashes if l - dt > 0]
        p.tick(dt)
        if p.step(dt, self.read_dir(), self.solids):
            self.snd.play("jump")
        # fall
        if p.py > D.DEATH_Y:
            self.hurt(knock=False)
            if not self.done:
                self.respawn()
        self.update_enemies(dt)
        self.check_pickups()
        self.cam = MathUtil.clamp(p.px - 420, 0, D.LEVEL_W - Config.W)

    def update_enemies(self, dt):
        p = self.player
        sword = p.sword
        r = p.rect().inflate(-6, -6)
        for e in self.enemies:
            if not e.alive:
                continue
            e.update(dt, self.t, p)
            er = e.rect().inflate(-14, -10)
            # Ali Baba's sword
            if sword.swinging and e.SWORDABLE and id(e) not in sword.hit_set \
                    and sword.reach(p).colliderect(e.rect()):
                sword.hit_set.add(id(e))
                self.slashes.append((e.x + e.w / 2, e.y + e.h / 2, 0.25))
                e.on_sword_hit(self)
                continue
            # thief dagger
            if e.dagger_hits(r):
                self.hurt()
            if r.colliderect(er):
                if e.STOMPABLE and p.vy > 150 and r.bottom - er.top < 36:
                    e.alive = False
                    p.vy = -520
                    self.coins += 2
                    self.snd.play("stomp")
                else:
                    self.hurt()
        for sp in self.spikes:
            if r.colliderect(sp.rect):
                self.hurt()

    def check_pickups(self):
        D = PlatformerData
        p = self.player
        r = p.rect()
        for c in self.coin_list:
            if not c.got and c.touched_by(r):
                c.got = True
                self.coins += 1
                self.snd.play("coin")
        for c in self.checks:
            if not c.on and p.px > c.x:
                c.on = True
                p.spawn = (c.x + 10, c.y - Hero.HEIGHT - 4)
                self.say("Checkpoint!", 1.2)
                self.snd.play("good")
        kx, ky = D.KEY_POS
        if not self.has_key and r.colliderect(pygame.Rect(kx - 30, ky - 30, 60, 60)):
            self.has_key = True
            self.snd.play("good")
            self.say("You got the golden key!", 2.0)
        if r.colliderect(self.door_rect):
            if self.has_key:
                self.win()
            elif self.msg_t <= 0:
                self.say("Find the golden key first!", 1.6)

    # ------------------------------------------------------------------ drawing
    def draw(self, surf):
        A, D = self.A, PlatformerData
        W = Config.W
        cam = int(self.cam)
        self.background.draw(surf, cam)
        for c in self.checks:                   # banners (checkpoints)
            c.draw(surf, A, cam)
        for pl in self.plats:
            pl.draw(surf, A, cam)
        for sp in self.spikes:
            sp.draw(surf, A, cam)
        for c in self.crates:
            c.draw(surf, A, cam)
        # door and key
        dimg = A.get("door_goal", h=300)
        surf.blit(dimg, (D.DOOR_X - cam, D.DOOR_Y - 300 + 6))
        if not self.has_key:
            bob = math.sin(self.t * 3) * 8
            surf.blit(A.get("key", h=72), (D.KEY_POS[0] - 26 - cam, D.KEY_POS[1] - 36 + bob))
        for c in self.coin_list:
            c.draw(surf, A, cam, self.t)
        for e in self.enemies:
            if e.alive:
                e.draw(surf, A, cam, self.t)
        self.player.draw(surf, A, cam, self.t, self.invul)
        for sx, sy, life in self.slashes:
            rad = int(10 + 40 * (1 - life / 0.25))
            pygame.draw.circle(surf, (255, 240, 150), (int(sx - cam), int(sy)), rad, 4)
        # hud + controls
        self.ui.draw_hud(surf, self.lives, self.coins, "Level 1", has_key=self.has_key)
        for b in (self.btn_left, self.btn_right, self.btn_jump, self.btn_attack):
            b.draw(surf, A)
        if self.msg_t > 0:
            self.ui.draw_text(surf, self.msg, 40, (W // 2, 150))
        if self.paused:
            self.pause.draw(surf)
