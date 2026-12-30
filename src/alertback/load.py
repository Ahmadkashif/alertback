"""Readings and incidents from CSV files."""
from __future__ import annotations

import csv
import gzip
import io
import math
from datetime import datetime, timezone
from pathlib import Path

from .replay import Series


def stamp(text: str) -> float:
    """Seconds, from an ISO time or a Unix time in seconds or milliseconds. No time zone means UTC."""
    text = text.strip()
    try:
        n = float(text)
    except ValueError:
        t = datetime.fromisoformat(text)
        return (t if t.tzinfo else t.replace(tzinfo=timezone.utc)).timestamp()
    if not math.isfinite(n):
        raise ValueError("not a time")
    return n / 1000 if n > 1e11 else n


def table(path: Path) -> list[list[str]]:
    raw = path.read_bytes()
    if raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    return [r for r in csv.reader(io.StringIO(raw.decode("utf-8-sig"))) if any(c.strip() for c in r)]


def readings(path: Path) -> tuple[list[float], list[float], list[str]]:
    """Times, values and notes on what had to be repaired. The first column is the time, the second the value."""
    seen: dict[float, float] = {}
    bad, twice, back, last = 0, 0, 0, -math.inf
    for i, row in enumerate(table(path)):
        try:
            t, v = stamp(row[0]), float(row[1])
            if not math.isfinite(v):
                raise ValueError
        except (ValueError, IndexError, OverflowError):
            bad += i > 0            # the first row may be a heading
            continue
        twice += t in seen
        back += t < last
        last = t
        seen[t] = v                 # the later of two readings for one moment wins
    if len(seen) < 40:
        raise ValueError(f"{path}: {len(seen)} readings, and at least 40 are needed")
    times = sorted(seen)
    notes = [f"{n} {what}" for n, what in ((bad, "rows could not be read and were left out"), (twice, "readings repeated a time, and the last was kept"), (back, "readings were out of order and were sorted")) if n]
    return times, [seen[t] for t in times], notes


def series(path: Path, incidents: Path | None = None) -> tuple[Series, list[str]]:
    times, values, notes = readings(path)
    gaps = sorted(b - a for a, b in zip(times, times[1:]))
    step = gaps[len(gaps) // 2]
    holes = sum(g > 3 * step for g in gaps)
    if holes:
        notes.append(f"{holes} gap{'s' * (holes > 1)} of more than three readings, and no breach is carried across")
    spans, began, outside = [], [], 0
    for i, row in enumerate(table(incidents) if incidents else []):
        try:
            a, b = stamp(row[0]), stamp(row[1])
            mark = stamp(row[2]) if len(row) > 2 and row[2].strip() else a
        except (ValueError, IndexError):
            if i == 0:
                continue
            raise ValueError(f"{incidents}: row {i + 1} needs a start time and an end time") from None
        if b < a:
            raise ValueError(f"{incidents}: row {i + 1} ends before it starts")
        if b < times[0] or a > times[-1]:
            outside += 1
            continue
        spans.append((a, b))
        began.append(min(max(mark, times[0]), times[-1]))
    if outside:
        notes.append(f"{outside} incidents fall outside the readings and were left out")
    order = sorted(range(len(spans)), key=lambda k: began[k])
    return Series(times, values, step, [spans[k] for k in order], [began[k] for k in order]), notes
