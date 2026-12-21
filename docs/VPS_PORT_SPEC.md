# gap-scanner VPS port — implementation spec (2026-12-21)

Goal: run the gap scanner on raits-vps next to the RAITS trading system WITHOUT touching RAITS.
New code lives in the package `gapscan/` of this repo. Legacy scripts in the repo root stay as they are
(research history); nothing in production imports them.

## Hard constraints

- Never import, read or write anything under /home/raits/raits. Own directory /home/raits/gap-scanner, own venv.
- IBKR: connect to 127.0.0.1:4002 with readonly=True, clientId from config (default 556). No order API calls at all
  (no placeOrder, cancelOrder, reqGlobalCancel). No historical-data requests to IBKR anywhere in gapscan/.
- Daily bars come from Yahoo (chart API), never from IBKR. Nasdaq API is dead; do not call it.
- A failed or partial data fetch must never be reported as "no gaps" and must never advance state.
- All times are US/Eastern via zoneinfo("America/New_York"); never rely on the machine timezone.
- Text written to reports/logs/notifications is English.

## Modules (pure functions first; IO thin wrappers)

Bar = dict with keys date ("YYYY-MM-DD"), open, high, low, close, volume (floats; volume may be 0/None).

### gapscan/config.py
`load_config(env=os.environ) -> Config` dataclass: ib_host="127.0.0.1", ib_port=4002, ib_client_id=556,
home (GAPSCAN_HOME, default repo root), jarvis_url (JARVIS_URL or None), jarvis_token (JARVIS_TOKEN or None).
Reads optional `<home>/.env` (KEY=VALUE lines) before env; env wins.

### gapscan/universe.py
`load_universe(path) -> list[str]`: reads universe_2025_2026.txt, skips blank lines and lines starting with "#",
strips, upper-cases, de-duplicates keeping order. Raises ValueError if fewer than 100 symbols.

### gapscan/sessions.py
- `sessions_from_bars(spy_bars) -> list[str]`: sorted unique dates of SPY bars (the trading calendar is derived
  from data, no holiday table).
- `session_index(sessions, date) -> int` (ValueError if date is not a session).
- `nth_session_after(sessions, date, n) -> str | None`: the session n positions after `date`; None if beyond data.

### gapscan/x2g1.py  (must match strategy_v2.find_events / strat_signal / blocked_dates exactly)
- `event_features(bars, i) -> dict | None` for bar i (i >= 1), prev = bars[i-1]:
  gap_pct = (open/prev_close - 1)*100; gap_filled_pct = (close-open)/abs(open-prev_close)*100, 0.0 if open == prev_close;
  close_position = (close-low)/(high-low), 0.5 if high == low; rel_volume = volume / mean(non-zero volumes of
  bars[max(0,i-10):i]), None if no mean or no volume; distance_from_high60_pct = (prev_close / max(high of
  bars[max(0,i-60):i]) - 1)*100 if i >= 30 else None. Returns None if prev_close is falsy.
- `x2g1_signal(ev) -> bool`: the backtest rounds gap_pct to 2 decimals before this check, so do the same:
  -10 <= round(gap_pct, 2) <= -3 and gap_filled_pct >= 30 and close_position >= 0.6 and
  rel_volume not None and <= 1.5 and distance_from_high60_pct not None and <= -10. Also requires close >= 10.
- `g1_blocked(spy_bars, date) -> bool`: with j = index of date in spy_bars and j >= 200:
  close_j < mean(close[j-199..j]) and close_j/close[j-20] - 1 < -0.08. False if j < 200.
- `screen_session(bars_by_sym, date, spy_bars) -> dict`: for every symbol having a bar on `date` whose previous
  bar is the previous SESSION (from SPY sessions; otherwise record symbol in "skipped_no_prev"), compute features;
  returns {"date", "g1_blocked", "passed": [ev...] sorted by gap_filled_pct desc, "top3": first 3 of passed
  (empty list when g1_blocked), "near": events failing exactly one gate, "checked": n, "skipped_no_prev": [...]}.
  ev includes symbol, close, prev_close and the five features.

### gapscan/g0b.py  (rules: g0b_paper_book.md, but sessions counted on the NYSE calendar derived from SPY)
`rebuild_book(bars_by_sym, sessions, start, end, hold=20, min_gap=0.03, min_price=10.0, fee=0.003,
cohort_usd=500.0) -> dict`:
- Entry session d: every session with start <= d <= end. A symbol enters on d when it has bars on d and on the
  previous session, gap = open_d/close_prev - 1 >= min_gap and close_d >= min_price. entry_close = close_d.
- Sizing: usd_per_name = cohort_usd / (number of entries on d); shares = floor(usd_per_name / entry_close).
- Exit session = nth_session_after(sessions, d, hold). If it exists and <= end and the symbol has a bar on it:
  closed with exit_date, exit_close, net_pct = exit_close/entry_close - 1 - fee. If it exists and <= end but no bar:
  stays open with note "no_bar_at_exit". Otherwise open.
