"""Step 3: removes the sprites from the reference picture to get the clean level-2 background."""
import os
import cv2
import numpy as np


class BackgroundInpainter:
    HERE = os.path.dirname(os.path.abspath(__file__))
    EXTRA = {'barrel_lines': (684, 408, 718, 482), 'dust': (150, 735, 235, 787), 'plume': (272, 553, 358, 604)}
    CLIP = {'thief_purple': 283, 'bag1': 283, 'bag2': 283, 'thief_green': 463, 'bag3': 487, 'bag4': 487,
            'barrel': 487, 'barrel_lines': 487, 'bag5': 685, 'thief_red': 685, 'bag6': 685, 'bag7': 905,
            'hero': 789, 'dust': 789, 'plume': 789}

    def __init__(self, folder=None):
        self.folder = folder or self.HERE
        self.img = cv2.imread(os.path.join(self.folder, 'src.png')).astype(np.float32)
        self.H, self.W = self.img.shape[:2]
        self.masks = dict(np.load(os.path.join(self.folder, 'masks.npz')))

    @staticmethod
    def is_gold(c):
        """BGR pixel looks like the golden background haze."""
        return c[2] > 165 and c[1] > 105 and c[0] < 125

    def add_extra_masks(self):
        H, W = self.H, self.W
        for k, (x0, y0, x1, y1) in self.EXTRA.items():
            m = np.zeros((H, W), np.uint8)
            cv2.rectangle(m, (x0, y0), (x1, y1), 1, -1)
            self.masks[k] = m
        m = np.zeros((H, W), np.uint8)
        cv2.circle(m, (862, 212), 112, 1, -1)
        m[268:, :] = 0
        self.masks['key_glow'] = m

    def combined_mask(self):
        H, W = self.H, self.W
        K = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (19, 19))
        allm = np.zeros((H, W), np.uint8)
        for k, m in self.masks.items():
            d = cv2.dilate(m, K)
            if k in self.CLIP:
                d[self.CLIP[k]:, :] = 0
            allm |= d
        return allm

    def fill(self, allm):
        H, W = self.H, self.W
        out = self.img.copy()
        gold = self.is_gold
        filled = np.zeros((H, W), bool)
        for y in range(H):
            row = allm[y]
            if not row.any():
                continue
            xs = np.flatnonzero(np.diff(np.concatenate([[0], row, [0]])))
            for a, b in zip(xs[0::2], xs[1::2]):
                l0 = max(0, a - 8)
                r1 = min(W, b + 8)
                L = out[y, l0:max(l0 + 1, a - 2)].mean(0)
                R = out[y, min(W - 1, b + 2):r1].mean(0) if b + 2 < r1 else out[y, min(W - 1, b)]
                gl, gr = gold(L), gold(R)
                if gl and gr and y > 0:
                    out[y, a:b] = out[y - 1, a:b]            # keep the haze of the row above
                else:
                    if gl:
                        L = R
                    if gr:
                        R = L
                    t = np.linspace(0, 1, b - a)[:, None]
                    out[y, a:b] = L * (1 - t) + R * t
                filled[y, a:b] = True
        return out, filled

    def run(self):
        self.add_extra_masks()
        out, filled = self.fill(self.combined_mask())
        sm = cv2.GaussianBlur(out, (0, 0), 3.5)
        f3 = filled[..., None]
        out = np.where(f3, sm, out)
        rng = np.random.default_rng(1)
        out = np.where(f3, out + rng.normal(0, 2.0, out.shape).astype(np.float32), out)
        out = np.clip(out, 0, 255).astype(np.uint8)
        cv2.imwrite(os.path.join(self.folder, 'clean_final.png'), out)
        cv2.imwrite(os.path.join(self.folder, 'clean_prev4.png'),
                    cv2.resize(out, (1280, 720), interpolation=cv2.INTER_AREA))


if __name__ == "__main__":
    BackgroundInpainter().run()
