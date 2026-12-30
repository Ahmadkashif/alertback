"""Read the NAB files into Series. 19 server metrics are kept for the end, 28 other real series are for building."""
import csv
import json
from datetime import datetime, timezone
from pathlib import Path

from alertback.replay import Series

NAB = Path(__file__).resolve().parent.parent / "data/nab"


def stamp(s: str) -> float:
    return datetime.fromisoformat(s[:19]).replace(tzinfo=timezone.utc).timestamp()


def server(name: str) -> bool:
    return "AWSCloudwatch" in name or "asg_misconfiguration" in name or "ec2_request_latency" in name


def load(which: str) -> dict[str, Series]:
    windows = json.loads((NAB / "labels/combined_windows.json").read_text())
    labels = json.loads((NAB / "labels/combined_labels.json").read_text())
    out = {}
    for name in sorted(windows):
        if name.startswith("artificial") or server(name) != (which == "server"):
            continue
        rows = sorted((stamp(t), float(v)) for t, v in list(csv.reader((NAB / "data" / name).open()))[1:])
        times = [t for t, _ in rows]
        gaps = sorted(b - a for a, b in zip(times, times[1:]))
        spans = [(stamp(a), stamp(b)) for a, b in windows[name]]
        began = []
        for a, b in spans:      # a window can hold two marks: take the first
            began.append(min((stamp(x) for x in labels[name] if a <= stamp(x) <= b), default=(a + b) / 2))
        out[name.split("/")[1][:-4]] = Series(times, [v for _, v in rows], gaps[len(gaps) // 2], spans, began)
    return out
