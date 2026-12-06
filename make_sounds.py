"""Generates the small sound effects + music loop (run once: python make_sounds.py)."""
import wave
import struct
import math
import os


class Synth:
    """Raw waveform builders (lists of float samples)."""
    SR = 22050

    @classmethod
    def tone(cls, freq, dur, vol=0.5, kind="sine", decay=True):
        n = int(cls.SR * dur)
        out = []
        for i in range(n):
            t = i / cls.SR
            ph = 2 * math.pi * freq * t
            if kind == "sine":
                v = math.sin(ph)
            elif kind == "square":
                v = 1.0 if math.sin(ph) >= 0 else -1.0
            elif kind == "tri":
                v = 2 / math.pi * math.asin(math.sin(ph))
            else:
                v = math.sin(ph)
            env = (1 - i / n) ** 1.5 if decay else 1.0
            env *= min(1.0, i / 120)
            out.append(v * vol * env)
        return out

    @classmethod
    def slide(cls, f0, f1, dur, vol=0.5, kind="square"):
        n = int(cls.SR * dur)
        out = []
        ph = 0.0
        for i in range(n):
            f = f0 + (f1 - f0) * i / n
            ph += 2 * math.pi * f / cls.SR
            v = (1.0 if math.sin(ph) >= 0 else -1.0) if kind == "square" else math.sin(ph)
            out.append(v * vol * (1 - i / n))
        return out


class SoundGenerator:
    """Builds every game sound and writes them as .wav files into assets/sounds."""

    def __init__(self, out_dir=None):
        base = os.path.dirname(os.path.abspath(__file__))
        self.out_dir = out_dir or os.path.join(base, "assets", "sounds")
        os.makedirs(self.out_dir, exist_ok=True)

    def write(self, name, samples):
        with wave.open(os.path.join(self.out_dir, name + ".wav"), "w") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(Synth.SR)
            w.writeframes(b"".join(struct.pack("<h", int(max(-1, min(1, s)) * 32000)) for s in samples))

    def effects(self):
        tone, slide = Synth.tone, Synth.slide
        return {
            "coin": tone(988, 0.07, .4, "square") + tone(1319, 0.18, .4, "square"),
            "jump": slide(300, 620, 0.16, .35),
            "hurt": slide(380, 90, 0.35, .5),
            "click": tone(700, 0.06, .35, "tri"),
            "stomp": slide(500, 150, 0.12, .45),
            "win": sum([tone(f, 0.16, .4, "tri") for f in (523, 659, 784, 1047)], []) + tone(1047, 0.5, .4, "tri"),
            "lose": sum([tone(f, 0.22, .4, "tri") for f in (392, 349, 311, 262)], []),
            "good": tone(660, 0.08, .35, "tri") + tone(880, 0.14, .35, "tri"),
            "bad": slide(220, 120, 0.25, .4),
        }

    def music(self):
        """Slow arabian-ish (hijaz) arpeggio loop."""
        tone, SR = Synth.tone, Synth.SR
        scale = [293.66, 311.13, 369.99, 392.0, 440.0, 466.16, 587.33]
        pattern = [0, 2, 3, 4, 3, 2, 1, 2, 3, 4, 5, 4, 3, 2, 1, 0]
        m = []
        for k, idx in enumerate(pattern * 2):
            f = scale[idx % len(scale)]
            m += tone(f, 0.22, .18, "tri")
            if k % 4 == 0:
                m = m[:-int(SR * .22)] + [a + b for a, b in zip(m[-int(SR * .22):], tone(f / 2, 0.22, .12, "sine"))]
        return m

    def run(self):
        for name, samples in self.effects().items():
            self.write(name, samples)
        self.write("music", self.music())
        print("sounds ok")


if __name__ == "__main__":
    SoundGenerator().run()
