import json
import random
import socket
from pathlib import Path

import pytest

from alertback.choose import choose, grid, possible, tuned
from alertback.cli import main
from alertback.load import readings, series, stamp
from alertback.replay import Series, Setting, pages, replay

ROOT = Path(__file__).resolve().parent.parent
MIN = 60.0


def made(values, incidents=(), step=5 * MIN):
    return Series([i * step for i in range(len(values))], list(values), step, [(a * step, b * step) for a, b in incidents], [a * step for a, _ in incidents])


def noise(n, seed=1, centre=50.0, wide=5.0):
    r = random.Random(seed)
    return [centre + r.uniform(-wide, wide) for _ in range(n)]


# 1. Replay

def test_counts_catches_misses_false_pages_and_delay():
    v = [1.0] * 400
    v[50] = 9; v[100:110] = [9] * 10; v[300] = 0.5  # noqa: E702
    r = replay(made(v, [(97, 120), (290, 310)]), Setting(above=5))
    assert (r.caught, r.missed, r.false) == (1, 1, 1) and r.delays == (3 * 5 * MIN,)
    assert r.false_per_week == pytest.approx(1 / (400 * 5 / 10080))
    assert replay(made(v, [(97, 120), (290, 310)]), Setting(above=5, below=0.7)).caught == 2


def test_hold_waits_for_readings_in_a_row():
    v = [1.0] * 100
    v[10] = v[12] = v[14] = 9
    v[50:53] = [9] * 3
    assert [a for a, _ in pages(made(v), Setting(above=5, hold=3))] == [52 * 5 * MIN]


def test_threshold_itself_is_not_a_breach():
    assert not pages(made([5.0] * 50), Setting(above=5, below=5))


# 2. Pages as a person gets them

def test_one_page_for_one_episode():
    v = [1.0] * 200
    for i in (20, 25, 30, 41, 60):
        v[i] = 9
    assert [a / (5 * MIN) for a, _ in pages(made(v), Setting(above=5))] == [20, 60]
    assert len(pages(made(v), Setting(above=5), quiet=0)) == 5


def test_an_alarm_that_never_stops_gets_no_credit():
    r = replay(made([9.0] * 500, [(200, 240), (300, 340)]), Setting(above=5))
    assert (r.caught, r.missed, r.false) == (0, 2, 1)


def test_more_pages_in_one_incident_are_not_false_and_not_more_catches():
    v = [1.0] * 300
    v[105] = v[125] = v[145] = 9
    r = replay(made(v, [(100, 150)]), Setting(above=5))
    assert (r.caught, r.repeats, r.false) == (1, 2, 0)


def test_no_breach_is_carried_across_a_gap():
    s = Series([0, 300, 600, 90_000, 90_300, 90_600], [1, 1, 9, 9, 1, 1], 300)
    assert not pages(s, Setting(above=5, hold=2)) and len(pages(s, Setting(above=5))) == 2


# 3. Choosing

def test_suggestion_sits_outside_the_quiet_range_and_catches_a_clear_incident():
    v = noise(2000)
    v[1500:1520] = [120.0] * 20
    s = made(v, [(1490, 1540)])
    c = choose(s)
    assert c.fits and c.best.caught == 1 and c.best.false == 0 and 55 < c.best.setting.above < 70 and 30 < c.best.setting.below < 45


def test_an_incident_does_not_widen_the_range():
    v = noise(2000)
    v[500:520] = [500.0] * 20
    assert choose(made(v, [(495, 530)])).best.setting.above < 70 < choose(made(v)).best.setting.above


def test_a_bigger_budget_never_gives_a_wider_margin():
    r = random.Random(4)
    s = made([r.gauss(50, 5) * (1 + i / 6000) for i in range(6000)])
    m = [choose(s, b).margin for b in (0, 1, 3, 1000)]
    assert m == sorted(m, reverse=True) and m[-1] == 0.05 and m[0] > 0.05


def test_says_when_no_margin_fits():
    r = choose(made(noise(1000) + noise(1000, 2, centre=90, wide=60)), budget=0)
    assert not r.fits


def test_sides_the_metric_cannot_reach_are_dropped():
    s = made([0.0, 50.0, 99.0])
    assert possible(Setting(104, -5), s, None, 100) == Setting() and possible(Setting(104, -5), s, None, None) == Setting(104)
    assert possible(Setting(4, -5), made([-1.0, 2.0]), None, None) == Setting(4, -5)


