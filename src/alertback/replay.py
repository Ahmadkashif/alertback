"""Replay readings through a threshold and see what the person on call would have got."""
from __future__ import annotations

from bisect import bisect_left, bisect_right
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Setting:
    above: float | None = None
    below: float | None = None
    hold: int = 1               # so many readings in a row

    def __str__(self) -> str:
        sides = [f"{word} {x:.4g}" for word, x in (("above", self.above), ("below", self.below)) if x is not None]
        return (" or ".join(sides) or "never") + (f" for {self.hold} readings in a row" if self.hold > 1 else "")


@dataclass(frozen=True)
class Series:
    times: list[float]          # seconds, in order
    values: list[float]
    step: float                 # the usual gap between readings
    incidents: list[tuple[float, float]] = field(default_factory=list)
    began: list[float] = field(default_factory=list)      # the marked moment of each incident

    def cut(self, start: float, end: float) -> Series:
        """The readings from start up to end. An incident belongs to the side where its marked moment falls."""
        i, j = bisect_left(self.times, start), bisect_left(self.times, end)
        kept = [k for k, b in enumerate(self.began) if start <= b < end]
        return Series(self.times[i:j], self.values[i:j], self.step, [self.incidents[k] for k in kept], [self.began[k] for k in kept])

    @property
    def weeks(self) -> float:
        return max(len(self.times) * self.step / 604800, 1e-9)


def pages(s: Series, rule: Setting, quiet: float = 3600) -> list[tuple[float, float]]:
    """When each page would go out and when its episode ended. A breach within `quiet` seconds of the last one is the same episode."""
    hi = rule.above if rule.above is not None else float("inf")
    lo = rule.below if rule.below is not None else float("-inf")
    out: list[list[float]] = []
    run, last = 0, None
    for t, v in zip(s.times, s.values):
        if not (v > hi or v < lo):
            run = 0
            continue
        run = run + 1 if run and t - last <= 3 * s.step else 1
        if out and last - out[-1][1] <= 0 and t - last <= max(quiet, s.step):
            out[-1][1] = t
        elif run >= rule.hold:
            out.append([t, t])
        last = t
    return [(a, b) for a, b in out]


@dataclass(frozen=True)
class Result:
    setting: Setting
    caught: int
    missed: int
    false: int
    repeats: int                # further pages inside an incident already caught
    weeks: float
    delays: tuple               # seconds from the marked moment to the page, for each caught incident. Below 0 is early.
    sent: tuple                 # (time, "caught" | "repeat" | "false")

    @property
    def false_per_week(self) -> float:
        return self.false / self.weeks

    def inside(self, budget: float) -> bool:
        """Within the budget, to one decimal: a week that lacks one reading is still a week."""
        return round(self.false_per_week, 1) <= budget


def replay(s: Series, rule: Setting, quiet: float = 3600, ignore: list[tuple[float, float]] = ()) -> Result:
    """`ignore` holds stretches where a page is neither right nor wrong, such as the tail of an earlier incident."""
    got: dict[int, float] = {}
    sent, false, repeats = [], 0, 0
    for t, _ in pages(s, rule, quiet):
        k = next((i for i, (a, b) in enumerate(s.incidents) if a <= t <= b), None)
        if k is None:
            if any(a <= t <= b for a, b in ignore):
                continue
            false += 1
            sent.append((t, "false"))
        elif k in got:
            repeats += 1
            sent.append((t, "repeat"))
        else:
            got[k] = t
            sent.append((t, "caught"))
    return Result(rule, len(got), len(s.incidents) - len(got), false, repeats, s.weeks, tuple(got[k] - s.began[k] for k in sorted(got)), tuple(sent))


def quiet_values(s: Series, also: list[tuple[float, float]] = ()) -> list[float]:
    """Readings outside every incident, in order of size."""
    skip = set()
    for a, b in [*s.incidents, *also]:
        skip.update(range(bisect_left(s.times, a), bisect_right(s.times, b)))
    return sorted(v for i, v in enumerate(s.values) if i not in skip)
