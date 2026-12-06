"""Level 2 - Ladders & gold bags: climb the palace floors, grab the golden key, dodge the thieves and open the treasure.

All the art comes from the reference picture (assets/images/ladders): a clean background plus cut-out sprites.
Controls: left / right = move, up (or W / arrow up) = climb a ladder / jump, down (S / arrow down) = climb down,
space = jump.  Jump on a thief's head to beat him.
"""
import math
import random

import pygame

from core import Config, Colors, MathUtil, Hero, LevelScene, TouchButton


class RefScale:
    """Converts coordinates of the reference picture (1672 px wide) to screen pixels."""
    S = Config.W / 1672.0

    @staticmethod
    def sx(v):
        return v * RefScale.S


class LadderData:
    """Static layout of level 2 (all values come from the reference picture)."""
    sx = RefScale.sx

    GRAV = 1750
    JUMP_V = -640
    SPEED = 250
    CLIMB = 190
    NAVY = (4, 8, 68)

    # platforms (x0, x1, top) - one way: you land on them from above
    PLATS = [
        (sx(405), sx(1030), sx(283)),     # 0 top left
        (sx(1148), Config.W, sx(283)),    # 1 top right (treasure)
        (sx(350), sx(1255), sx(487)),     # 2 middle
        (sx(1045), sx(1250), sx(465)),    # 3 stone block on the middle floor
        (sx(553), sx(1625), sx(685)),     # 4 lower
        (sx(55), sx(655), sx(787)),       # 5 start ledge
        (0, Config.W, sx(905)),           # 6 bottom floor
        (sx(1565), Config.W, sx(590)),    # 7 right ledge
    ]
    # ladders (centre x, top y, bottom y)
    LADDERS = [
        (sx(866), sx(283), sx(487)),
        (sx(519), sx(487), sx(787)),
        (sx(1213), sx(487), sx(685)),
        (sx(1077), sx(685), sx(905)),
    ]
    KEY_POS = (sx(865), sx(212))
    CHEST = pygame.Rect(round(sx(1385)), round(sx(150)), round(sx(175)), round(sx(130)))

    # reference-picture boxes of the cut-out sprites
    BOX = {
        "thief_purple": (455, 136, 621, 284), "thief_green": (1013, 301, 1158, 467),
        "thief_red": (817, 536, 984, 688),
        "bag1": (677, 197, 778, 284), "bag2": (1172, 213, 1255, 285), "bag3": (563, 422, 648, 489),
        "bag4": (933, 405, 1023, 491), "bag5": (687, 601, 783, 687), "bag6": (1273, 576, 1387, 687),
        "bag7": (1257, 819, 1353, 909), "key": (820, 162, 910, 262), "barrel": (714, 399, 827, 491),
    }
    # name, native facing, platform index, patrol (left, right), start x
    THIEVES = [
        ("thief_purple", 1, 0, (sx(425), sx(1000)), sx(540)),
        ("thief_green", -1, 3, (sx(1075), sx(1230)), sx(1130)),
        ("thief_red", -1, 4, (sx(600), sx(1450)), sx(900)),
    ]
    BARREL_START, BARREL_END, BARREL_PLAT = sx(1235), sx(330), 2


# =========================================================================== world objects
class Floor:
    """A one-way platform: you land on it from above."""

    def __init__(self, x0, x1, top):
        self.x0, self.x1, self.top = x0, x1, top


class Ladder:
    def __init__(self, cx, top, bottom):
        self.cx, self.top, self.bottom = cx, top, bottom

    def usable(self, hero_cx, feet, going_up):
        if abs(hero_cx - self.cx) <= 30:
            if going_up and self.top + 6 < feet <= self.bottom + 4:
                return True
            if not going_up and self.top - 22 <= feet < self.bottom - 6:
                return True
        return False


