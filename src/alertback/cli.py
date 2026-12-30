from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

from .load import series
from .replay import Result, Setting
from .report import report

ROOT = Path(__file__).resolve().parent.parent.parent
SHOW = [("ec2-latency", "Request latency on a cloud server", 1, None), ("ec2-cpu-fe7f93", "CPU on a cloud server", 1, 100), ("asg-cpu", "CPU across a group of servers", -1, 100), ("ec2-cpu-5f5533", "CPU on a server that changed its normal level", -1, 100)]


def told(r: Result) -> str:
    n = r.caught + r.missed
    delay = sorted(r.delays)[len(r.delays) // 2] / 60 if r.delays else 0
    when = "" if not r.delays else ", at the marked moment" if round(delay) == 0 else f", typically {abs(delay):.0f} min {'after' if delay > 0 else 'before'} the marked moment"
    return f"caught {r.caught} of {n} incidents{when}; {r.false} false page{'s' * (r.false != 1)}, {r.false_per_week:.1f} a week"


def show(r, budget: float) -> None:
    if r.yours:
        print(f"your setting   {r.yours.setting}\n               {told(r.yours)}")
    print(f"suggested      {r.choice.best.setting}\n               {told(r.choice.best)}")
    print(f"fair check     {r.picked}, chosen on the earlier half only\n               on the later half: {told(r.later)} (budget {budget:g})")
    for n in r.notes:
        print(f"note           {n}")


def plain(r: Result) -> dict:
    return {"above": r.setting.above, "below": r.setting.below, "hold": r.setting.hold, "caught": r.caught, "missed": r.missed, "false_pages": r.false, "false_per_week": round(r.false_per_week, 3),
            "delays_minutes": [round(d / 60, 1) for d in r.delays]}


def demo() -> int:
    from .page import page
    parts = []
    for name, title, side, ceiling in SHOW:
        s, notes = series(ROOT / f"examples/{name}.csv.gz", ROOT / f"examples/{name}.incidents.csv")
        r = report(s, None, 1.0, notes=notes, ceiling=ceiling)
        print(f"\n{title} ({name})")
        show(r, 1.0)
        parts.append((title, side, s, r))
    out = ROOT / "demo/index.html"
    out.parent.mkdir(exist_ok=True)
    out.write_text(page(parts, json.loads((ROOT / "study/server.json").read_text())), encoding="utf-8")
    print(f"\nPage: {out}")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="alertback", description="Try alert thresholds on past readings and past incidents.")
    sub = p.add_subparsers(dest="what", required=True)
    t = sub.add_parser("test", help="replay a setting and suggest one")
    t.add_argument("readings", type=Path, help="CSV: time, value")
    t.add_argument("--incidents", type=Path, help="CSV: start, end, and if known the marked moment")
    t.add_argument("--above", type=float)
    t.add_argument("--below", type=float)
    t.add_argument("--for", dest="hold", type=int, default=1, metavar="N", help="so many readings in a row (default 1)")
    t.add_argument("--budget", type=float, default=1.0, help="false pages a week you accept (default 1)")
    t.add_argument("--quiet", type=float, default=60, help="minutes without a breach before a new page (default 60)")
    t.add_argument("--ceiling", type=float, help="the highest value possible, such as 100 for a percentage")
    t.add_argument("--floor", type=float, help="the lowest value possible (0 when no reading is negative)")
    t.add_argument("--json", action="store_true")
    sub.add_parser("demo", help="four real server metrics, writes demo/index.html")
    a = p.parse_args(argv)
    try:
        if a.what == "demo":
            return demo()
        if a.hold < 1 or not a.budget >= 0 or not a.quiet >= 0 or any(x is not None and not math.isfinite(x) for x in (a.above, a.below)):
            raise ValueError("--for must be 1 or more, --budget and --quiet 0 or more, and thresholds plain numbers")
        if a.above is not None and a.below is not None and a.below >= a.above:
            raise ValueError("--below must be lower than --above, or every reading is a breach")
        s, notes = series(a.readings, a.incidents)
        yours = Setting(a.above, a.below, a.hold) if a.above is not None or a.below is not None else None
        r = report(s, yours, a.budget, a.quiet * 60, notes, a.floor, a.ceiling)
        if a.json:
            print(json.dumps({"yours": plain(r.yours) if r.yours else None, "suggested": plain(r.choice.best), "check_on_later_half": plain(r.later), "notes": r.notes}, indent=1))
        else:
            show(r, a.budget)
        return 0
    except (ValueError, OSError, EOFError) as e:
        print(f"alertback: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
