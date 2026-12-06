"""Core classes for Ali Baba Adventure.

Everything is a class:
    Config / Colors      - constants (screen size, paths, palette)
    MathUtil             - small math helpers
    Assets               - image loader + scaled-image cache
    TextRenderer         - fonts and outlined text
    UI                   - every drawing widget (buttons, HUD, panels, ...)
    TouchButton          - an on-screen button (rect + artwork)
    InputReader          - keyboard / mouse snapshot for one frame
    PauseMenu            - the pause dialog
    Sound / SaveData     - audio and progress
    Scene                - abstract base of every screen
    Hero                 - base class of the controllable characters
    LevelScene           - base class shared by the three levels
"""
import os
import json
from abc import ABC, abstractmethod

import pygame


# =========================================================================== constants
class Config:
    """Screen size, frame rate, folders and the artwork-panel geometry."""
    W, H, FPS = 1280, 720, 60
    BASE = os.path.dirname(os.path.abspath(__file__))
    IMG_DIR = os.path.join(BASE, "assets", "images")
    SND_DIR = os.path.join(BASE, "assets", "sounds")
    SAVE_FILE = os.path.join(BASE, "save.json")
    # panels: art is 768x512 and is shown scaled into the 1280x720 screen
    PANEL_SCALE = H / 512.0
    PANEL_X0 = (W - int(768 * PANEL_SCALE)) // 2


class Colors:
    GOLD = (255, 210, 60)
    WHITE = (255, 255, 255)
    DARK = (40, 22, 10)
    GREEN = (46, 160, 60)
    BLUE = (40, 120, 220)
    PURPLE = (110, 60, 170)
    RED = (210, 60, 60)
    WOOD = (70, 35, 10)


class MathUtil:
    @staticmethod
    def clamp(v, lo, hi):
        return max(lo, min(hi, v))


# =========================================================================== assets
class Assets:
    """Loads every PNG found under assets/images (any sub folder) by its file name."""

    def __init__(self):
        self.paths = {}
        for root, _dirs, files in os.walk(Config.IMG_DIR):
            for f in files:
                if f.lower().endswith(".png"):
                    self.paths[os.path.splitext(f)[0]] = os.path.join(root, f)
        self._raw = {}
        self._scaled = {}

    def img(self, name):
        if name not in self._raw:
            self._raw[name] = pygame.image.load(self.paths[name]).convert_alpha()
        return self._raw[name]

    def get(self, name, w=None, h=None, flip=False, vflip=False, tint=None, dim=False):
        """Return a (cached) scaled copy. Give w and/or h (aspect ratio is kept)."""
        key = (name, w, h, flip, vflip, tint, dim)
        if key in self._scaled:
            return self._scaled[key]
        s = self.img(name)
        ow, oh = s.get_size()
        if w is None and h is None:
            out = s.copy()
        else:
            if w is None:
                w = max(1, round(ow * h / oh))
            elif h is None:
                h = max(1, round(oh * w / ow))
            out = pygame.transform.smoothscale(s, (int(w), int(h)))
        if flip or vflip:
            out = pygame.transform.flip(out, flip, vflip)
        if tint:
            out = out.copy()
            out.fill(tint, special_flags=pygame.BLEND_RGB_ADD)
        if dim:
            out = out.copy()
            out.fill((70, 70, 70, 255), special_flags=pygame.BLEND_RGBA_MULT)
        self._scaled[key] = out
        return out


# =========================================================================== text
class TextRenderer:
    """Caches fonts and renders (outlined) text surfaces."""
    FONT_NAMES = "arialblack,arialrounded,verdana,arial"
    CACHE_LIMIT = 700

    def __init__(self):
        self._fonts = {}
        self._cache = {}

    def font(self, size):
        if size not in self._fonts:
            f = None
            try:
                f = pygame.font.SysFont(self.FONT_NAMES, size)
            except Exception:
                f = None
            if f is None:
                f = pygame.font.Font(None, int(size * 1.2))
            self._fonts[size] = f
        return self._fonts[size]

    def surface(self, text, size, color=Colors.WHITE, outline=Colors.DARK, ow=3):
        key = (text, size, color, outline, ow)
        s = self._cache.get(key)
        if s is not None:
            return s
        f = self.font(size)
        base = f.render(text, True, color)
        if ow > 0:
            o = f.render(text, True, outline)
            w, h = base.get_size()
            s = pygame.Surface((w + 2 * ow, h + 2 * ow), pygame.SRCALPHA)
            for dx in range(-ow, ow + 1):
                for dy in range(-ow, ow + 1):
                    if dx * dx + dy * dy <= ow * ow + 1:
                        s.blit(o, (ow + dx, ow + dy))
            s.blit(base, (ow, ow))
        else:
            s = base
        if len(self._cache) > self.CACHE_LIMIT:
            self._cache.clear()
        self._cache[key] = s
        return s

    def draw(self, surf, text, size, pos, color=Colors.WHITE, outline=Colors.DARK, ow=3, anchor="center"):
        s = self.surface(str(text), size, color, outline, ow)
        r = s.get_rect()
        setattr(r, anchor, (int(pos[0]), int(pos[1])))
        surf.blit(s, r)
        return r


