"""Copy four server metrics (NAB, MIT) and their incident windows into examples/."""
import csv
import gzip
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NAB = ROOT / "data/nab"
PICK = {"realKnownCause/ec2_request_latency_system_failure": "ec2-latency", "realAWSCloudwatch/ec2_cpu_utilization_fe7f93": "ec2-cpu-fe7f93",
        "realKnownCause/cpu_utilization_asg_misconfiguration": "asg-cpu", "realAWSCloudwatch/ec2_cpu_utilization_5f5533": "ec2-cpu-5f5533"}
windows, labels = (json.loads((NAB / f"labels/combined_{k}.json").read_text()) for k in ("windows", "labels"))
out = ROOT / "examples"
out.mkdir(exist_ok=True)
for src, name in PICK.items():
    (out / f"{name}.csv.gz").write_bytes(gzip.compress((NAB / f"data/{src}.csv").read_bytes(), 9, mtime=0))
    with (out / f"{name}.incidents.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["start", "end", "marked"])
        for a, b in windows[f"{src}.csv"]:
            w.writerow([a[:19], b[:19], min(x for x in labels[f"{src}.csv"] if a[:19] <= x[:19] <= b[:19])[:19]])
