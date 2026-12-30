"""One self-contained page: each metric is a strip of chart-recorder paper with a threshold you can drag."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from html import escape

from .replay import Series, Setting, quiet_values, replay

W, H, STEPS = 1000, 210, 48
CSS = """
:root{--paper:#fdf3f0;--grid:#f3cfc8;--grid2:#e6a79c;--ink:#1c1a22;--soft:#6a5a60;--blue:#1b3fa0;--bad:#b3261e;--band:#cfd8f3}
*{box-sizing:border-box}body{margin:0;background:#e9e4e6;color:var(--ink);font:16px/1.5 Georgia,"Liberation Serif","Times New Roman",serif}
main{max-width:1080px;margin:0 auto;padding:44px 24px 70px}
h1{font-weight:400;font-size:clamp(30px,5vw,48px);line-height:1.1;letter-spacing:-.02em;margin:0 0 14px;max-width:20ch}p{max-width:66ch;margin:0 0 12px}
h2{font-weight:400;font-size:25px;line-height:1.2;margin:0}
.strip{margin-top:38px}.strip figure{margin:10px 0 0;background:var(--paper);border:1px solid var(--grid2)}
.strip svg{display:block;width:100%;height:210px}.set{display:grid;grid-template-columns:auto 1fr;gap:14px;align-items:center;margin:12px 0 2px}.set label{font-variant-numeric:tabular-nums;min-width:12.5em}
input[type=range]{width:100%;accent-color:var(--blue);height:28px}
.out{display:flex;flex-wrap:wrap;gap:4px 30px;font-size:18px}.out b{font-weight:400;font-size:30px;line-height:1.1;margin-right:6px;font-variant-numeric:tabular-nums}.out .bad b{color:var(--bad)}.out .good b{color:var(--blue)}
.note{color:var(--soft);font-size:15px;margin:6px 0 0}
.key{font-size:15px;display:flex;flex-wrap:wrap;gap:6px 24px;margin-top:18px}.key i{display:inline-block;width:14px;height:14px;margin-right:7px;vertical-align:-2px}
.scroll{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:16px;font-variant-numeric:tabular-nums}th{font-weight:400;font-style:italic;vertical-align:bottom}th,td{padding:9px 10px;text-align:right;border-bottom:1px solid #c9bfc3}th:first-child,td:first-child{text-align:left;padding-left:0}tr.us td{font-weight:700}
section{margin-top:54px}footer{margin-top:40px;font-size:14.5px;color:var(--soft)}
@media(max-width:640px){main{padding:28px 14px 48px}.set{grid-template-columns:1fr;gap:2px}.strip svg{height:170px}}
"""
JS = """
document.querySelectorAll('.strip').forEach(s=>{const d=JSON.parse(s.querySelector('script').textContent),r=s.querySelector('input'),q=x=>s.querySelector(x);
const draw=()=>{const [y,text,caught,falses,rate,marks]=d.steps[+r.value];q('.line').setAttribute('y1',y);q('.line').setAttribute('y2',y);q('label span').textContent=text;
q('.c').textContent=caught+' of '+d.total;q('.f').textContent=falses;q('.w').textContent=rate;
q('.marks').innerHTML=marks.map(([x,k])=>`<path d="M${x} ${k?14:200}l-5 ${k?-10:10}h10z" fill="${k?'var(--blue)':'var(--bad)'}"/>`).join('')};
r.addEventListener('input',draw);draw()});
"""


def strip(title: str, side: int, s: Series, r, n: int) -> str:
    t0, t1 = s.times[0], s.times[-1]
    calm = quiet_values(s)
    low, high = min(s.values), max(s.values)
    mine = r.picked.above if side > 0 else r.picked.below
    low, high = min(low, mine), max(high, mine)

    def x(t: float) -> float:
        return round((t - t0) / (t1 - t0) * W, 1)

    def y(v: float) -> float:
        return round(H - 16 - (v - low) / ((high - low) or 1) * (H - 32), 1)
    buckets: dict[int, list[float]] = {}
    for t, v in zip(s.times, s.values):
        buckets.setdefault(int(x(t) / 1.25), []).append(v)
    trace = "M" + "L".join(f"{k * 1.25:g} {y(v)}" for k, vs in sorted(buckets.items()) for v in ((min(vs), max(vs)) if len(vs) > 1 else vs))
    new = s.cut(r.split, t1 + 1)
    tail = [w for w in s.incidents if w not in new.incidents]
    start, end = calm[len(calm) // 2], (high if side > 0 else low)
    levels = sorted({start + (end - start) * i / STEPS for i in range(3, STEPS + 1)} | {mine}, reverse=side < 0)
    steps = []
    for v in levels:
        got = replay(new, Setting(above=v) if side > 0 else Setting(below=v), ignore=tail)
        steps.append([y(v), f"{'above' if side > 0 else 'below'} {v:.4g}", got.caught, got.false, f"{got.false_per_week:.1f}", [[x(t), int(k != "false")] for t, k in got.sent]])
    bands = "".join(f'<rect x="{x(max(a, t0))}" width="{round(x(min(b, t1)) - x(max(a, t0)), 1)}" height="{H}" fill="var(--band)"/>' for a, b in s.incidents)
    lines = "".join(f'<path d="M{i * 20} 0V{H}" stroke="{"var(--grid2)" if i % 5 == 0 else "var(--grid)"}" stroke-width=".6"/>' for i in range(51)) + "".join(f'<path d="M0 {i * 21}H{W}" stroke="var(--grid)" stroke-width=".6"/>' for i in range(11))
    day = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime("%-d %b %Y")  # noqa: E731
    data = json.dumps({"total": len(new.incidents), "steps": steps}, separators=(",", ":"))
    return f"""<div class="strip"><h2>{escape(title)}</h2><figure><svg viewBox="0 0 {W} {H}" preserveAspectRatio="none" role="img" aria-label="{escape(title)}, {day(t0)} to {day(t1)}">{bands}{lines}
<rect width="{x(r.split)}" height="{H}" fill="#e9e4e6" opacity=".55"/><path d="{trace}" fill="none" stroke="var(--ink)" stroke-width="1.1" vector-effect="non-scaling-stroke"/><line class="line" x1="0" x2="{W}" y1="0" y2="0" stroke="var(--blue)" stroke-width="2" vector-effect="non-scaling-stroke"/><g class="marks"></g></svg></figure>
<div class="set"><label for="r{n}">Page when <span></span></label><input id="r{n}" type="range" min="0" max="{len(levels) - 1}" value="{levels.index(mine)}"></div>
<div class="out"><span class="good"><b class="c"></b>incidents caught</span><span class="bad"><b class="f"></b>false pages</span><span class="bad"><b class="w"></b>a week</span></div>
<p class="note">{day(t0)} to {day(t1)}. The slider starts at the threshold alertback chose from the grey half alone.</p><script type="application/json">{data}</script></div>"""


def page(parts: list, study: dict) -> str:
    m = study["methods"]
    rows = "".join(f'<tr{" class=us" if k == "alertback" else ""}><td>{escape(k[0].upper() + k[1:] if k != "alertback" else k)}</td><td>{v["caught"]}</td><td>{v["by chance"]:.0f}</td><td>{v["within 2 h of the mark"]}</td><td>{v["false per week"]:.1f}</td><td>{study["series"] - v["noisy"]}</td></tr>' for k, v in m.items())
    us = m["alertback"]
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>alertback</title><style>{CSS}</style></head><body><main>
<h1>Drag the line. See who gets woken up.</h1>
<p>Four real server metrics with real incidents. Move a threshold and the page counts what it would have done on the later half of the readings.</p>
<div class="key"><span><i style="background:var(--band)"></i>Incident</span><span><i style="background:var(--blue);clip-path:polygon(0 0,100% 0,50% 100%)"></i>Page during an incident</span><span><i style="background:var(--bad);clip-path:polygon(50% 0,100% 100%,0 100%)"></i>False page</span><span><i style="background:#d9d2d5"></i>Half the threshold was chosen from</span></div>
{"".join(strip(t, side, s, r, i) for i, (t, side, s, r) in enumerate(parts))}
<section><h2>On {study["series"]} server metrics it had not seen</h2><p style="margin-top:8px">Chosen on the first half of each metric, counted on the second: {us["incidents"]} incidents. alertback was asked for at most one false page a week and did not manage it. Four metrics sent 78 of its 90 false pages, because their ordinary readings later went well outside the earlier range.</p>
<div class="scroll"><table><thead><tr><th>How the threshold was set</th><th>Incidents caught</th><th>Caught by luck, expected</th><th>Within 2 hours of the marked moment</th><th>False pages a week, per metric</th><th>Metrics within 1 false page a week</th></tr></thead><tbody>{rows}</tbody></table></div></section>
<footer>Data: Numenta Anomaly Benchmark (MIT). Its incident windows are wide, so some catches are luck. The table shows how many to expect from the same number of pages sent at random times. Fixed rules, no model used.</footer></main><script>{JS}</script></body></html>
"""