class Thief:
    def __init__(self, name, native, plat, span, x, floors):
        self.name, self.native, self.plat = name, native, plat
        self.l, self.r = span
        self.x = x
        self.top = floors[plat].top
        self.dir = -native                 # starts walking the way it faces
        self.alive = True
        self.t = random.random() * 6
        self.fade = 0.0

    def rect(self):
        return pygame.Rect(int(self.x - 28), int(self.top - 104), 56, 104)

    def update(self, dt, hero):
        self.t += dt
        if not self.alive:
            self.fade = max(0, self.fade - dt)
            return
        hero_cx = hero.px + hero.WIDTH / 2
        chase = abs(hero.feet - self.top) < 14 and abs(hero_cx - self.x) < 300 and hero.climb is None
        if chase:
            self.dir = 1 if hero_cx > self.x else -1
        sp = 120 if chase else 70
        self.x += self.dir * sp * dt
        if self.x < self.l:
            self.x, self.dir = self.l, 1
        elif self.x > self.r:
            self.x, self.dir = self.r, -1

    def defeat(self):
        self.alive = False
        self.fade = 0.5

    def draw(self, surf, A):
        bx0, by0, bx1, by1 = LadderData.BOX[self.name]
        width = round(RefScale.sx(bx1 - bx0))
        if self.alive:
            img = A.get("L2_" + self.name, w=width, flip=(self.dir != self.native))
            bob = abs(math.sin(self.t * 9)) * 4
            surf.blit(img, img.get_rect(midbottom=(self.x, self.top + 2 - bob)))
        elif self.fade > 0:
            img = A.get("L2_" + self.name, w=width, flip=(self.dir != self.native)).copy()
            img.set_alpha(int(255 * self.fade / 0.5))
            surf.blit(img, img.get_rect(midbottom=(self.x, self.top + 2)))


class Barrel:
    """The barrel that rolls along the middle floor and falls off its left end."""

    def __init__(self, top):
        self.top = top
        self.x = LadderData.BARREL_START
        self.wait = 1.5
        self.vy = 0.0
        self.y_off = 0.0

    @property
    def rolling(self):
        return self.wait <= 0

    def update(self, dt):
        """Advance the barrel. Returns True on frames where it is rolling (can hurt)."""
        D = LadderData
        if self.wait > 0:
            self.wait -= dt
            if self.wait <= 0:
                self.x, self.y_off, self.vy = D.BARREL_START, 0.0, 0.0
            return False
        if self.x > D.BARREL_END:
            self.x -= 150 * dt
        else:                                               # rolled off the left end: falls away
            self.vy += D.GRAV * 0.5 * dt
            self.y_off += self.vy * dt
            self.x -= 60 * dt
            if self.y_off > 260:
                self.wait = 2.5
        return True

    def hits(self, hero_rect):
        br = pygame.Rect(int(self.x - 30), int(self.top - 66 + self.y_off), 60, 62)
        return hero_rect.colliderect(br.inflate(-8, -6)) and hero_rect.bottom > self.top - 14

    def draw(self, surf, A):
        if self.wait <= 0:
            img = A.get("L2_barrel", w=66)
            rot = pygame.transform.rotate(img, (self.x * 1.2) % 360)
            surf.blit(rot, rot.get_rect(center=(self.x, self.top - 34 + self.y_off)))


class GoldBag:
    VALUE = 10

    def __init__(self, name):
        self.name = name
        self.alive = True
        x0, y0, x1, y1 = LadderData.BOX[name]
        self.box = (x0, y0, x1, y1)
        self.rect = pygame.Rect(int(RefScale.sx(x0)), int(RefScale.sx(y0)), int(RefScale.sx(x1 - x0)), int(RefScale.sx(y1 - y0)))

    def touched_by(self, hero_rect):
        return self.alive and hero_rect.colliderect(self.rect.inflate(-6, -2))

    def draw(self, surf, A):
        if self.alive:
            x0, y0, x1, y1 = self.box
            surf.blit(A.get("L2_" + self.name, w=round(RefScale.sx(x1 - x0))), (RefScale.sx(x0), RefScale.sx(y0)))


class Effect:
    """A short-lived floating text or spark."""

    def __init__(self, x, y, life):
        self.x, self.y, self.life = x, y, life

    def update(self, dt):
        """Moves up and ages. Returns True while it is still alive."""
        self.y -= 40 * dt
        self.life -= dt
        return self.life > 0


class FloatingText(Effect):
    def __init__(self, x, y, life, text):
        super().__init__(x, y, life)
        self.text = text

    def draw(self, surf, ui):
        ui.draw_text(surf, self.text, 34, (self.x, self.y), color=Colors.GOLD, outline=(70, 35, 10))


