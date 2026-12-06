"""Bakes the cleaned / consistent art used by the game (run once, needs Pillow + numpy)."""
import os
import numpy as np
from PIL import Image, ImageFilter, ImageEnhance


class BakeConfig:
    BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    IMG = os.path.join(BASE, "assets", "images")
    W, H = 1280, 720


class LeafPainter:
    """Cartoon jungle foliage frame drawn over the menu panels."""

    @staticmethod
    def leaf(draw, x, y, ang, length, width, fill, edge, vein, ss):
        """One cartoon leaf from base (x, y) pointing at angle ang (deg, 0 = right, 90 = down)."""
        import math
        n = 18
        c, sn = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        left, right, mid = [], [], []
        for i in range(n + 1):
            t = i / n
            bend = 0.18 * length * t * t * (1 if c >= 0 else -1) * 0.5
            w = width * (math.sin(math.pi * min(1, t * 1.05)) ** 0.7) * (1 - 0.25 * t)
            px, py = x + c * length * t - sn * bend, y + sn * length * t + c * bend
            nx, ny = -sn, c
            left.append(((px + nx * w) * ss, (py + ny * w) * ss))
            right.append(((px - nx * w) * ss, (py - ny * w) * ss))
            mid.append((px * ss, py * ss))
        poly = left + right[::-1]
        draw.polygon(poly, fill=edge)
        # inner (slightly smaller) fill
        inner = []
        for i in range(n + 1):
            mx, my = mid[i]
            lx, ly = left[i]
            inner.append((mx + (lx - mx) * 0.78, my + (ly - my) * 0.78))
        for i in range(n, -1, -1):
            mx, my = mid[i]
            rx, ry = right[i]
            inner.append((mx + (rx - mx) * 0.78, my + (ry - my) * 0.78))
        draw.polygon(inner, fill=fill)
        draw.line(mid[1:-1], fill=vein, width=max(2, int(ss * 1.4)))

    @staticmethod
    def leaf_border(seed=11, ss=3):
        """Green foliage hanging from the top edge: long at the left/right corners, short in the middle
        (so it never covers the title / buttons). One transparent 1280x720 layer."""
        W, H = BakeConfig.W, BakeConfig.H
        import random
        from PIL import ImageDraw
        rnd = random.Random(seed)
        layer = Image.new("RGBA", (W * ss, 260 * ss), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)

        def reach(x):
            # how far leaves may hang at screen x
            left = max(0.0, 1 - x / 330.0)
            right = max(0.0, (x - 1130) / 150.0)
            return 26 + 150 * left ** 1.2 + 120 * min(1, right) ** 1.2

        passes = [((38, 110, 52), (18, 66, 32), (92, 160, 80), 0.88, 20), ((72, 168, 66), (22, 84, 36), (170, 226, 110), 1.0, 14)]
        for fill, edge, vein, k, cnt_mul in passes:
            x = -30
            while x < W + 30:
                r = reach(x) * k * rnd.uniform(0.8, 1.1)
                ang = rnd.uniform(62, 118) + (14 if x < 200 else 0) - (14 if x > W - 200 else 0)
                LeafPainter.leaf(d, x, -8, ang, r + 18, 15 + r * 0.075, fill, edge, vein, ss)
                x += rnd.uniform(26, 40) if reach(x) < 60 else rnd.uniform(16, 26)
        layer = layer.resize((W, 260), Image.LANCZOS)
        out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        out.alpha_composite(layer, (0, 0))
        # side foliage: crisp jungle frame covering the 100px side margins (no blur)
        side = LeafPainter.leaf_side(seed + 3, ss)
        out.alpha_composite(side)
        out.alpha_composite(side.transpose(Image.FLIP_LEFT_RIGHT))
        return out

    @staticmethod
    def leaf_side(seed, ss=3):
        """Left-edge foliage band (leaves growing inwards from the screen edge), full height."""
        W, H = BakeConfig.W, BakeConfig.H
        import random
        from PIL import ImageDraw
        rnd = random.Random(seed)
        BW = 190
        layer = Image.new("RGBA", (BW * ss, H * ss), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        # solid dark-green base under the margin so nothing of the stretched art shows through
        base = (30, 88, 44, 255)
        pts = [(0, -10 * ss)]
        y = -10
        while y < H + 10:
            pts.append(((96 + rnd.uniform(-6, 6)) * ss, y * ss))
            y += 18
        pts.append((0, (H + 10) * ss))
        d.polygon(pts, fill=base)
        passes = [((38, 110, 52), (18, 66, 32), (92, 160, 80), 1.0, 0), ((60, 150, 60), (20, 78, 34), (150, 212, 100), 0.82, 1),
                  ((84, 176, 70), (22, 90, 38), (186, 232, 120), 0.62, 2)]
        for fill, edge, vein, k, _ in passes:
            y = -20
            while y < H + 20:
                ln = rnd.uniform(100, 165) * k
                ang = rnd.uniform(-38, 38) + (y / H - 0.5) * 20
                LeafPainter.leaf(d, -14, y, ang, ln, 14 + ln * 0.085, fill, edge, vein, ss)
                y += rnd.uniform(20, 32)
        return layer.resize((BW, H), Image.LANCZOS).crop((0, 0, BW, H)).convert("RGBA").transform(
            (W, H), Image.AFFINE, (1, 0, 0, 0, 1, 0))


class PanelBaker:
    """Turns the 768x512 panel artwork into the 1280x720 backgrounds."""

    @staticmethod
    def bake_panel(name, lift=1.0):
        """768x512 art -> 1280x720 canvas. The art keeps its aspect in the middle (1080x720);
        the 100px side gaps continue the art by mirroring its own edges (softly blurred)."""
        IMG = BakeConfig.IMG
        BASE = BakeConfig.BASE
        W, H = BakeConfig.W, BakeConfig.H
        p = os.path.join(IMG, "backgrounds", name + ".png")
        src = Image.open(os.path.join(BASE, "tools", "src", name + "_orig.png")).convert("RGB")
        src = src.crop((3, 3, src.width - 3, src.height - 3))  # drop the light border row/column of the source art
        art = src.resize((1080, H), Image.LANCZOS)
        gap = 100
        canvas = Image.new("RGB", (W, H))
        canvas.paste(art, (gap, 0))
        left = art.crop((0, 0, gap, H)).transpose(Image.FLIP_LEFT_RIGHT)
        right = art.crop((1080 - gap, 0, 1080, H)).transpose(Image.FLIP_LEFT_RIGHT)
        canvas.paste(left, (0, 0))
        canvas.paste(right, (gap + 1080, 0))
        blurred = canvas.filter(ImageFilter.GaussianBlur(22))
        # blur only the mirrored gaps, fading the blur out over 40px into the art
        a = np.zeros((H, W), np.float32)
        a[:, :gap] = 1.0
        a[:, gap + 1080:] = 1.0
        ramp = np.linspace(1, 0, 40, dtype=np.float32)
        a[:, gap:gap + 40] = ramp
        a[:, gap + 1080 - 40:gap + 1080] = ramp[::-1]
        mask = Image.fromarray((a * 255).astype(np.uint8), "L")
        canvas = Image.composite(blurred, canvas, mask)
        if lift != 1.0:
            canvas = ImageEnhance.Brightness(canvas).enhance(lift)
        canvas = canvas.convert("RGBA")
        canvas.alpha_composite(LeafPainter.leaf_border())
        canvas.convert("RGB").save(p, optimize=True)
        print("baked", name)


class SpriteCleaner:
    """Cleans halos / pale boxes around cut-out sprites."""

    @staticmethod
    def clean_alpha(path, thresh=150):
        """Remove the dirty semi-transparent halo around a cut-out sprite."""
        im = Image.open(path).convert("RGBA")
        a = np.array(im)
        al = a[..., 3]
        al = np.where(al < thresh, 0, 255).astype(np.uint8)
        a[..., 3] = al
        Image.fromarray(a, "RGBA").save(path, optimize=True)

    @staticmethod
    def remove_pale_box(src, dst):
        """Delete the pale square halo behind a sprite: flood-fill from the border over light, low-saturation pixels."""
        from collections import deque
        im = Image.open(src).convert("RGBA")
        a = np.array(im)
        h, w = a.shape[:2]
        rgb = a[..., :3].astype(int)
        mx, mn = rgb.max(2), rgb.min(2)
        pale = ((mx - mn) < 70) & (mx > 175) | (a[..., 3] < 40)
        seen = np.zeros((h, w), bool)
        q = deque()
        for x in range(w):
            for y in (0, h - 1):
                q.append((y, x))
        for y in range(h):
            for x in (0, w - 1):
                q.append((y, x))
        while q:
            y, x = q.popleft()
            if y < 0 or x < 0 or y >= h or x >= w or seen[y, x] or not pale[y, x]:
                continue
            seen[y, x] = True
            q.extend(((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)))
        a[seen, 3] = 0
        # also drop pale pixels that are only enclosed by the halo box (one extra pass on the edge ring)
        al = Image.fromarray(a[..., 3], "L").filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(0.6))
        a[..., 3] = np.minimum(a[..., 3], np.array(al))
        Image.fromarray(a, "RGBA").save(dst, optimize=True)


