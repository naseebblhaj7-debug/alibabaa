"""Pure-python logic of the temple maze (Level 3) - no pygame, so it can be unit tested."""
from collections import deque


class TempleEnemy:
    """A slime (moves left/right) or a bat (moves up/down) walking on the maze grid."""

    def __init__(self, x, y, dx, dy, kind):
        self.x, self.y, self.dx, self.dy, self.kind = x, y, dx, dy, kind

    @property
    def pos(self):
        return (self.x, self.y)

    def copy(self):
        return TempleEnemy(self.x, self.y, self.dx, self.dy, self.kind)

    def next_pos(self):
        return (self.x + self.dx, self.y + self.dy)

    def reverse(self):
        self.dx, self.dy = -self.dx, -self.dy


class Temple:
    DEFAULT_MAP = [
        "###############",
        "#K#C#..E...C.L#",
        "#.#S#.....#.>.#",
        "#.#CS..W#b.ES.#",
        "#.####..#.#####",
        "#.......#.B.#K#",
        "###########.#.#",
        "#P.>...RKr....#",
        "###############",
    ]
    DIRS = {">": (1, 0), "<": (-1, 0), "^": (0, -1), "v": (0, 1)}

    def __init__(self, rows=None):
        rows = self.DEFAULT_MAP if rows is None else rows
        self.rows = rows
        self.h = len(rows)
        self.w = len(rows[0])
        assert all(len(r) == self.w for r in rows), "ragged map"
        self.walls, self.spikes, self.arrows = set(), set(), {}
        self.keys, self.crates = set(), set()
        self.red = self.blue = self.goal = self.start = None
        self.red_gates, self.blue_gates = set(), set()
        self.enemies = []
        for y, row in enumerate(rows):
            for x, ch in enumerate(row):
                p = (x, y)
                if ch == "#": self.walls.add(p)
                elif ch == "P": self.start = p
                elif ch == "L": self.goal = p
                elif ch == "K": self.keys.add(p)
                elif ch == "C": self.crates.add(p)
                elif ch == "S": self.spikes.add(p)
                elif ch == "R": self.red = p
                elif ch == "B": self.blue = p
                elif ch == "r": self.red_gates.add(p)
                elif ch == "b": self.blue_gates.add(p)
                elif ch in self.DIRS: self.arrows[p] = self.DIRS[ch]
                elif ch == "E": self.enemies.append(TempleEnemy(x, y, 1, 0, "slime"))
                elif ch == "W": self.enemies.append(TempleEnemy(x, y, 0, 1, "bat"))
        self.total_keys = len(self.keys)
        self.reset()

    def reset(self):
        self.hero = self.start
        self.crates_now = set(self.crates)
        self.keys_left = set(self.keys)
        self.red_open = self.blue_open = False
        self.en = [e.copy() for e in self.enemies]

    # --- tiles
    def gate_closed(self, p):
        return (p in self.red_gates and not self.red_open) or (p in self.blue_gates and not self.blue_open)

    def blocked(self, p, crates=None):
        crates = self.crates_now if crates is None else crates
        return (p in self.walls or p in crates or self.gate_closed(p)
                or not (0 <= p[0] < self.w and 0 <= p[1] < self.h))

    def hero_move(self, dx, dy):
        """Returns list of events: 'moved','push','key','hurt','red','blue','goal','blocked'."""
        ev = []
        x, y = self.hero
        t = (x + dx, y + dy)
        if t in self.walls or self.gate_closed(t) or not (0 <= t[0] < self.w and 0 <= t[1] < self.h):
            return ["blocked"]
        if t in self.crates_now:
            n = (t[0] + dx, t[1] + dy)
            if self.blocked(n) or n in self.spikes or n in self.keys_left or any(e.pos == n for e in self.en):
                return ["blocked"]
            self.crates_now.remove(t)
            self.crates_now.add(n)
            ev.append("push")
        self.hero = t
        ev.append("moved")
        # chained arrows (at most 6 slides)
        for _ in range(6):
            a = self.arrows.get(self.hero)
            if not a:
                break
            n = (self.hero[0] + a[0], self.hero[1] + a[1])
            if self.blocked(n) or n in self.crates_now:
                break
            self.hero = n
            ev.append("slide")
        self.after_step(ev)
        return ev

    def after_step(self, ev):
        h = self.hero
        if h in self.keys_left:
            self.keys_left.discard(h)
            ev.append("key")
        if self.red and (h == self.red or self.red in self.crates_now) and not self.red_open:
            self.red_open = True
            ev.append("red")
        if self.blue and (h == self.blue or self.blue in self.crates_now) and not self.blue_open:
            self.blue_open = True
            ev.append("blue")
        if h in self.spikes:
            ev.append("hurt")
        if any(e.pos == h for e in self.en):
            ev.append("hurt")
        if h == self.goal and not self.keys_left:
            ev.append("goal")

    def step_enemies(self):
        ev = []
        for e in self.en:
            n = e.next_pos()
            if self.blocked(n) or n in self.spikes or n in self.arrows:
                e.reverse()
                n = e.next_pos()
                if self.blocked(n) or n in self.spikes or n in self.arrows:
                    continue
            e.x, e.y = n
            if n == self.hero:
                ev.append("hurt")
        return ev


class TempleSolver:
    """Breadth-first search that checks the maze can be finished (enemies / spikes ignored)."""

    def __init__(self, rows=None, limit=400000):
        self.rows = rows
        self.limit = limit

    def solve(self):
        """Returns the shortest move list (letters R L U D) or None."""
        t = Temple(self.rows)
        t.enemies = []
        t.reset()
        t.spikes_ = t.spikes
        start = (t.hero, frozenset(t.crates_now), frozenset(t.keys_left), False, False)
        q = deque([(start, [])])
        seen = {start}
        n = 0
        while q:
            (hero, crates, keys, ro, bo), path = q.popleft()
            n += 1
            if n > self.limit:
                return None
            for name, (dx, dy) in (("R", (1, 0)), ("L", (-1, 0)), ("U", (0, -1)), ("D", (0, 1))):
                t.hero, t.crates_now, t.keys_left, t.red_open, t.blue_open = hero, set(crates), set(keys), ro, bo
                ev = t.hero_move(dx, dy)
                if "blocked" in ev or "hurt" in ev:
                    continue
                if "goal" in ev:
                    return path + [name]
                st = (t.hero, frozenset(t.crates_now), frozenset(t.keys_left), t.red_open, t.blue_open)
                if st not in seen:
                    seen.add(st)
                    q.append((st, path + [name]))
        return None


if __name__ == "__main__":
    s = TempleSolver().solve()
    print("solvable" if s else "NOT SOLVABLE", len(s) if s else "")
    print("".join(s) if s else "")
