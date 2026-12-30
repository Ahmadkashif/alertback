"""Pick a setting from past readings, inside a budget of false pages."""
from __future__ import annotations

from dataclasses import dataclass

from .replay import Result, Series, Setting, quiet_values, replay

HOLDS = (1, 2, 3, 6, 12)
MARGINS = (0.05, 0.1, 0.2, 0.3, 0.5)


def marks(values: list[float], side: int, extremes: list[float]) -> list[float]:
    """Thresholds worth trying on one side: high (or low) shares of quiet readings, and steps out to the incidents' extremes."""
    n = len(values)
    if not n:
        return []
    shares = (0.9, 0.95, 0.97, 0.98, 0.99, 0.995, 0.998, 0.999, 1)
    out = [values[min(n - 1, int(q * n))] if side > 0 else values[max(0, n - 1 - int(q * n))] for q in shares]
    edge, spread = out[-1], (values[int(0.75 * (n - 1))] - values[int(0.25 * (n - 1))]) or abs(values[n // 2]) * 0.05 or 1.0
    out += [edge + side * spread * k for k in (0.25, 0.5, 1, 2, 4)]
    for x in extremes:
        if side * (x - edge) > 0:
            out += [edge + (x - edge) * k for k in (0.25, 0.5, 0.75)]
    return sorted(set(out), reverse=side < 0)


@dataclass(frozen=True)
class Choice:
    best: Result                # on the whole history
    margin: float               # how far past the quiet range, as a share of it
    trial: Result | None        # on the later half of the history, with the range taken from the first half
    fits: bool                  # did the trial stay inside the budget


def outside(values: list[float], margin: float) -> Setting:
    """Just past the highest and lowest quiet reading."""
    low, high = values[0], values[-1]
    room = margin * ((high - low) or abs(high) or 1.0)
    return Setting(high + room, low - room)


def possible(rule: Setting, s: Series, floor: float | None, ceiling: float | None) -> Setting:
    """Drop a side the metric can never reach. A metric that was never negative is taken to have a floor of 0."""
    if floor is None and min(s.values) >= 0:
        floor = 0
    return Setting(None if ceiling is not None and rule.above is not None and rule.above >= ceiling else rule.above,
                   None if floor is not None and rule.below is not None and rule.below <= floor else rule.below, rule.hold)


def choose(s: Series, budget: float = 1.0, quiet: float = 3600, ignore=(), floor: float | None = None, ceiling: float | None = None) -> Choice:
    """The tightest margin that kept the page budget in a trial inside the history: range from the first half, pages counted on the second."""
    calm = quiet_values(s, ignore)
    if len(calm) < 20:
        raise ValueError("fewer than 20 readings outside incidents, which is too few to choose from")
    first, last = s.times[0], s.times[-1]
    middle = first + (last + 1 - first) / 2
    old, new = s.cut(first, middle), s.cut(middle, last + 1)
    seen = quiet_values(old, ignore)
    skip = [*ignore, *(w for w in s.incidents if w not in new.incidents)]
    trial, margin = None, MARGINS[1]
    if seen and new.times:
        for margin in MARGINS:
            trial = replay(new, outside(seen, margin), quiet, skip)
            if trial.inside(budget):
                break
    return Choice(replay(s, possible(outside(calm, margin), s, floor, ceiling), quiet, ignore), margin, trial, trial is not None and trial.inside(budget))


def grid(s: Series, quiet: float = 3600, ignore=()) -> list[Result]:
    """Many one-sided settings, each replayed on the history."""
    calm = quiet_values(s, ignore)
    inside = [[v for t, v in zip(s.times, s.values) if a <= t <= b] or [calm[0]] for a, b in s.incidents]
    highs, lows = marks(calm, 1, [max(x) for x in inside]), marks(calm, -1, [min(x) for x in inside])
    return [replay(s, Setting(above=x, hold=h), quiet, ignore) for x in highs for h in HOLDS] + [replay(s, Setting(below=x, hold=h), quiet, ignore) for x in lows for h in HOLDS]


def tuned(s: Series, tried: list[Result], budget: float = 1.0) -> Setting | None:
    """The setting that fits past incidents best. Kept for comparison: on later data it did worse than choose()."""
    good = [r for r in tried if r.caught and r.false <= budget * s.weeks]
    if not good:
        return None
    best = min((-r.caught, r.false, r.setting.hold) for r in good)
    good = [r.setting for r in good if (-r.caught, r.false, r.setting.hold) == best]
    ups, downs = sorted(x.above for x in good if x.above is not None), sorted(x.below for x in good if x.below is not None)
    return Setting(above=ups[len(ups) // 2], hold=best[2]) if len(ups) >= len(downs) else Setting(below=downs[len(downs) // 2], hold=best[2])


def thumb(s: Series, ignore=()) -> dict[str, Setting]:
    """What people do without a backtest."""
    v = quiet_values(s, ignore)
    n, mean = len(v), sum(v) / len(v)
    sd = (sum((x - mean) ** 2 for x in v) / n) ** 0.5
    return {"mean plus or minus 3 sd": Setting(mean + 3 * sd, mean - 3 * sd), "above the 99th percentile": Setting(v[int(0.99 * n)]), "above the highest or below the lowest seen": Setting(v[-1], v[0]),
            "above the 99th percentile for 3 readings": Setting(v[int(0.99 * n)], hold=3)}
