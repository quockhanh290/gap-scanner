"""Trading-session helpers derived entirely from SPY bars."""


def sessions_from_bars(spy_bars: list[dict]) -> list[str]:
    return sorted({bar["date"] for bar in spy_bars})


def session_index(sessions: list[str], date: str) -> int:
    try:
        return sessions.index(date)
    except ValueError as exc:
        raise ValueError(f"{date} is not a trading session") from exc


def nth_session_after(sessions: list[str], date: str, n: int) -> str | None:
    if n < 0:
        raise ValueError("n must be non-negative")
    index = session_index(sessions, date) + n
    return sessions[index] if index < len(sessions) else None

