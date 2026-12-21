import datetime as dt
import os
import random
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


def weekdays(start, n, skip=()):
    """n weekday dates from start (inclusive), skipping the given ISO dates (market holidays)."""
    out, d = [], dt.date.fromisoformat(start)
    while len(out) < n:
        if d.weekday() < 5 and d.isoformat() not in skip:
            out.append(d.isoformat())
        d += dt.timedelta(days=1)
    return out


def flat_bars(dates, price=50.0, volume=1_000_000):
    return [{"date": d, "open": price, "high": price * 1.01, "low": price * 0.99,
             "close": price, "volume": volume} for d in dates]


def random_bars(dates, seed, start=60.0):
    rng = random.Random(seed)
    bars, px = [], start
    for d in dates:
        o = px * (1 + rng.uniform(-0.12, 0.06))
        c = o * (1 + rng.uniform(-0.05, 0.08))
        h = max(o, c) * (1 + rng.uniform(0, 0.03))
        lo = min(o, c) * (1 - rng.uniform(0, 0.03))
        if rng.random() < 0.05:
            h = lo = o = c  # zero-range bar
        bars.append({"date": d, "open": o, "high": h, "low": lo, "close": c,
                     "volume": rng.choice([0, rng.randint(100_000, 5_000_000)])})
        px = c
    return bars
