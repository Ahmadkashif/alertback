"""Choose on the first half of each series, score on the second half.

    python3 scripts/study.py other | server
"""
import json
import sys
from pathlib import Path
from statistics import median

sys.path.insert(0, str(Path(__file__).parent))
from nab import load  # noqa: E402

from alertback.choose import choose, grid, outside, thumb, tuned  # noqa: E402
from alertback.replay import quiet_values, replay  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def main(which: str) -> None:
    total, rows = {}, []
    for name, s in load(which).items():
        half = s.times[len(s.times) // 2]
        old, new = s.cut(s.times[0], half), s.cut(half, s.times[-1] + 1)
        tail = [w for w in s.incidents if w not in new.incidents]
        head = [w for w in s.incidents if w not in old.incidents]
        c = choose(old, ignore=head)
        fitted = tuned(old, grid(old, ignore=head)) or outside(quiet_values(old, head), 0.1)
        for label, rule in {"alertback": c.best.setting, "tuned to past incidents": fitted, **thumb(old, head)}.items():
            r = replay(new, rule, ignore=tail)
            near = sum(abs(d) <= 3600 * 2 for d in r.delays)
            t = total.setdefault(label, {"incidents": 0, "caught": 0, "within 2 h of the mark": 0, "false": 0, "weeks": 0.0, "delays": [], "noisy": 0})
            t["incidents"] += r.caught + r.missed
            t["caught"] += r.caught
            t["within 2 h of the mark"] += near
            t["false"] += r.false
            t["weeks"] += r.weeks
            t["noisy"] += not r.inside(1)
            t["delays"] += r.delays
            share = [(min(b, new.times[-1]) - max(a, half)) / (new.times[-1] - half) for a, b in new.incidents]
            t["by chance"] = t.get("by chance", 0) + sum(1 - (1 - x) ** len(r.sent) for x in share)
            if label == "alertback":
                rows.append({"series": name, "setting": str(rule), "margin": c.margin, "trial kept the budget": c.fits, "learned from": len(old.incidents), "history": [c.best.caught, c.best.missed, c.best.false], "later": [r.caught, r.missed, r.false], "weeks": round(r.weeks, 2)})
    for t in total.values():
        t["false per week"] = round(t["false"] / t["weeks"], 2)
        t["weeks"] = round(t["weeks"], 1)
        t["by chance"] = round(t["by chance"], 1)
        d = t.pop("delays")
        t["typical minutes after the mark"] = round(median(d) / 60) if d else None
    (ROOT / f"study/{which}.json").write_text(json.dumps({"series": len(rows), "methods": total, "rows": rows}, indent=1) + "\n")
    for r in rows:
        print(r["series"][:34].ljust(35), r["setting"][:58].ljust(59), "learned", r["learned from"], "then [caught, missed, false]", r["history"], r["later"])
    for k, t in total.items():
        print(k.ljust(42), t)


if __name__ == "__main__":
    main(sys.argv[1])
