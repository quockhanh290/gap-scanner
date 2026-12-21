"""Small deterministic NYSE session calendar for 2026 and 2027."""

import datetime as dt


NYSE_HOLIDAYS = frozenset({
    "2026-01-01", "2026-01-19", "2026-02-16", "2026-04-03",
    "2026-05-25", "2026-06-19", "2026-07-03", "2026-09-07",
    "2026-11-26", "2026-12-25", "2027-01-01", "2027-01-18",
    "2027-02-15", "2027-03-26", "2027-05-31", "2027-06-18",
    "2027-07-05", "2027-09-06", "2027-11-25", "2027-12-24",
})


def _date(value: str | dt.date) -> dt.date:
    return dt.date.fromisoformat(value) if isinstance(value, str) else value


def is_session_day(date: str | dt.date) -> bool:
    day = _date(date)
    return day.weekday() < 5 and day.isoformat() not in NYSE_HOLIDAYS


def nth_session_after(date: str | dt.date, n: int) -> str:
    if n < 1:
        raise ValueError("n must be at least 1")
    day = _date(date)
    found = 0
    while found < n:
        day += dt.timedelta(days=1)
        if is_session_day(day):
            found += 1
    return day.isoformat()
