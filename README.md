# alertback

Alert thresholds are often numbers that somebody guessed once, so people on call get woken up for nothing and then stop trusting the alarm. alertback replays past readings and past incidents through a threshold and shows what it would have caught, what it would have missed and how many false pages it would have sent.

It uses plain arithmetic. No model is used.

![Real server metrics with a threshold to drag](demo/screenshot.png)

## Quick start

```sh
uv run alertback demo          # four real server metrics, about a second, writes demo/index.html
uv run alertback test readings.csv --incidents incidents.csv --above 80 --ceiling 100
```

`readings.csv` has a time and a value on each row. `incidents.csv` has a start and an end, and the marked moment if you know it.

```
suggested      above 60.63 or below 31.05
               caught 2 of 2 incidents, typically 200 min after the marked moment; 0 false pages, 0.0 a week
fair check     above 57.31 or below 37.36, chosen on the earlier half only
               on the later half: caught 1 of 1 incidents, at the marked moment; 24 false pages, 24.0 a week (budget 1)
note           the check on later readings broke the page budget, so readings outside the earlier range are now ordinary. Test again as the metric changes
```

## How it works

1. **Replay.** Every reading goes through the threshold. One episode is one page. An alarm that was already ringing before an incident gets no credit for it.
2. **Suggest.** The threshold goes just past the highest and lowest reading outside incidents. How far past is decided by a trial inside your own history: the tightest margin that stayed inside your page budget.
3. **Check.** The same choice is made again on the earlier half alone and scored on the later half, so you see how it does on readings it never saw.

## Measured results

Data: the Numenta Anomaly Benchmark, real metrics with marked incidents. The method was built on 28 metrics that are not from servers (road traffic, tweets, advert prices, machines). It was then frozen and run on 19 server metrics. For each one the threshold came from the first half, about a week in most cases, and was scored on the second half. There were 21 incidents.

| How the threshold was set | Caught | Expected by luck | Within 2 hours of the marked moment | False pages a week, per metric | Metrics within 1 false page a week |
|---|---|---|---|---|---|
| **alertback** | 16 | 9 | 13 | 4.0 | 12 of 19 |
| Tuned to fit past incidents | 15 | 7 | 11 | 4.0 | 13 of 19 |
| Highest and lowest value seen | 17 | 9 | 11 | 4.7 | 11 of 19 |
| Mean plus or minus 3 sd | 18 | 14 | 8 | 13.2 | 5 of 19 |
| 99th percentile | 17 | 14 | 6 | 10.1 | 5 of 19 |
| 99th percentile, 3 readings in a row | 6 | 1 | 6 | 0.2 | 17 of 19 |

**How to read this**

- **It missed its target.** alertback was asked for one false page a week and sent four. Four metrics sent 78 of the 90 false pages, because their ordinary readings later went well outside the earlier range.
- It sends about a third of the false pages that "3 sd" does, and catches more incidents close to the moment they were marked.
- It is only slightly better than using the highest and lowest value seen.
- The incident windows in this data are wide, so some catches are luck. "Expected by luck" is what the same number of pages at random times would catch.
- Twenty-one incidents is a small number. A difference of one or two means little.

**Fitting past incidents did not help.** The obvious idea is to pick the setting that would have caught the incidents you had. On the 28 building metrics that caught 22 of 40 with 0.42 false pages a week, against 27 and 0.26 for simply staying clear of ordinary readings. One or two incidents are too few to learn from.

After the first scoring I made two small fixes: a side the metric cannot reach is dropped, and exactly 1.0 a week counts as inside a budget of 1. Catches and false pages did not change.

## Limits

- Fixed thresholds only. A metric that grows, or has a strong daily rhythm, needs something else, and the check will show it.
- One metric at a time.
- The suggestion is only as good as the history. A week is short.
- It cannot know which pages somebody acted on. It only knows the incidents you give it.

## Reproduce

```sh
git clone https://github.com/numenta/NAB data/nab && git -C data/nab checkout ea702d75cc2258d9d7dd35ca8e5e2539d71f3140
uv run python scripts/study.py other && uv run python scripts/study.py server
uv run pytest
```

Sources and licences: [DATA_LICENSES.md](DATA_LICENSES.md). The code is MIT.