- sessions_held for open positions = number of sessions s with d < s <= end, capped at hold.
- Output {"open": [...], "closed": [...], "as_of": end, "entries_by_date": {d: n}}; each position has symbol,
  entry_date, entry_close, shares, usd_per_name, sessions_held (open) or exit fields (closed). Sorted by
  (entry_date, symbol). Deterministic: same input -> identical output.

### gapscan/open_scan.py
`evaluate_open(ticks, universe, now_et, min_price=10.0, down=-3.0, up=3.0, min_coverage=0.90) -> dict`
ticks: {symbol: {"open", "prev_close", "last", "time"}} (time = tz-aware datetime of last tick or None).
- A tick is FRESH when time is not None, time converted to ET has today's date (now_et.date()) and is >= 09:30 ET,
  and open and prev_close are positive finite numbers.
- If fewer than 5% of universe symbols are fresh -> status "not_session" (weekend/holiday/before open).
- Else if fresh/len(universe) < min_coverage -> status "incomplete" (state must NOT advance; caller alerts).
- Else status "ok". gap_pct = (open/prev_close - 1)*100; hits = fresh symbols with prev_close >= min_price and
  gap_pct <= down, sorted ascending; up_hits = gap_pct >= up, sorted descending.
- Always returns {"status", "date", "coverage", "fresh", "universe_n", "hits", "up_hits", "missing": [symbols]}.
`run_open_scan(cfg)`: IO wrapper — connect, reqMarketDataType(1), qualify in batches of 100 (cache conIds in
data/contracts.json), reqTickers in batches of 50 with 1.5 s pauses, disconnect in finally, evaluate, write
reports/open_<date>.json + .md, state file reports/.gapscan_last_open only when status ok, notify.
Refuses to start if now_et is outside 09:36–09:55 ET unless --force.

### gapscan/yahoo.py
Daily bars via https://query2.finance.yahoo.com/v8/finance/chart/{sym}?period1=..&period2=..&interval=1d
(UTC timestamps -> date in America/New_York). Cache per symbol data/yahoo/<SYM>.json, incremental. Pacing
>= 0.4 s between requests, single thread, retry 3 times with backoff on 429/5xx. Returns (bars, error).

### gapscan/close_run.py  (17:30 ET weekdays)
1. Refresh Yahoo bars for SPY + universe. 2. sessions from SPY; if today is not a session -> exit quietly
(status not_session). 3. coverage = symbols with a bar today / universe; < 0.90 -> status incomplete, alert,
no state advance. 4. x2g1 screen_session(today). 5. rebuild_book(start="2026-11-02", end=today) and write
reports/g0b_book_<date>.json; also reconcile against the frozen legacy reports/g0b_paper_state.json
(entries before 2026-12-11 present in one and not the other) into the report. 6. write reports/close_<date>.json
+ .md, notify.

### gapscan/notify.py
`send(cfg, level, title, body, when_et)`: always append a JSON line {system:"gap-scanner", level, title, body,
et} to outbox/<YYYY-MM-DD>.jsonl. If cfg.jarvis_url: POST the same JSON with header
Authorization: Bearer <token>, timeout 10 s; failures are logged, never raised.

### deploy/
systemd --user units: gapscan-open.service/.timer (OnCalendar=Mon..Fri *-*-* 09:40:00 America/New_York),
gapscan-close.service/.timer (Mon..Fri 17:30 America/New_York), install.sh (venv + enable timers). Not run by code.

## Round 2 (2026-12-21, after review)

1. `run_open_scan(cfg, force=False, now_et=None, ib_factory=IB, session_check=spy_traded_today, sleep=time.sleep)`.
   - `session_check(now_et)` returns True / False / None. False -> status "not_session", write nothing, no state.
     None -> status "error", notify level "error", no state. Default implementation
     `yahoo.spy_traded_today(now_et)`: Yahoo chart SPY range=1d interval=1m; True when the last bar's ET date is
     today and its time >= 09:30; False when the last bar is from an earlier date; None on any fetch/parse error.
     The session check runs BEFORE connecting to IBKR.
   - Any exception from connect/qualify/reqTickers -> status "error", notify level "error" with the exception text
     in body, never raise, always disconnect.
   - Contracts whose conId is cached in data/contracts.json are NOT passed to qualifyContracts; build them as
     Stock(symbol, "SMART", "USD") with conId set. Only uncached symbols are qualified.
   - All pauses go through the injected sleep.
2. `run_close` must also never raise: wrap the whole run, notify level "error" on exception.
3. deploy/gapscan-open.timer: Persistent=false (a scan after a reboot at 11:00 is meaningless).
   install.sh: abort with a clear message if `loginctl show-user $USER -p Linger` is not Linger=yes
   (user timers do not run without lingering); do not enable lingering yourself.

## Acceptance
tests/ (written by the reviewer, not the implementer) must pass: python -m pytest tests -q. Add requirements.txt
(ib_async, requests, pytest).
