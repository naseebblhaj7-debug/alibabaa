"""Step 2: turns masks.npz + src.png into the RGBA sprites in assets/images/ladders."""
import json
import os
import cv2
import numpy as np
from PIL import Image


class SpriteBuilder:
    HERE = os.path.dirname(os.path.abspath(__file__))
    OUT = os.path.join(os.path.dirname(os.path.dirname(HERE)), 'assets', 'images', 'ladders')

    def __init__(self, folder=None, out=None):
        self.folder = folder or self.HERE
        self.out = out or self.OUT
        self.img = cv2.imread(os.path.join(self.folder, 'src.png'))
        self.H, self.W = self.img.shape[:2]
        self.masks = dict(np.load(os.path.join(self.folder, 'masks.npz')))
        os.makedirs(self.out, exist_ok=True)

    def sprite(self, name, m, key=None):
        """Saves one sprite (RGBA, soft edge) and returns its box in the reference picture."""
        img, H, W = self.img, self.H, self.W
        ys, xs = np.where(m > 0)
        y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
        pad = 3
        y0 = max(0, y0 - pad)
        x0 = max(0, x0 - pad)
        y1 = min(H, y1 + pad)
        x1 = min(W, x1 + pad)
        a = cv2.GaussianBlur((m * 255).astype(np.uint8), (0, 0), 1.0)
        # erode alpha slightly so no background fringe remains
        a = cv2.erode(a, np.ones((3, 3), np.uint8))
        a = cv2.GaussianBlur(a, (0, 0), 0.8)
        rgba = np.dstack([cv2.cvtColor(img, cv2.COLOR_BGR2RGB), a])[y0:y1, x0:x1]
        Image.fromarray(rgba, 'RGBA').save(os.path.join(self.out, (key or name) + '.png'), optimize=True)
        return (x0, y0, x1, y1)

    def run(self):
        boxes = {}
        for k, m in self.masks.items():
            if k == 'hero':
                continue
            boxes[k] = self.sprite(k, m)
        print(boxes)
        with open(os.path.join(self.folder, 'boxes.json'), 'w') as f:
            json.dump({k: [int(v) for v in b] for k, b in boxes.items()}, f)


if __name__ == "__main__":
    SpriteBuilder().run()