# =========================================================================== UI widgets
class UI:
    """All the shared drawing code: text, buttons, HUD, dim overlay, artwork panels."""
    PLAQUE_H = 62

    def __init__(self, assets):
        self.A = assets
        self.texts = TextRenderer()
        self._dim_cache = {}
        self._panel_cache = {}

    # ---- text
    def draw_text(self, surf, text, size, pos, color=Colors.WHITE, outline=Colors.DARK, ow=3, anchor="center"):
        return self.texts.draw(surf, text, size, pos, color, outline, ow, anchor)

    # ---- basic widgets
    def draw_button(self, surf, rect, text, base=Colors.GREEN, size=32):
        r = pygame.Rect(rect)
        pygame.draw.rect(surf, (25, 20, 20), r.move(0, 5), border_radius=18)
        pygame.draw.rect(surf, Colors.GOLD, r, border_radius=18)
        inner = r.inflate(-8, -8)
        pygame.draw.rect(surf, base, inner, border_radius=15)
        light = tuple(min(255, c + 45) for c in base)
        pygame.draw.rect(surf, light, (inner.x + 6, inner.y + 4, inner.w - 12, max(4, inner.h // 2 - 4)),
                         border_radius=12)
        self.draw_text(surf, text, size, r.center)
        return r

    def draw_pill(self, surf, rect, color=(26, 48, 82)):
        r = pygame.Rect(rect)
        pygame.draw.rect(surf, color, r, border_radius=r.h // 2)
        pygame.draw.rect(surf, (150, 190, 230), r, 3, border_radius=r.h // 2)

    def draw_dim(self, surf, alpha=150):
        s = self._dim_cache.get(alpha)
        if s is None:
            s = pygame.Surface((Config.W, Config.H), pygame.SRCALPHA)
            s.fill((0, 0, 0, alpha))
            self._dim_cache[alpha] = s
        surf.blit(s, (0, 0))

    def draw_hearts(self, surf, lives, x, y, size=40, maxl=3, gap=6):
        for i in range(maxl):
            img = self.A.get("heart", w=size, dim=(i >= lives))
            surf.blit(img, (x + i * (size + gap), y))

    def draw_plaque(self, surf, rect):
        """One wooden plaque (same art as the Level title) stretched to rect. Returns the rect."""
        r = pygame.Rect(rect)
        surf.blit(self.A.get("plaque_blank", w=r.w, h=r.h), r)
        return r

    def draw_dialog_box(self, surf, box, title, title_size):
        """Brown dialog frame with a gold border and a title (pause / settings)."""
        pygame.draw.rect(surf, (60, 34, 20), box.move(0, 6), border_radius=26)
        pygame.draw.rect(surf, (150, 92, 44), box, border_radius=26)
        pygame.draw.rect(surf, Colors.GOLD, box, 5, border_radius=26)
        self.draw_text(surf, title, title_size, (box.centerx, box.y + 52 if title_size == 52 else box.y + 48))

    # ---- HUD
    def draw_hud(self, surf, lives, coins, title, has_key=None, key_slots=None):
        """Top HUD - every element sits on the same wooden plaque as the Level title, with no overlaps.
        has_key: bool (one golden key)   key_slots: (collected, total) for several keys."""
        A, W, wood, ph = self.A, Config.W, Colors.WOOD, self.PLAQUE_H
        # lives
        r = self.draw_plaque(surf, (74, 22, 170, ph))
        surf.blit(A.get("hero_head", h=80), (16, 13))
        self.draw_text(surf, "x %d" % lives, 34, (r.x + 58, r.centery - 1), outline=wood, anchor="midleft")
        # coins
        r = self.draw_plaque(surf, (296, 22, 164, ph))
        surf.blit(A.get("coin_icon", h=70), (r.x - 34, r.centery - 35))
        self.draw_text(surf, "x %d" % coins, 34, (r.x + 50, r.centery - 1), outline=wood, anchor="midleft")
        # level title (centre)
        r = self.draw_plaque(surf, (W // 2 - 150, 12, 300, 78))
        self.draw_text(surf, title, 38, (r.centerx, r.centery - 2), color=Colors.WHITE, outline=wood)
        # keys (right of the title)
        if key_slots is not None:
            got, total = key_slots
            r = self.draw_plaque(surf, (W // 2 + 170, 22, 28 + total * 46, ph))
            for i in range(total):
                k = A.get("key1" if total > 1 else "key", h=44, dim=(i >= got))
                surf.blit(k, k.get_rect(center=(r.x + 14 + 23 + i * 46, r.centery - 1)))
        elif has_key is not None:
            r = self.draw_plaque(surf, (W // 2 + 170, 22, 100, ph))
            k = A.get("key", h=50, dim=not has_key)
            surf.blit(k, k.get_rect(center=(r.centerx, r.centery - 1)))
        pr = pygame.Rect(W - 100, 10, 84, 84)
        surf.blit(A.get("btn_pause", w=84), pr)
        return pr

    # ---- artwork panels (art 768x512 shown in 1280x720)
    @staticmethod
    def pxy(x, y):
        return (Config.PANEL_X0 + x * Config.PANEL_SCALE, y * Config.PANEL_SCALE)

    @staticmethod
    def prect(x0, y0, x1, y1):
        s, ox = Config.PANEL_SCALE, Config.PANEL_X0
        return pygame.Rect(round(ox + x0 * s), round(y0 * s), round((x1 - x0) * s), round((y1 - y0) * s))

    def draw_panel_bg(self, surf, name):
        """Full-screen artwork (baked to 1280x720 by tools/bake_assets.py). No dark overlay."""
        s = self._panel_cache.get(name)
        if s is None:
            img = self.A.img(name).convert()
            if img.get_size() != (Config.W, Config.H):
                img = pygame.transform.smoothscale(img, (Config.W, Config.H))
            s = img
            self._panel_cache[name] = s
        surf.blit(s, (0, 0))


class TouchButton:
    """An on-screen button: a rectangle plus the name of its artwork."""

    def __init__(self, rect, image=None, width=None):
        self.rect = pygame.Rect(rect)
        self.image = image
        self.width = width if width is not None else self.rect.w

    def hit(self, pos):
        return self.rect.collidepoint(pos)

    def draw(self, surf, assets, **kw):
        surf.blit(assets.get(self.image, w=self.width, **kw), self.rect)


class InputReader:
    """Snapshot of the keyboard and the left mouse button for the current frame."""

    def __init__(self):
        self.keys = None
        self.mouse = None

    def poll(self):
        self.keys = pygame.key.get_pressed()
        self.mouse = pygame.mouse.get_pos() if pygame.mouse.get_pressed()[0] else None
        return self

    def pressed(self, *codes):
        return any(self.keys[c] for c in codes)

    def touching(self, button):
        return self.mouse is not None and button.hit(self.mouse)


class PauseMenu:
    """Simple pause dialog used by the levels."""

    def __init__(self, ui):
        self.ui = ui
        W = Config.W
        self.box = pygame.Rect(W // 2 - 220, 170, 440, 380)
        self.btns = {
            "resume": pygame.Rect(self.box.x + 60, self.box.y + 100, 320, 70),
            "restart": pygame.Rect(self.box.x + 60, self.box.y + 190, 320, 70),
            "home": pygame.Rect(self.box.x + 60, self.box.y + 280, 320, 70),
        }

    def draw(self, surf):
        ui = self.ui
        ui.draw_dim(surf, 170)
        ui.draw_dialog_box(surf, self.box, "Paused", 52)
        ui.draw_button(surf, self.btns["resume"], "Resume", Colors.GREEN)
        ui.draw_button(surf, self.btns["restart"], "Restart", Colors.PURPLE)
        ui.draw_button(surf, self.btns["home"], "Home", Colors.BLUE)

    def click(self, pos):
        for k, r in self.btns.items():
            if r.collidepoint(pos):
                return k
        return None


# =========================================================================== sound
class Sound:
    def __init__(self, save):
        self.save = save
        self.ok = True
        self.sounds = {}
        self._music_ch = None
        try:
            pygame.mixer.init()
            for f in os.listdir(Config.SND_DIR):
                if f.endswith(".wav"):
                    self.sounds[f[:-4]] = pygame.mixer.Sound(os.path.join(Config.SND_DIR, f))
            for k, v in self.sounds.items():
                v.set_volume(0.35 if k == "music" else 0.6)
        except Exception:
            self.ok = False

    def play(self, name):
        if self.ok and self.save.d.get("sound", True) and name in self.sounds:
            try:
                self.sounds[name].play()
            except Exception:
                pass

    def music(self):
        if not self.ok or "music" not in self.sounds:
            return
        try:
            if self.save.d.get("music", True):
                if not self._music_ch or not self._music_ch.get_busy():
                    self._music_ch = self.sounds["music"].play(loops=-1)
            elif self._music_ch:
                self._music_ch.stop()
                self._music_ch = None
        except Exception:
            pass


# =========================================================================== save
class SaveData:
    DEFAULT = {"coins": 0, "unlocked": 1, "stars": {"1": 0, "2": 0, "3": 0}, "music": True, "sound": True}

    def __init__(self):
        self.d = json.loads(json.dumps(self.DEFAULT))
        try:
            with open(Config.SAVE_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            for k, v in data.items():
                self.d[k] = v
        except Exception:
            pass

    def save(self):
        try:
            with open(Config.SAVE_FILE, "w", encoding="utf-8") as f:
                json.dump(self.d, f)
        except Exception:
            pass

    def reset(self):
        keep = (self.d.get("music", True), self.d.get("sound", True))
        self.d = json.loads(json.dumps(self.DEFAULT))
        self.d["music"], self.d["sound"] = keep
        self.save()

    def complete(self, level, stars, coins):
        k = str(level)
        self.d["stars"][k] = max(self.d["stars"].get(k, 0), stars)
        self.d["coins"] += coins
        self.d["unlocked"] = max(self.d["unlocked"], min(3, level + 1))
        self.save()


# =========================================================================== scenes
class Scene(ABC):
    """Abstract base of every screen. The Game calls handle / update / draw every frame."""

    def __init__(self, game):
        self.game = game
        self.A = game.assets
        self.snd = game.snd
        self.ui = game.ui

    def handle(self, e):
        pass

    def update(self, dt):
        pass

    @abstractmethod
    def draw(self, surf):
        ...


class Hero:
    """Position, velocity and jump helpers shared by the controllable characters."""
    WIDTH, HEIGHT = 44, 86
    ACCEL = 2600

    def __init__(self, x, y):
        self.px, self.py = x, y
        self.vx = self.vy = 0.0
        self.facing = 1
        self.on_ground = False
        self.coyote = 0.0
        self.jump_buf = 0.0

    def rect(self):
        return pygame.Rect(int(self.px), int(self.py), self.WIDTH, self.HEIGHT)

    @property
    def feet(self):
        return self.py + self.HEIGHT

    def tick(self, dt):
        self.jump_buf = max(0, self.jump_buf - dt)

    def request_jump(self):
        self.jump_buf = 0.12

    def accelerate(self, direction, dt, speed):
        self.vx += MathUtil.clamp(direction * speed - self.vx, -self.ACCEL * dt, self.ACCEL * dt)

    def update_coyote(self, dt):
        self.coyote = 0.1 if self.on_ground else max(0, self.coyote - dt)

    @staticmethod
    def blinking(invul):
        """True on the frames where the hero is hidden during the invulnerability flicker."""
        return invul > 0 and int(invul * 12) % 2 == 0


class LevelScene(Scene):
    """Base of the three levels: lives, coins, stars, pause menu, messages and the frame template.

    Subclasses implement  update_level(dt), handle_input(e)  and  draw(surf)."""
    LEVEL = 0
    START_LIVES = 3
    SAY_TIME = 2.0
    PAUSE_RECT = pygame.Rect(Config.W - 100, 10, 84, 84)

    def __init__(self, game):
        super().__init__(game)
        self.pause = PauseMenu(self.ui)
        self.paused = False
        self.input = InputReader()
        self.t = 0.0
        self.lives = self.START_LIVES
        self.lost = 0
        self.coins = 0
        self.invul = 0.0
        self.done = False
        self.msg, self.msg_t = "", 0.0

    # ---- messages / score
    def say(self, m, t=None):
        self.msg, self.msg_t = m, (self.SAY_TIME if t is None else t)

    def star_rating(self):
        return 3 if self.lost == 0 else (2 if self.lost == 1 else 1)

    # ---- life cycle helpers
    def take_damage(self):
        """Common part of being hurt. Returns False while invulnerable / finished."""
        if self.invul > 0 or self.done:
            return False
        self.lives -= 1
        self.lost += 1
        self.invul = 1.6
        self.snd.play("hurt")
        return True

    def check_game_over(self):
        if self.lives <= 0:
            self.done = True
            self.game.show_game_over(self.LEVEL)

    def win(self):
        self.done = True
        self.game.show_complete(self.LEVEL, self.star_rating(), self.coins)

    def restart(self):
        self.game.start_level(self.LEVEL)

    # ---- events (template)
    def handle(self, e):
        if e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE:
            self.paused = not self.paused
            return
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            if self.paused:
                self.handle_pause_click(e.pos)
                return
            if self.PAUSE_RECT.collidepoint(e.pos):
                self.paused = True
                return
        self.handle_input(e)

    def handle_pause_click(self, pos):
        act = self.pause.click(pos)
        if act == "resume":
            self.paused = False
        elif act == "restart":
            self.restart()
        elif act == "home":
            self.game.go_menu()

    def handle_input(self, e):
        pass

    # ---- update (template)
    def update(self, dt):
        if self.paused or self.done:
            return
        self.t += dt
        self.invul = max(0, self.invul - dt)
        self.msg_t = max(0, self.msg_t - dt)
        self.update_level(dt)

    def update_level(self, dt):
        pass