class Level1ArtBaker:
    """Draws the generated art of level 1 (clouds, castle, sword, HIT button, sky)."""

    @staticmethod
    def make_cloud(w, h, seed, flat=False, ss=4):
        """Soft cartoon cloud: white body, pale-blue underside, smooth edges (supersampled)."""
        import random
        from PIL import ImageDraw
        rnd = random.Random(seed)
        W2, H2 = w * ss, h * ss
        body = Image.new("L", (W2, H2), 0)
        d = ImageDraw.Draw(body)
        base_y = H2 * 0.74
        n = max(4, w // 34)
        for i in range(n):
            t = (i + 0.5) / n
            cx = W2 * (0.12 + 0.76 * t)
            hump = 1 - abs(t - 0.5) * 1.5
            r = H2 * (0.22 + 0.26 * hump) * rnd.uniform(0.85, 1.1)
            if flat:
                r *= 0.8
            d.ellipse((cx - r, base_y - r * 1.5, cx + r, base_y + r * 0.5), fill=255)
        d.rounded_rectangle((W2 * 0.06, base_y - H2 * 0.10, W2 * 0.94, base_y + H2 * 0.16), radius=int(H2 * 0.14), fill=255)
        body = body.filter(ImageFilter.GaussianBlur(ss * 0.8)).point(lambda v: 255 if v > 128 else int(v * 2))
        # shading: light on top, soft blue-grey towards the bottom
        arr = np.zeros((H2, W2, 4), np.uint8)
        yy = np.linspace(0, 1, H2, dtype=np.float32)[:, None]
        top = np.array([255, 255, 255], np.float32)
        bot = np.array([196, 218, 244], np.float32)
        k = np.clip((yy - 0.45) / 0.5, 0, 1)
        rgb = top[None, None, :] * (1 - k[..., None]) + bot[None, None, :] * k[..., None]
        arr[..., :3] = np.broadcast_to(rgb, (H2, W2, 3)).astype(np.uint8)
        arr[..., 3] = np.array(body)
        im = Image.fromarray(arr, "RGBA").resize((w, h), Image.LANCZOS)
        return im

    @staticmethod
    def make_castle():
        BASE = BakeConfig.BASE
        im = Image.open(os.path.join(BASE, "tools", "src", "castle_orig.png")).convert("RGBA")
        a = np.array(im)
        al = a[..., 3].astype(np.float32)
        al = np.where(al < 140, 0, 255).astype(np.uint8)
        mask = Image.fromarray(al, "L").filter(ImageFilter.MedianFilter(5)).filter(ImageFilter.GaussianBlur(0.8))
        a[..., 3] = np.array(mask)
        clean = Image.fromarray(a, "RGBA")
        clean = clean.crop((0, 0, im.width, 244))
        W2, H2 = 420, 330
        out = Image.new("RGBA", (W2, H2), (0, 0, 0, 0))
        out.alpha_composite(Level1ArtBaker.make_cloud(420, 150, 5, flat=True), (0, H2 - 150))
        out.alpha_composite(clean, ((W2 - im.width) // 2, 40))
        out.alpha_composite(Level1ArtBaker.make_cloud(300, 110, 9, flat=True), (60, H2 - 96))
        return out

    @staticmethod
    def make_hit_button(size=200, ss=4):
        from PIL import ImageDraw
        S = size * ss
        img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        c = S / 2
        d.ellipse((4, 4, S - 4, S - 4), fill=(110, 100, 104, 255))                 # outer shadow rim
        d.ellipse((S * 0.03, S * 0.03, S * 0.97, S * 0.95), fill=(196, 190, 192, 255))   # silver ring
        d.ellipse((S * 0.07, S * 0.07, S * 0.93, S * 0.91), fill=(150, 144, 148, 255))
        d.ellipse((S * 0.10, S * 0.10, S * 0.90, S * 0.88), fill=(78, 84, 80, 255))      # stone face
        d.ellipse((S * 0.14, S * 0.14, S * 0.86, S * 0.84), fill=(64, 72, 70, 255))
        d.pieslice((S * 0.14, S * 0.14, S * 0.86, S * 0.84), 200, 340, fill=(92, 100, 96, 255))  # soft highlight
        # sword (diagonal, gold) drawn on its own layer then rotated
        L = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        ld = ImageDraw.Draw(L)

        def sword(fill, grow):
            g = grow
            # blade
            ld.polygon([(c - 0.065 * S - g, S * 0.18 - g), (c, S * 0.08 - 2 * g), (c + 0.065 * S + g, S * 0.18 - g),
                        (c + 0.06 * S + g, S * 0.58 + g), (c - 0.06 * S - g, S * 0.58 + g)], fill=fill)
            # guard
            ld.rounded_rectangle((c - 0.20 * S - g, S * 0.575 - g, c + 0.20 * S + g, S * 0.655 + g), radius=int(S * 0.03), fill=fill)
            # grip + pommel
            ld.rectangle((c - 0.035 * S - g, S * 0.64, c + 0.035 * S + g, S * 0.80 + g), fill=fill)
            ld.ellipse((c - 0.07 * S - g, S * 0.77 - g, c + 0.07 * S + g, S * 0.87 + g), fill=fill)

        sword((110, 55, 0, 255), S * 0.022)       # outline
        sword((253, 205, 40, 255), 0)             # gold fill
        ld.polygon([(c - 0.012 * S, S * 0.17), (c + 0.012 * S, S * 0.17), (c + 0.012 * S, S * 0.55), (c - 0.012 * S, S * 0.55)],
                   fill=(255, 245, 160, 255))     # blade shine
        L = L.rotate(-45, resample=Image.BICUBIC, center=(c, c))
        img.alpha_composite(L)
        return img.resize((size, size), Image.LANCZOS)

    @staticmethod
    def make_sword(ss=4):
        """Hero sword sprite: vertical, blade up, grip near the bottom (pivot ~ (w/2, 0.80*h))."""
        from PIL import ImageDraw
        w, h = 56, 190
        im = Image.new("RGBA", (w * ss, h * ss), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        cx = w * ss / 2

        def P(x, y):
            return (cx + x * ss, y * ss)
        out = (60, 40, 20, 255)
        # blade (curved scimitar-like tip)
        blade = [P(-9, 128), P(-9, 40), P(-5, 16), P(2, 3), P(9, 22), P(9, 128)]
        d.polygon([(x + (3 if x > cx else -3) * ss * 0.5, y) for x, y in blade], fill=out)
        d.polygon(blade, fill=(214, 224, 238, 255))
        d.polygon([P(-2, 120), P(-2, 26), P(2, 10), P(9, 22), P(9, 120)], fill=(168, 184, 206, 255))   # shaded half
        d.line([P(-5, 118), P(-5, 40)], fill=(255, 255, 255, 255), width=2 * ss)                      # shine
        # guard
        d.rounded_rectangle((P(-24, 126)[0], 126 * ss, P(24, 138)[0], 140 * ss), radius=5 * ss, fill=out)
        d.rounded_rectangle((P(-22, 128)[0], 128 * ss, P(22, 137)[0], 138 * ss), radius=4 * ss, fill=(250, 200, 40, 255))
        # grip
        d.rounded_rectangle((P(-6, 138)[0], 138 * ss, P(6, 170)[0], 170 * ss), radius=3 * ss, fill=(110, 40, 30, 255))
        for yy in (146, 154, 162):
            d.line([P(-6, yy), P(6, yy + 3)], fill=(60, 20, 15, 255), width=2 * ss)
        # pommel
        d.ellipse((P(-9, 168)[0], 168 * ss, P(9, 186)[0], 186 * ss), fill=out)
        d.ellipse((P(-7, 170)[0], 170 * ss, P(7, 184)[0], 184 * ss), fill=(250, 200, 40, 255))
        return im.resize((w, h), Image.LANCZOS)

    @staticmethod
    def bake():
        IMG = BakeConfig.IMG
        BASE = BakeConfig.BASE
        W, H = BakeConfig.W, BakeConfig.H
        ui = os.path.join(IMG, "ui")
        items = os.path.join(IMG, "items")
        Level1ArtBaker.make_sword().save(os.path.join(items, "sword.png"), optimize=True)
        Level1ArtBaker.make_hit_button().save(os.path.join(ui, "btn_hit.png"), optimize=True)
        Level1ArtBaker.make_castle().save(os.path.join(IMG, "backgrounds", "castle.png"), optimize=True)
        for i, (w, h, s, fl) in enumerate([(300, 130, 1, False), (220, 100, 2, False), (360, 150, 3, False), (260, 90, 4, True)]):
            Level1ArtBaker.make_cloud(w, h, s, fl).save(os.path.join(items, "cloud_%s.png" % "abcd"[i]), optimize=True)
        SpriteCleaner.remove_pale_box(os.path.join(BASE, "tools", "src", "key_orig.png"), os.path.join(items, "key.png"))
        # sky: deep blue at the top to a warm pale horizon, soft sun glow
        ss = 1
        yy = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
        top = np.array([64, 150, 232], np.float32)
        mid = np.array([128, 200, 246], np.float32)
        bot = np.array([232, 244, 252], np.float32)
        k1 = np.clip(yy / 0.65, 0, 1)
        k2 = np.clip((yy - 0.65) / 0.35, 0, 1)
        sky = (top * (1 - k1) + mid * k1) * (1 - k2) + (mid * (1 - k2) + bot * k2) * k2
        sky = np.broadcast_to(sky, (H, W, 3)).copy()
        xx = np.linspace(0, W, W, dtype=np.float32)[None, :]
        yv = np.linspace(0, H, H, dtype=np.float32)[:, None]
        glow = np.exp(-(((xx - W * 0.78) / 330) ** 2 + ((yv - H * 0.22) / 250) ** 2))[..., None]
        sky = sky * (1 - 0.35 * glow) + np.array([255, 250, 225], np.float32) * 0.35 * glow
        Image.fromarray(np.clip(sky, 0, 255).astype(np.uint8), "RGB").save(os.path.join(IMG, "backgrounds", "bg_sky.png"), optimize=True)
        print("baked level 1 art")


class BannerBaker:
    """Builds the empty 'Level complete' banner: the gold frame of the original art with a clean purple inside
    (the game prints the real level number on it). The whole inside of the frame is repainted, so no piece of
    the original lettering is left over."""
    BOX = (265, 14, 659, 208)      # banner position inside the 768x512 panel art
    TOP_ROW, BOTTOM_ROW = 50, 130  # rows used for the purple gradient

    @staticmethod
    def interior_mask(crop, alpha):
        """Pixels enclosed by the gold frame."""
        import cv2
        r, b = crop[..., 0], crop[..., 2]
        gold = ((r > 170) & (r - b > 70)).astype(np.uint8)
        n, lab, st, _ = cv2.connectedComponentsWithStats(gold, connectivity=8)
        outside = (alpha == 0).astype(np.uint8)
        touch = cv2.dilate(outside, np.ones((5, 5), np.uint8)) > 0
        ids = [i for i in range(1, n) if (touch & (lab == i)).any() and st[i, cv2.CC_STAT_AREA] > 300]
        frame = np.isin(lab, ids)
        wall = (cv2.dilate(frame.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0) | (alpha == 0)
        n2, lab2, _, _ = cv2.connectedComponentsWithStats((~wall).astype(np.uint8), connectivity=4)
        h, w = alpha.shape
        return (lab2 == lab2[h // 2, w // 2]).astype(np.uint8)

    @staticmethod
    def bake():
        import cv2
        IMG, BASE = BakeConfig.IMG, BakeConfig.BASE
        x0, y0, x1, y1 = BannerBaker.BOX
        orig = np.array(Image.open(os.path.join(BASE, "tools", "src", "bg_complete_orig.png")).convert("RGB"))
        crop = orig[y0:y1, x0:x1].astype(np.float32)
        # outline of the banner = what the previous banner_blank.png already cut out (alpha channel)
        path = os.path.join(IMG, "ui", "banner_blank.png")
        alpha = np.array(Image.open(path))[..., 3]
        inside = BannerBaker.interior_mask(crop.astype(np.int32), alpha)
        inner = cv2.erode(inside, np.ones((3, 3), np.uint8))
        h, w = alpha.shape
        # purple gradient: top colour -> bottom colour, darker towards the frame
        rows = np.median(np.array(Image.open(path))[:, 90:260, :3].astype(np.float32), axis=1)
        a, b = BannerBaker.TOP_ROW, BannerBaker.BOTTOM_ROW
        fill = np.zeros((h, w, 3), np.float32)
        for y in range(h):
            fill[y, :] = rows[min(max(y, a), b)]
        dist = cv2.distanceTransform(inner, cv2.DIST_L2, 5)
        shade = np.clip(1 - dist / 14.0, 0, 1)[..., None]
        fill = fill * (1 - 0.30 * shade)
        m = cv2.GaussianBlur(inner.astype(np.float32), (0, 0), 0.9)[..., None]
        out = crop * (1 - m) + fill * m
        Image.fromarray(np.dstack([np.clip(out, 0, 255), alpha]).astype(np.uint8), "RGBA").save(path, optimize=True)
        print("baked banner_blank")


class TitleBaker:
    """Bakes 'Level N Complete!' with the same golden lettering as the original art.
    The words "Level" and "Complete!" are cut out of the original picture (exact same letters); the digit is the
    original "1" for level 1 and a rounded bold digit painted in the same gold gradient for the other levels.
    One picture per level (same size / position as the banner) -> assets/images/ui/title_complete_N.png"""
    SS = 3                                   # work at 3x resolution
    DIGIT_BOX = (258, 40, 296, 104)          # where the original "1" is (banner pixels, x0 y0 x1 y1)
    OUTLINE = (104, 40, 14)
    SHADOW = (40, 8, 40)
    FONTS = ("/usr/share/fonts/truetype/google-fonts/Poppins-Bold.ttf", "C:/Windows/Fonts/arialbd.ttf",
             "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")

    @staticmethod
    def gold_mask(img):
        r, g, b = [img[..., i].astype(int) for i in range(3)]
        return ((r > 200) & (g > 140) & (b < 150) & (r - b > 90)).astype(np.uint8)

    @staticmethod
    def drop_specks(mask, min_area):
        import cv2
        n, lab, st, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
        keep = [i for i in range(1, n) if st[i, cv2.CC_STAT_AREA] >= min_area]
        return np.isin(lab, keep).astype(np.uint8)

    @staticmethod
    def compose(fill_rgb, mask):
        """Gold letters (their own pixels) + brown outline + soft shadow underneath -> RGBA float image."""
        import cv2
        T, ss = TitleBaker, TitleBaker.SS
        h, w = mask.shape
        out = np.zeros((h, w, 4), np.float32)

        def layer(m, color, alpha_mul=1.0):
            a = cv2.GaussianBlur(m.astype(np.float32), (0, 0), 0.9)[..., None] * alpha_mul
            col = np.zeros((h, w, 3), np.float32)
            col[:] = color
            return col, a

        def over(dst, col, a):
            da = dst[..., 3:4] / 255.0
            oa = a + da * (1 - a)
            rgb = np.where(oa > 0, (col * a + dst[..., :3] * da * (1 - a)) / np.maximum(oa, 1e-6), 0)
            return np.concatenate([rgb, oa * 255.0], axis=2)

        k = lambda r: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))
        shadow = cv2.dilate(mask, k(2 * ss + 1))
        shadow = np.roll(shadow, 3 * ss, axis=0)
        sh = cv2.GaussianBlur(shadow.astype(np.float32), (0, 0), 1.6 * ss)[..., None] * 0.55
        col = np.zeros((h, w, 3), np.float32)
        col[:] = T.SHADOW
        out = over(out, col, sh)
        outline = cv2.dilate(mask, k(2 * ss))
        col, a = layer(outline, T.OUTLINE)
        out = over(out, col, a)
        inner = cv2.erode(mask, k(1))
        a = cv2.GaussianBlur(inner.astype(np.float32), (0, 0), 0.8)[..., None]
        out = over(out, fill_rgb.astype(np.float32), a)
        return out

    @staticmethod
    def digit_mask(char, size, height, width_hint):
        """Rounded bold digit whose height is `height` px, centred at x = width_hint/2."""
        import cv2
        from PIL import ImageDraw, ImageFont
        font = None
        for f in TitleBaker.FONTS:
            try:
                font = ImageFont.truetype(f, size)
                break
            except Exception:
                pass
        im = Image.new("L", (size * 2, size * 2), 0)
        ImageDraw.Draw(im).text((size // 2, size // 4), char, font=font, fill=255, stroke_width=max(2, size // 40))
        a = np.array(im)
        ys, xs = np.where(a > 128)
        a = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
        scale = height / a.shape[0]
        a = cv2.resize(a, (max(1, round(a.shape[1] * scale)), height), interpolation=cv2.INTER_AREA)
        a = cv2.GaussianBlur(a, (0, 0), 3.0)             # round the corners
        return (a > 128).astype(np.uint8)

    @staticmethod
    def bake():
        import cv2
        T, ss = TitleBaker, TitleBaker.SS
        IMG, BASE = BakeConfig.IMG, BakeConfig.BASE
        x0, y0, x1, y1 = BannerBaker.BOX
        orig = np.array(Image.open(os.path.join(BASE, "tools", "src", "bg_complete_orig.png")).convert("RGB"))
        crop = orig[y0:y1, x0:x1]
        up = cv2.resize(crop, None, fx=ss, fy=ss, interpolation=cv2.INTER_LANCZOS4)
        alpha = np.array(Image.open(os.path.join(IMG, "ui", "banner_blank.png")))[..., 3]
        inside = BannerBaker.interior_mask(crop.astype(np.int32), alpha)
        inside = cv2.erode(inside, np.ones((9, 9), np.uint8))
        inside = cv2.resize(inside, (up.shape[1], up.shape[0]), interpolation=cv2.INTER_NEAREST)
        gold = T.gold_mask(up) & inside
        gold = T.drop_specks(gold, 60 * ss)
        dx0, dy0, dx1, dy1 = [v * ss for v in T.DIGIT_BOX]
        digit = np.zeros_like(gold)
        digit[dy0:dy1, dx0:dx1] = gold[dy0:dy1, dx0:dx1]
        words = gold.copy()
        words[dy0:dy1, dx0:dx1] = 0
        ys, xs = np.where(digit > 0)
        top, bot, cx = ys.min(), ys.max() + 1, (xs.min() + xs.max()) // 2
        # vertical gold gradient measured on the original "1"
        grad = np.array([up[y][digit[y] > 0].mean(axis=0) if (digit[y] > 0).any() else (0, 0, 0)
                         for y in range(top, bot)], np.float32)
        for n in (1, 2, 3):
            if n == 1:
                dm = digit
                fill = up.astype(np.float32)
            else:
                g = T.digit_mask(str(n), 220, bot - top, 0)
                dm = np.zeros_like(gold)
                gx0 = cx - g.shape[1] // 2
                dm[top:bot, gx0:gx0 + g.shape[1]] = g
                fill = up.astype(np.float32).copy()
                rows = np.arange(top, bot)
                fill[top:bot, :, :] = grad[:, None, :]
            mask = (words | dm).astype(np.uint8)
            if n != 1:
                fill = np.where(dm[..., None] > 0, fill, up.astype(np.float32))
            res = T.compose(fill, mask)
            Image.fromarray(np.clip(res, 0, 255).astype(np.uint8), "RGBA").save(
                os.path.join(IMG, "ui", "title_complete_%d.png" % n), optimize=True)
        print("baked titles")


class AssetBaker:
    """Runs every baking step."""

    def run(self):
        PanelBaker.bake_panel("bg_menu")
        PanelBaker.bake_panel("bg_menu_clean")
        PanelBaker.bake_panel("bg_complete")
        PanelBaker.bake_panel("bg_over", lift=1.12)
        Level1ArtBaker.bake()
        BannerBaker.bake()
        TitleBaker.bake()


if __name__ == "__main__":
    AssetBaker().run()
