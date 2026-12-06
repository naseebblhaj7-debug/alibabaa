"""Main menu, level complete and game over screens (built on the artwork panels)."""
import math

import pygame

from core import Scene, Config, Colors, MathUtil
from level_platformer import PlatformerScene
from level_ladders import LadderScene
from level_temple import TempleScene


class LevelFactory:
    """Creates the scene of level n (1 platformer, 2 ladders & gold bags, 3 temple maze)."""
    LEVELS = {1: PlatformerScene, 2: LadderScene}

    @classmethod
    def create(cls, game, n):
        return cls.LEVELS.get(n, TempleScene)(game)


# =========================================================================== MENU
class SettingsDialog:
    """The settings box of the menu (geometry + drawing)."""

    def __init__(self, ui):
        self.ui = ui
        self.box = pygame.Rect(Config.W // 2 - 230, 150, 460, 430)
        bx = self.box
        self.rects = {
            "sound": pygame.Rect(bx.x + 50, bx.y + 90, 360, 68),
            "music": pygame.Rect(bx.x + 50, bx.y + 175, 360, 68),
            "reset": pygame.Rect(bx.x + 50, bx.y + 260, 360, 68),
            "close": pygame.Rect(bx.x + 50, bx.y + 345, 360, 68),
        }

    def hit(self, pos):
        for k, r in self.rects.items():
            if r.collidepoint(pos):
                return k
        return None

    def draw(self, surf, save, confirm_reset):
        ui, rs, bx = self.ui, self.rects, self.box
        s = save
        ui.draw_dim(surf, 180)
        ui.draw_dialog_box(surf, bx, "Settings", 48)
        ui.draw_button(surf, rs["sound"], "Sound: " + ("ON" if s.d.get("sound", True) else "OFF"), Colors.GREEN)
        ui.draw_button(surf, rs["music"], "Music: " + ("ON" if s.d.get("music", True) else "OFF"), Colors.PURPLE)
        ui.draw_button(surf, rs["reset"], "Tap again to confirm" if confirm_reset else "Reset progress",
                       Colors.RED, 28 if confirm_reset else 32)
        ui.draw_button(surf, rs["close"], "Close", Colors.BLUE)


class MenuScene(Scene):
    LEVEL_RECTS = [(245, 200, 380, 388), (385, 200, 520, 388), (525, 200, 660, 388)]

    def __init__(self, game):
        super().__init__(game)
        self.sel = MathUtil.clamp(game.save.d["unlocked"], 1, 3)
        self.settings = False
        self.dialog = SettingsDialog(self.ui)
        self.confirm_reset = False
        self.toast = ""
        self.toast_t = 0
        self.t = 0
        self.page = 0  # 0 = home (one Play button), 1 = level select + Start

    # ---- helpers
    def level_rect(self, i):
        return self.ui.prect(*self.LEVEL_RECTS[i])

    def back_rect(self):
        return pygame.Rect(18, 18, 150, 60)

    def say(self, msg):
        self.toast, self.toast_t = msg, 2.0

    # ---- events
    def handle(self, e):
        if e.type != pygame.MOUSEBUTTONDOWN or e.button != 1:
            return
        pos = e.pos
        if self.settings:
            self.handle_settings_click(pos)
            return
        if self.page == 1 and self.handle_level_select_click(pos):
            return
        self.handle_main_click(pos)

    def handle_settings_click(self, pos):
        s = self.game.save
        hit = self.dialog.hit(pos)
        if hit == "sound":
            s.d["sound"] = not s.d.get("sound", True)
            s.save()
            self.snd.play("click")
        elif hit == "music":
            s.d["music"] = not s.d.get("music", True)
            s.save()
            self.snd.music()
        elif hit == "reset":
            if self.confirm_reset:
                s.reset()
                self.sel = 1
                self.confirm_reset = False
                self.say("Progress reset")
            else:
                self.confirm_reset = True
        elif hit == "close":
            self.settings = False
            self.confirm_reset = False

    def handle_level_select_click(self, pos):
        """Returns True when the click was consumed."""
        s = self.game.save
        for i in range(3):
            if self.level_rect(i).collidepoint(pos):
                if i + 1 <= s.d["unlocked"]:
                    self.sel = i + 1
                    self.snd.play("click")
                else:
                    self.say("Finish the previous level first!")
                    self.snd.play("bad")
                return True
        if self.back_rect().collidepoint(pos):
            self.snd.play("click")
            self.page = 0
            return True
        return False

    def handle_main_click(self, pos):
        s = self.game.save
        prect = self.ui.prect
        play_rect = prect(240, 412, 522, 500) if self.page == 0 else prect(292, 398, 582, 492)
        if play_rect.collidepoint(pos):
            self.snd.play("click")
            if self.page == 0:
                self.page = 1
            else:
                self.game.start_level(self.sel)
        elif prect(632, 18, 694, 80).collidepoint(pos):
            on = not (s.d.get("sound", True) or s.d.get("music", True))
            s.d["sound"] = on
            s.d["music"] = on
            s.save()
            self.snd.music()
        elif prect(696, 18, 756, 80).collidepoint(pos):
            self.settings = True

    def update(self, dt):
        self.t += dt
        if self.toast_t > 0:
            self.toast_t -= dt

    # ---- drawing
    def draw(self, surf):
        A, ui = self.A, self.ui
        W, H = Config.W, Config.H
        s = self.game.save
        ui.draw_panel_bg(surf, "bg_menu" if self.page == 1 else "bg_menu_clean")
        if self.page == 1:
            # the artwork says PLAY; cover it with our own Start button
            ui.draw_button(surf, ui.prect(288, 396, 586, 494), "Start", Colors.GREEN, 52)
            ui.draw_button(surf, self.back_rect(), "Back", Colors.BLUE, 30)
        for i in range(3 if self.page == 1 else 0):
            self.draw_level_slot(surf, i)
        # total coins
        surf.blit(A.get("coin_icon", h=52), (18, H - 70))
        ui.draw_text(surf, "x %d" % s.d["coins"], 34, (80, H - 44), anchor="midleft")
        if not (s.d.get("sound", True) or s.d.get("music", True)):
            r = ui.prect(632, 18, 694, 80)
            pygame.draw.line(surf, Colors.RED, r.topleft, r.bottomright, 6)
        if self.toast_t > 0:
            ui.draw_text(surf, self.toast, 34, (W // 2, H - 40))
        if self.settings:
            self.dialog.draw(surf, s, self.confirm_reset)

    def draw_level_slot(self, surf, i):
        A, ui = self.A, self.ui
        s = self.game.save
        r = self.level_rect(i)
        cx = (self.LEVEL_RECTS[i][0] + self.LEVEL_RECTS[i][2]) / 2
        earned = s.d["stars"].get(str(i + 1), 0)
        for k in range(earned):
            star = A.get("star_gold", w=44)
            x, y = ui.pxy(cx - 30 + 30 * k, 348)
            surf.blit(star, star.get_rect(center=(x, y)))
        if i + 1 > s.d["unlocked"]:
            shade = pygame.Surface(r.size, pygame.SRCALPHA)
            pygame.draw.rect(shade, (0, 0, 0, 165), shade.get_rect(), border_radius=26)
            surf.blit(shade, r)
            self.draw_lock(surf, r.center)
        if i + 1 == self.sel:
            pulse = 4 + int(2 * math.sin(self.t * 6))
            pygame.draw.rect(surf, Colors.WHITE, r.inflate(10 + pulse, 10 + pulse), 4, border_radius=28)

    def draw_lock(self, surf, c):
        x, y = c
        pygame.draw.arc(surf, (230, 230, 230), (x - 20, y - 52, 40, 44), 0, math.pi, 8)
        pygame.draw.rect(surf, Colors.GOLD, (x - 30, y - 22, 60, 48), border_radius=8)
        pygame.draw.circle(surf, (60, 40, 10), (x, y + 2), 7)


# =========================================================================== LEVEL COMPLETE
class CompleteScene(Scene):
    def __init__(self, game, level, stars, coins):
        super().__init__(game)
        self.level, self.stars, self.coins = level, stars, coins
        self.t = 0
        game.save.complete(level, stars, coins + 50)
        self.snd.play("win")

    def handle(self, e):
        if e.type != pygame.MOUSEBUTTONDOWN or e.button != 1:
            return
        prect = self.ui.prect
        if prect(275, 383, 470, 473).collidepoint(e.pos):
            self.snd.play("click")
            self.game.go_menu()
        elif prect(485, 383, 720, 473).collidepoint(e.pos):
            self.snd.play("click")
            if self.level >= 3:
                self.game.go_menu()
            else:
                self.game.start_level(self.level + 1)

    def update(self, dt):
        self.t += dt

    def draw(self, surf):
        A, ui = self.A, self.ui
        PS = Config.PANEL_SCALE
        ui.draw_panel_bg(surf, "bg_complete")
        # replace the lettering of the banner with the real level number (same golden lettering as the art)
        w = round(394 * PS)
        x, y = ui.pxy(265, 14)
        surf.blit(A.get("banner_blank", w=w), (x, y))
        surf.blit(A.get("title_complete_%d" % self.level, w=w), (x, y))
        # grey out the stars that were not earned
        for k, (sx, sy) in enumerate([(381, 245), (472, 235), (562, 245)]):
            if k >= self.stars:
                dim = A.get("star_dim", w=round(104 * PS * 0.8))
                x, y = ui.pxy(sx, sy)
                surf.blit(dim, dim.get_rect(center=(x, y)))
        # extra info
        ui.draw_text(surf, "Coins collected: %d" % self.coins, 30, ui.pxy(470, 332), anchor="center")


# =========================================================================== GAME OVER
class GameOverScene(Scene):
    def __init__(self, game, level):
        super().__init__(game)
        self.level = level
        self.snd.play("lose")

    def handle(self, e):
        if e.type != pygame.MOUSEBUTTONDOWN or e.button != 1:
            return
        prect = self.ui.prect
        if prect(327, 268, 512, 353).collidepoint(e.pos):
            self.snd.play("click")
            self.game.go_menu()
        elif prect(527, 268, 712, 353).collidepoint(e.pos):
            self.snd.play("click")
            self.game.start_level(self.level)

    def draw(self, surf):
        self.ui.draw_panel_bg(surf, "bg_over")
