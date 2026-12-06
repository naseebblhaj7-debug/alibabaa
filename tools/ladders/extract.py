"""Step 1: cuts the sprites out of the reference picture (src.png) with GrabCut and saves masks.npz."""
import os
import cv2
import numpy as np


class SpriteMaskExtractor:
    HERE = os.path.dirname(os.path.abspath(__file__))
    OBJ = {
        'thief_purple': (455, 128, 632, 284),
        'thief_green': (1003, 296, 1168, 464),
        'thief_red': (808, 528, 985, 686),
        'hero': (183, 553, 388, 790),
        'bag1': (680, 196, 775, 282), 'bag2': (1172, 212, 1256, 284), 'bag3': (566, 422, 645, 487),
        'bag4': (936, 406, 1020, 488), 'bag5': (690, 602, 780, 687), 'bag6': (1276, 575, 1384, 684),
        'bag7': (1260, 822, 1350, 906),
        'key': (815, 158, 912, 262), 'barrel': (708, 396, 832, 488),
    }
    BLADE = {'thief_purple': (552, 185, 622, 262), 'thief_green': (1006, 378, 1058, 446),
             'thief_red': (813, 588, 887, 664)}
    HAND = {'thief_green': (1040, 412, 1074, 447), 'thief_red': (843, 624, 887, 658)}

    def __init__(self, folder=None):
        self.folder = folder or self.HERE
        self.img = cv2.imread(os.path.join(self.folder, 'src.png'))
        self.H, self.W = self.img.shape[:2]
        self.hsv = cv2.cvtColor(self.img, cv2.COLOR_BGR2HSV)

    def grab(self, rect, it=6):
        img, H, W = self.img, self.H, self.W
        x0, y0, x1, y1 = rect
        mask = np.zeros((H, W), np.uint8)
        mask[:] = cv2.GC_BGD
        mask[y0:y1, x0:x1] = cv2.GC_PR_BGD
        # inner core = probable foreground
        cx0, cy0, cx1, cy1 = x0 + (x1 - x0) // 5, y0 + (y1 - y0) // 5, x1 - (x1 - x0) // 5, y1 - (y1 - y0) // 8
        mask[cy0:cy1, cx0:cx1] = cv2.GC_PR_FGD
        bgd = np.zeros((1, 65), np.float64)
        fgd = np.zeros((1, 65), np.float64)
        cv2.grabCut(img, mask, None, bgd, fgd, it, cv2.GC_INIT_WITH_MASK)
        m = ((mask == cv2.GC_FGD) | (mask == cv2.GC_PR_FGD)).astype(np.uint8)
        # keep largest component, fill holes
        n, lab, st, _ = cv2.connectedComponentsWithStats(m)
        if n > 1:
            keep = [i for i in range(1, n) if st[i, cv2.CC_STAT_AREA] >= 140]
            m = np.isin(lab, keep).astype(np.uint8)
        cnts, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        out = np.zeros_like(m)
        cv2.drawContours(out, cnts, -1, 1, -1)
        return out

    def refine_thief(self, k, m):
        hsv = self.hsv
        h, sat, v = hsv[..., 0], hsv[..., 1], hsv[..., 2]
        blue = (h >= 98) & (h <= 126) & (sat > 90) & (v > 70)
        m = (m & ~blue).astype(np.uint8)
        x0, y0, x1, y1 = self.BLADE[k]
        blade = np.zeros_like(m)
        reg = (sat < 70) & (v > 165)
        blade[y0:y1, x0:x1] = reg[y0:y1, x0:x1]
        blade = cv2.morphologyEx(blade, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
        m = m | blade
        if k in self.HAND:
            hx0, hy0, hx1, hy1 = self.HAND[k]
            hand = np.zeros_like(m)
            hand[hy0:hy1, hx0:hx1] = (~blue)[hy0:hy1, hx0:hx1]
            m = m | hand.astype(np.uint8)
        m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
        n, lab, st, _ = cv2.connectedComponentsWithStats(m)
        keep = [i for i in range(1, n) if st[i, cv2.CC_STAT_AREA] >= 90]
        return np.isin(lab, keep).astype(np.uint8)

    def refine_bag(self, k, m):
        x0, y0, x1, y1 = self.OBJ[k]
        h, sat, v = self.hsv[..., 0], self.hsv[..., 1], self.hsv[..., 2]
        red = ((h < 9) | (h > 168)) & (sat > 110) & (v > 80)
        r = np.zeros_like(m)
        r[y0:y1, x0:x1] = red[y0:y1, x0:x1]
        m = m | r
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
        cnts, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        m2 = np.zeros_like(m)
        cv2.drawContours(m2, cnts, -1, 1, -1)
        return m2

    def extract_all(self):
        masks = {}
        for k, r in self.OBJ.items():
            m = self.grab(r)
            if k.startswith('thief'):
                m = self.refine_thief(k, m)
            if k.startswith('bag') or k == 'hero':
                m = self.refine_bag(k, m)
            masks[k] = m
        return masks

    def save_previews(self, masks):
        img = self.img
        prev = img.copy()
        for k, m in masks.items():
            prev[m == 1] = (prev[m == 1] * 0.4 + np.array([255, 0, 255]) * 0.6).astype(np.uint8)
        cv2.imwrite(os.path.join(self.folder, 'mask_prev.png'), prev)
        for name, (a, b, c, d) in {'m1': (0, 100, 900, 500), 'm2': (800, 100, 1672, 520),
                                   'm3': (0, 400, 900, 941), 'm4': (700, 400, 1500, 941)}.items():
            cv2.imwrite(os.path.join(self.folder, name + '.png'), prev[b:d, a:c])

    def run(self):
        masks = self.extract_all()
        np.savez(os.path.join(self.folder, 'masks.npz'), **masks)
        self.save_previews(masks)


if __name__ == "__main__":
    SpriteMaskExtractor().run()
