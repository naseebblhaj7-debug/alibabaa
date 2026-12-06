"""Ali Baba Adventure - run with:  python main.py"""
import sys

import pygame

from core import Config, Assets, Sound, SaveData, UI
from screens import MenuScene, CompleteScene, GameOverScene, LevelFactory


class Game:
    """Owns the window, the shared services and the active scene."""

    def __init__(self):
        pygame.mixer.pre_init(22050, -16, 1, 512)
        pygame.init()
        pygame.display.set_caption("Ali Baba Adventure")
        try:
            self.screen = pygame.display.set_mode((Config.W, Config.H), pygame.SCALED | pygame.RESIZABLE)
        except Exception:
            self.screen = pygame.display.set_mode((Config.W, Config.H))
        self.clock = pygame.time.Clock()
        self.assets = Assets()
        self.save = SaveData()
        self.snd = Sound(self.save)
        self.ui = UI(self.assets)
        self.scene = None
        self.go_menu()

    # ---- scene switching
    def go_menu(self):
        self.scene = MenuScene(self)

    def start_level(self, n):
        self.scene = LevelFactory.create(self, n)

    def show_complete(self, level, stars, coins):
        self.scene = CompleteScene(self, level, stars, coins)

    def show_game_over(self, level):
        self.scene = GameOverScene(self, level)

    # ---- main loop
    def run(self):
        running = True
        while running:
            dt = min(self.clock.tick(Config.FPS) / 1000.0, 0.05)
            for e in pygame.event.get():
                if e.type == pygame.QUIT:
                    running = False
                elif e.type == pygame.KEYDOWN and e.key == pygame.K_F11:
                    try:
                        pygame.display.toggle_fullscreen()
                    except Exception:
                        pass
                else:
                    self.scene.handle(e)
            self.snd.music()
            self.scene.update(dt)
            self.scene.draw(self.screen)
            pygame.display.flip()
        pygame.quit()
        sys.exit()


if __name__ == "__main__":
    Game().run()
