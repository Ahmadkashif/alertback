# Status: done

- Tests: `22 passed` (`uv run pytest`, from a clean copy)
- Demo: `uv run alertback demo`, about a second, offline, writes `demo/index.html`

| Criterion | Evidence |
|---|---|
| 1 Replay | `test_counts_catches_*`, `test_hold_*`, `test_threshold_itself_*` |
| 2 Pages as a person gets them | `test_one_page_*`, `test_an_alarm_that_never_stops_*`, `test_more_pages_*` |
| 3 Suggests inside a budget, says when it cannot | `test_suggestion_*`, `test_a_bigger_budget_*`, `test_says_when_no_margin_fits` |
| 4 Checked on later readings | `test_the_picked_setting_never_sees_the_later_half` |
| 5 Messy files | `test_messy_readings`, `test_no_breach_is_carried_across_a_gap`, `test_bad_input_*` |
| 6 Held-out server metrics | `study/server.json`: 16 of 21 caught, 4.0 false pages a week |

## Known gaps

- It missed its own budget of one false page a week on the held-out metrics (4.0 on average, 12 of 19 metrics inside).
- It is only slightly better than using the highest and lowest value seen.
- Fixed thresholds only, and only 21 held-out incidents.