class Spark(Effect):
    def draw(self, surf, ui):
        pygame.draw.circle(surf, (255, 240, 150), (int(self.x), int(self.y)), int(2 + 6 * self.life / 0.5))


# =========================================================================== hero
class LadderHero(Hero):
    WIDTH, HEIGHT = 34, 96

    def __init__(self, x, y):
        super().__init__(x, y)
        self.on_ground = True
        self.climb = None          # Ladder while climbing
        self.jump_only = False     # last jump request came from SPACE (never grabs a ladder)

    def land_on(self, floors, prev_feet, new_feet):
        r = self.rect()
        best = None
        for f in floors:
            if r.right > f.x0 and r.left < f.x1 and prev_feet <= f.top + 2 and new_feet >= f.top:
                best = f.top if best is None else min(best, f.top)
        return best

    def move(self, dt, d, floors, start_floor):
        """Walking / jumping / falling. Returns True when a jump started this frame."""
        D = LadderData
        self.accelerate(d, dt, D.SPEED)
        self.update_coyote(dt)
        jumped = False
        if self.jump_buf > 0 and self.coyote > 0:
            self.vy = D.JUMP_V
            self.jump_buf = 0
            self.coyote = 0
            self.on_ground = False
            jumped = True
        self.vy = min(self.vy + D.GRAV * dt, 1100)
        self.px = MathUtil.clamp(self.px + self.vx * dt, 0, Config.W - self.WIDTH)
        prev = self.feet
        self.py += self.vy * dt
        new = self.feet
        landed = None
        if self.vy >= 0:
            landed = self.land_on(floors, prev, new)
        if landed is not None:
            self.py = landed - self.HEIGHT
            self.vy = 0
            self.on_ground = True
        else:
            # small step up (the stone block on the middle floor)
            stepped = False
            if self.on_ground and d:
                r = self.rect()
                for f in floors:
                    if r.right > f.x0 and r.left < f.x1 and 0 < new - f.top <= 22:
                        self.py = f.top - self.HEIGHT
                        stepped = True
                        break
            if not stepped:
                self.on_ground = False
                if self.py > Config.H + 60:                  # safety net
                    self.py = start_floor.top - self.HEIGHT
                    self.px = 110
        return jumped

    def draw(self, surf, A, t, invul):
        if self.blinking(invul):
            return
        if self.climb is not None:
            name = "hero_idle"
        elif not self.on_ground:
            name = "hero_jump"
        elif abs(self.vx) > 40:
            name = "hero_run"
        else:
            name = "hero_idle"
        h = 128 if name != "hero_jump" else 132
        flip = self.facing < 0
        if self.climb is not None:
            flip = int(self.py / 18) % 2 == 0           # little hand-over-hand wiggle
        img = A.get(name, h=h, flip=flip)
        bob = int(abs(math.sin(t * 14)) * 5) if name == "hero_run" else 0
        r = self.rect()
        surf.blit(img, img.get_rect(midbottom=(r.centerx, r.bottom + 6 - bob)))