def test_flat_and_tiny_histories():
    assert choose(made([7.0] * 100)).best.setting.above > 7
    with pytest.raises(ValueError, match="fewer than 20"):
        choose(made([1.0] * 30, [(0, 25)]))


def test_tuned_finds_the_setting_that_fits_the_past():
    v = noise(1000)
    v[700:705] = [57.0] * 5
    s = made(v, [(690, 720)])
    assert tuned(made(noise(1000), [(690, 720)]), []) is None
    rule = tuned(s, grid(s))
    assert replay(s, rule).caught == 1


# 4. The check on later readings

def test_the_picked_setting_never_sees_the_later_half():
    from alertback.report import report
    a, b = noise(1000), noise(1000, 3)
    one, two = report(made(a + b), None, 1.0), report(made(a + [x * 9 for x in b]), None, 1.0)
    assert one.picked == two.picked and one.later.false == 0 and two.later.false > 0
    assert any("broke the page budget" in n for n in two.notes) and any("no incidents given" in n for n in one.notes)


# 5. Messy files

def test_messy_readings(tmp_path):
    f = tmp_path / "r.csv"
    rows = [f"2024-01-01 {i // 60:02d}:{i % 60:02d}:00,{i}" for i in range(100)]
    f.write_text("\ufefftimestamp,value\n" + "\n".join([*rows[50:], *rows[:50], rows[3][:20] + "999", "yesterday,4", "2024-01-01 05:00:00,nan", "2024-01-02", ""]) + "\n")
    times, values, notes = readings(f)
    assert len(times) == 100 and times == sorted(times) and values[3] == 999
    assert [n.split()[0] for n in notes] == ["3", "1", "2"]


def test_times():
    assert stamp("2024-01-01T00:00:00Z") == stamp("2024-01-01 00:00:00") == stamp("2024-01-01T05:00:00+05:00") == stamp("1704067200") == stamp("1704067200000")


def test_incidents_outside_the_readings_are_left_out(tmp_path):
    (tmp_path / "r.csv").write_text("".join(f"{i * 60},{i % 7}\n" for i in range(200)))
    (tmp_path / "i.csv").write_text("start,end\n600,900\n990000,990100\n")
    s, notes = series(tmp_path / "r.csv", tmp_path / "i.csv")
    assert s.incidents == [(600, 900)] and any("1 incidents fall outside" in n for n in notes)


def test_bad_input_is_explained(tmp_path, capsys):
    good, few, swapped, words = (tmp_path / n for n in ("g.csv", "few.csv", "s.csv", "w.csv"))
    good.write_text("".join(f"{i * 60},{i % 7}\n" for i in range(200)))
    few.write_text("0,1\n60,2\n")
    swapped.write_text("start,end\n900,600\n")
    words.write_text("start,end\nmonday,tuesday\n")
    for args in ([tmp_path / "none.csv"], [few], [good, "--incidents", swapped], [good, "--incidents", words], [good, "--above", "1", "--below", "4"], [good, "--for", "0"], [good, "--above", "nan"], [good, "--budget", "-1"]):
        assert main(["test", *map(str, args)]) == 2, args
        assert capsys.readouterr().err.startswith("alertback: ")


def test_command_line_on_a_real_metric(capsys):
    args = ["test", str(ROOT / "examples/ec2-latency.csv.gz"), "--incidents", str(ROOT / "examples/ec2-latency.incidents.csv"), "--above", "47", "--json"]
    assert main(args) == 0
    d = json.loads(capsys.readouterr().out)
    assert d["yours"]["false_per_week"] > 5 and d["suggested"]["false_pages"] == 0 and d["suggested"]["caught"] == 3


def test_demo_offline(monkeypatch, capsys):
    def no(*a, **k):
        raise AssertionError("network used")
    monkeypatch.setattr(socket, "socket", no)
    assert main(["demo"]) == 0
    html = (ROOT / "demo/index.html").read_text()
    assert "http" not in html and html.count('type="range"') == 4


# 6. The published check

def test_study():
    d = json.loads((ROOT / "study/server.json").read_text())
    assert d["series"] == 19 and d["methods"]["alertback"]["incidents"] == 21 and len(d["methods"]) == 6
