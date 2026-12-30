# alertback: spec

**User:** an engineer on call whose alert thresholds were guessed once and never checked.

**Core idea:** replay past readings through a threshold, compare the pages it would have sent with the incidents that really happened, and do that for many settings, so the number is chosen on evidence.

## Acceptance criteria

1. Given readings (time, value) and incidents (start, end), it replays any setting (above or below a value, for so many readings in a row) and reports incidents caught, incidents missed, false pages per week, and how long after the incident began the page came.
2. Pages are counted as a person would get them: one page per episode, a new one only after a quiet spell. An alarm that is always on, or that was already ringing before an incident, gets no credit for it.
3. It searches settings and suggests one that stays inside a page budget the user gives. It says so when no setting fits, or when the history holds no incident to learn from.
4. It checks its own suggestion: the setting is chosen on the earlier readings and scored on later ones it did not see, and both results are shown.
5. Gaps, repeated and unordered times, and unreadable rows are handled and reported.
6. The method is measured on real server metrics not used while building it, next to common rules of thumb.

## Out of scope

Sending alerts, reading from a monitoring service, seasonal or learned detectors, several metrics in one rule.
