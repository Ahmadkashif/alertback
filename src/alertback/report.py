"""Put it together: test a setting, suggest one, and check the suggestion on readings it did not see."""
from __future__ import annotations

from dataclasses import dataclass

from .choose import Choice, choose
from .replay import Result, Series, Setting, replay


@dataclass(frozen=True)
class Report:
    yours: Result | None        # on all readings
    choice: Choice              # from all readings
    picked: Setting             # from the earlier half only
    later: Result               # that setting on the later half
    split: float
    notes: list[str]


def report(s: Series, yours: Setting | None, budget: float, quiet: float = 3600, notes=(), floor: float | None = None, ceiling: float | None = None) -> Report:
    split = s.times[len(s.times) // 2]
    old, new = s.cut(s.times[0], split), s.cut(split, s.times[-1] + 1)
    head, tail = [w for w in s.incidents if w not in old.incidents], [w for w in s.incidents if w not in new.incidents]
    picked = choose(old, budget, quiet, head, floor, ceiling).best.setting
    c = choose(s, budget, quiet, (), floor, ceiling)
    later = replay(new, picked, quiet, tail)
    said = list(notes)
    if c.best.setting.above is None and c.best.setting.below is None:
        said.append("the margin this metric needs puts the threshold past anything it can reach, so no fixed threshold tells trouble from normal")
    if not s.incidents:
        said.append("no incidents given, so nothing here says whether real trouble would be caught")
    elif c.best.missed:
        said.append(f"the suggested setting would have missed {c.best.missed} of {len(s.incidents)} past incidents, because they did not leave the ordinary range by enough")
    if not c.fits:
        said.append("no margin tried stayed inside the page budget. This metric may have changed its normal level, and a fixed threshold may not suit it")
    if not later.inside(budget):
        said.append("the check on later readings broke the page budget, so readings outside the earlier range are now ordinary. Test again as the metric changes")
    return Report(replay(s, yours, quiet) if yours else None, c, picked, later, split, said)