# =========================================================================== the level
class LadderScene(LevelScene):
    LEVEL = 2
    SAY_TIME = 2.2
    PAUSE_RECT = pygame.Rect(1203, 12, 66, 66)

    def __init__(self, game):
        super().__init__(game)
        D = LadderData
        self.has_key = False
        self.fx = []                       # floating texts / sparks
        self.floors = [Floor(*p) for p in D.PLATS]
        self.ladders = [Ladder(*l) for l in D.LADDERS]
        start = self.floors[5]
        self.hero = LadderHero(110.0, start.top - LadderHero.HEIGHT)
        self.thieves = [Thief(*t, self.floors) for t in D.THIEVES]
        self.bags = [GoldBag(k) for k in D.BOX if k.startswith("bag")]
        self.barrel = Barrel(self.floors[D.BARREL_PLAT].top)
        self.btn_left = TouchButton((20, 603, 110, 110))
        self.btn_right = TouchButton((163, 603, 110, 110))
        self.btn_up = TouchButton((1135, 597, 112, 112))
        self.btn_down = TouchButton((1135, 470, 112, 112), "L2_btn_up_ref")
        self.say("Climb up, grab the golden key and open the treasure!", 4.5)
        self.glow = self.make_glow()

    # ------------------------------------------------------------------ helpers
    def make_glow(self):
        r = 70
        g = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
        for i in range(r, 0, -2):
            a = int(120 * (1 - i / r) ** 1.6)
            pygame.draw.circle(g, (255, 236, 140, a), (r, r), i)
        return g

    def ladder_for(self, going_up):
        cx = self.hero.px + self.hero.WIDTH / 2
        f = self.hero.feet
        for lad in self.ladders:
            if lad.usable(cx, f, going_up):
                return lad
        return None

    def near_ladder(self):
        return (self.hero.climb is not None or self.ladder_for(True) is not None
                or self.ladder_for(False) is not None)

    def held(self):
        inp = self.input.poll()
        left = inp.pressed(pygame.K_LEFT, pygame.K_a)
        right = inp.pressed(pygame.K_RIGHT, pygame.K_d)
        up = inp.pressed(pygame.K_UP, pygame.K_w)
        down = inp.pressed(pygame.K_DOWN, pygame.K_s)
        if inp.mouse is not None:
            left = left or inp.touching(self.btn_left)
            right = right or inp.touching(self.btn_right)
            up = up or inp.touching(self.btn_up)
            down = down or (inp.touching(self.btn_down) and self.near_ladder())
        return left, right, up, down

    # ------------------------------------------------------------------ events
    def handle_input(self, e):
        h = self.hero
        if e.type == pygame.KEYDOWN and not self.paused:
            if e.key == pygame.K_SPACE:
                h.request_jump()
                h.jump_only = True
            elif e.key in (pygame.K_UP, pygame.K_w):
                h.request_jump()
                h.jump_only = False
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            if self.btn_up.hit(e.pos):
                h.request_jump()
                h.jump_only = False

    # ------------------------------------------------------------------ logic
    def hurt(self, from_x):
        if not self.take_damage():
            return
        h = self.hero
        h.climb = None
        h.vy = -380
        h.vx = 260 if h.px + h.WIDTH / 2 > from_x else -260
        h.on_ground = False
        self.check_game_over()

    def update_level(self, dt):
        h = self.hero
        h.tick(dt)
        left, right, up, down = self.held()
        d = (1 if right else 0) - (1 if left else 0)
        if d and h.climb is None:
            h.facing = d

        if h.climb is not None:
            self.update_climb(dt, d, up, down)
        else:
            # grab a ladder
            lad = None
            if up:
                lad = self.ladder_for(True)
            if lad is None and down:
                lad = self.ladder_for(False)
            if lad is not None and (up or down) and not (h.jump_buf > 0 and h.jump_only):
                h.climb = lad
                h.vx = h.vy = 0
                h.px = lad.cx - h.WIDTH / 2
                h.jump_buf = 0
            elif h.move(dt, d, self.floors, self.floors[5]):
                self.snd.play("jump")
        self.update_world(dt)
        self.fx = [fx for fx in self.fx if fx.update(dt)]

    def update_climb(self, dt, d, up, down):
        h = self.hero
        lad = h.climb
        top, bot = lad.top, lad.bottom
        h.px = lad.cx - h.WIDTH / 2
        v = (LadderData.CLIMB if down else 0) - (LadderData.CLIMB if up else 0)
        f = h.feet + v * dt
        if h.jump_buf > 0 and h.jump_only:           # jump off the ladder
            h.climb = None
            h.vy = LadderData.JUMP_V * 0.75
            h.vx = d * LadderData.SPEED
            h.jump_buf = 0
            self.snd.play("jump")
            return
        if f <= top:                                  # reached the top floor
            h.py = top - h.HEIGHT
            h.climb = None
            h.on_ground = True
            h.vy = 0
            return
        if f >= bot:                                  # reached the bottom floor
            h.py = bot - h.HEIGHT
            h.climb = None
            h.on_ground = True
            h.vy = 0
            return
        h.py = f - h.HEIGHT
        if d and (f - top < 14 or bot - f < 14):      # step off sideways at a floor
            h.climb = None
            h.py = (top if f - top < 14 else bot) - h.HEIGHT
            h.on_ground = True
        h.jump_buf = 0

    # ---------------------------------------------------------------- world
    def update_world(self, dt):
        D = LadderData
        h = self.hero
        hero = h.rect()
        feet = h.feet
        # thieves
        for th in self.thieves:
            th.update(dt, h)
            if not th.alive:
                continue
            tr = th.rect()
            if hero.colliderect(tr.inflate(-10, -6)):
                if h.vy > 120 and feet < th.top - 62 and h.climb is None:     # stomp
                    th.defeat()
                    h.vy = -520
                    h.on_ground = False
                    self.coins += 20
                    self.fx.append(FloatingText(th.x, th.top - 80, 1.0, "+20"))
                    self.snd.play("stomp")
                else:
                    self.hurt(th.x)
        # rolling barrel on the middle floor
        if self.barrel.update(dt) and self.barrel.hits(hero):
            self.hurt(self.barrel.x)
        # bags
        for bag in self.bags:
            if bag.touched_by(hero):
                bag.alive = False
                self.coins += GoldBag.VALUE
                self.snd.play("coin")
                br = bag.rect
                self.fx.append(FloatingText(br.centerx, br.y, 0.9, "+10"))
                self.burst(br.centerx, br.centery, 26, 8, 0.5)
        # key
        kx, ky = D.KEY_POS
        if not self.has_key and math.hypot(hero.centerx - kx, hero.centery - ky) < 62:
            self.has_key = True
            self.snd.play("good")
            self.say("Golden key found!  Now reach the treasure chest!", 3.0)
            self.burst(kx, ky, 30, 10, 0.6)
        # treasure
        if hero.colliderect(D.CHEST):
            if self.has_key:
                self.win()
            elif self.msg_t <= 0:
                self.say("The chest is locked - find the golden key first!", 2.0)

    def burst(self, cx, cy, radius, count, life):
        """A ring of sparks around (cx, cy)."""
        for k in range(count):
            a = k / count * math.tau
            self.fx.append(Spark(cx + math.cos(a) * radius, cy + math.sin(a) * radius, life))

    # ------------------------------------------------------------------ drawing
    def draw(self, surf):
        A, D = self.A, LadderData
        W, H = Config.W, Config.H
        surf.blit(A.get("L2_bg_ladders", w=W, h=H), (0, 0))
        # key (pulsing glow) and gold bags
        if not self.has_key:
            pulse = 0.85 + 0.15 * math.sin(self.t * 4)
            g = pygame.transform.smoothscale(self.glow, (int(140 * pulse), int(140 * pulse)))
            surf.blit(g, g.get_rect(center=D.KEY_POS))
            bob = math.sin(self.t * 3) * 5
            bx0, by0, bx1, by1 = D.BOX["key"]
            surf.blit(A.get("L2_key", w=round(RefScale.sx(bx1 - bx0))), (RefScale.sx(bx0), RefScale.sx(by0) + bob))
        for bag in self.bags:
            bag.draw(surf, A)
        self.barrel.draw(surf, A)
        for th in self.thieves:
            th.draw(surf, A)
        self.hero.draw(surf, A, self.t, self.invul)
        for fx in self.fx:
            fx.draw(surf, self.ui)
        self.draw_hud(surf)
        if self.near_ladder():
            self.btn_down.draw(surf, A, vflip=True)
        if self.msg_t > 0:
            self.ui.draw_text(surf, self.msg, 36, (W // 2, 158))
        if self.paused:
            self.pause.draw(surf)

    def draw_hud(self, surf):
        A, navy = self.A, LadderData.NAVY
        # lives inside the pill of the picture
        pygame.draw.rect(surf, navy, pygame.Rect(round(RefScale.sx(197)), round(RefScale.sx(47)), round(RefScale.sx(222)), round(RefScale.sx(52))),
                         border_radius=14)
        hw = 36
        for i in range(3):
            img = A.get("L2_heart_big", w=hw, dim=(i >= self.lives))
            surf.blit(img, (round(RefScale.sx(205)) + i * (hw + 14), round(RefScale.sx(52))))
        # coins
        pygame.draw.rect(surf, navy, pygame.Rect(round(RefScale.sx(533)), round(RefScale.sx(47)), round(RefScale.sx(128)), round(RefScale.sx(52))),
                         border_radius=14)
        self.ui.draw_text(surf, "x %d" % self.coins, 36, (round(RefScale.sx(548)), round(RefScale.sx(73))), anchor="midleft")
        # key indicator next to the coin pill
        if self.has_key:
            k = A.get("L2_key", h=44)
            surf.blit(k, k.get_rect(center=(round(RefScale.sx(560)), round(RefScale.sx(128)))))
