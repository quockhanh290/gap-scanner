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

### gapscan/close_run.py  (17:50 ET weekdays)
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
gapscan-close.service/.timer (Mon..Fri 17:50 America/New_York), install.sh (venv + enable timers). Not run by code.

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

## Round 3 (2026-12-21) — pre-open watchlist, order suggestions, open-entry paper book, on-demand news

Why (measured, see EXPERIMENTS.md EXP-25..29): waiting for an intraday recovery gives the edge away; the only
promising (exploratory, not forward-tested) rule is "buy gap-downs at the open, hold 5 sessions". So the owner
decides BEFORE 09:30 with news in hand, enters at the open in Questrade, and a paper book tracks every name.
Brackets: only "no stop" (A) and "TP prev close / SL open x 0.90" (B) are tracked. No 40%-recovery alerts.

Hard constraints unchanged (read-only IBKR, no orders, no reqHistoricalData, nothing under /home/raits/raits).
Every timestamp handled in ET via zoneinfo; IBKR news times are naive UTC.

### gapscan/calendar.py
- `NYSE_HOLIDAYS`: frozenset of ISO dates for 2026 and 2027 (full-day closures):
  2026-01-01 01-19 02-16 04-03 05-25 06-19 07-03 09-07 11-26 12-25;
  2027-01-01 01-18 02-15 03-26 05-31 06-18 07-05 09-06 11-25 12-24.
- `is_session_day(date) -> bool`: weekday and not in NYSE_HOLIDAYS.
- `nth_session_after(date, n) -> str`: the n-th session day strictly after date (n >= 1).

### gapscan/premarket.py (pure)
- `build_watchlist(snaps, universe, now_et, min_gap=-3.0, min_price=10.0) -> dict`
  snaps: {symbol: {"last", "bid", "ask", "prev_close", "last_trade": aware datetime or None}}.
  A snapshot is FRESH when last_trade is today (ET) at or after 04:00 ET and last, prev_close are finite > 0.
  pm_gap_pct = (last / prev_close - 1) * 100. spread_pct = (ask - bid) / ((ask + bid) / 2) * 100 when both > 0,
  else None. Items: fresh, prev_close >= min_price, pm_gap_pct <= min_gap (SPY never an item), sorted by
  pm_gap_pct ascending then symbol. Each item: symbol, prev_close, pm_last, pm_gap_pct, spread_pct.
  Result: {"date", "items", "breadth": len(items), "fresh": n_fresh, "universe_n",
  "spy_pm_gap_pct": SPY's pm gap if SPY fresh else None,
  "market": "stock-specific" if breadth <= 5 else "market-wide"}.
- `enrich(item, ext, daily_bars, pm_dollar_volume, today) -> dict` (returns a new dict):
  ext: {"high13","low13","high26","low26","high52","low52","halted","ex_div_date","ex_div_amount"} (any may be None).
  daily_bars: Yahoo daily bars strictly before today (ascending). Adds:
  "range": {"high52","low52","high26","low26","high13","low13"} copied from ext,
  "pct_above_low52" = (pm_last / low52 - 1) * 100 or None, "dist_high60_pct" = (prev_close / max(high of last 60
  bars) - 1) * 100 (None if < 30 bars), "relvol_prev" = volume of last bar / mean of the 10 non-zero volumes
  before it (None if unavailable), "ret5_pct" = (last close / close 5 bars earlier - 1) * 100 (None if < 6 bars),
  "pm_dollar_volume", and "flags": list in this order, each only when true:
  "HIGH_PREV_VOLUME" (relvol_prev > 2), "HEAVY_PREMARKET" (pm_dollar_volume > 100_000_000),
  "EX_DIVIDEND_TODAY" (ex_div_date == today), "WIDE_SPREAD" (spread_pct > 0.5), "HALTED" (halted truthy and != 0).
- `render(watchlist, mode) -> str`: one block per item. Must contain for each item: the symbol, pm_gap_pct with one
  decimal and a "%" (e.g. "-7.9%"), the line prefix "range: 52w" when low52/high52 known, the flags joined by
  spaces, and the headlines under a line containing "news before". First line contains the market label.
  In mode "0925" each item also contains the order line from orders.render_order (see below).

### gapscan/orders.py (pure)
- `suggest_order(ref_price, prev_close, today, account=40000.0, alloc=0.15, stop_frac=0.10) -> dict`:
  {"limit": round(ref_price, 2), "shares": floor(account * alloc / ref_price), "notional": round(shares*ref,2),
  "exit_date": calendar.nth_session_after(today, 5), "tp": round(prev_close, 2),
  "sl": round(ref_price * (1 - stop_frac), 2)}.
- `render_order(order) -> str` contains "BUY LMT {limit:.2f}", "{shares} sh", "TP {tp:.2f}", "SL {sl:.2f}",
  and the exit_date.

### gapscan/news.py
- `clean_headline(text) -> str`: drop a leading "{...}" block and a leading "!" then strip.
- `window(items, since_utc, before_utc) -> list`: keep items with since_utc < time < before_utc (item time naive
  UTC or aware); return [{"utc": "YYYY-MM-DD HH:MM", "prov", "title"(cleaned), "article_id"}] oldest first.
  This is the point-in-time guard: an item at or after before_utc is never returned.
- `fetch(ib, con_id, since_utc, before_utc, n=20) -> list`: one ib.reqHistoricalNews(con_id,
  "DJ-N+DJ-RTG+DJ-RTPRO+BRFG+BRFUPDN", start, end, n) where start = before_utc formatted
  "%Y-%m-%d %H:%M:%S.0" and end = before_utc + 1 minute (IBKR returns the newest n items BEFORE start); then window().
- `fetch_bodies(ib, items, limit=5) -> list`: ib.reqNewsArticle(prov, article_id) for at most `limit` items.

### gapscan/premarket_run.py (runtime; `python -m gapscan.premarket_run 0900|0925`)
`run_premarket(cfg, mode, now_et=None, ib_factory=IB, yahoo_daily=..., yahoo_pm_dollar_volume=..., sleep=time.sleep)`
- Allowed windows: mode "0900" 08:55–09:20 ET, mode "0925" 09:20–09:29 ET; outside -> RuntimeError (like open_scan).
- Not a session day (calendar) -> {"status":"not_session"}, no connection, nothing written.
- Connect readonly with cfg.ib_client_id; reqMarketDataType(1); cached conIds as in open_scan; snapshots for the
  universe AND SPY via ib.reqTickers in batches of 50 (sleep 1.5 between batches). From each ticker read last, bid,
  ask, close (prev close) and lastTimestamp (aware or None) into the snaps dict.
- SPY not fresh -> status "error" ("no pre-market trading seen"), notify error, nothing else written.
- For watchlist items ONLY: ib.reqMktData(contract, "165,236,456", False, False); sleep(3); read
  high13week/low13week/high26week/low26week/high52week/low52week/halted/dividends(nextDate, nextAmount);
  ib.cancelMktData(contract). Never stream for non-items.
- For each item: news.fetch(ib, conId, since = previous session 16:00 ET in UTC, before = now in UTC, n=20);
  yahoo_daily(symbol) -> bars; yahoo_pm_dollar_volume(symbol, today) -> float or None; enrich().
- Write reports/premarket_{date}_{mode}.json (watchlist incl. enrichment; mode "0925" adds "order" per item from
  orders.suggest_order(pm_last, prev_close, today, cfg.account_usd, cfg.alloc, cfg.stop_frac)).
- notify.send(cfg, "watchlist", title, render(watchlist, mode), now_et, payload=watchlist). Zero items is still
  a message ("no gap-downs").
- Any exception -> status "error", notify error, never raise, always disconnect.

### open_scan changes
- Allowed window becomes 09:31–09:55 ET. deploy timer 09:31.
- On status "ok": for every gap-down hit write the paper entries (paper_open.record_entries) and send one
  notify level "confirm" whose body contains, per hit, the symbol, the real gap and orders.render_order
  computed from the real open.

### gapscan/paper_open.py
- `record_entries(home, open_result)`: append to reports/paper_open_book.json entries
  {"id": f"{date}-{symbol}", "symbol", "date", "entry": open, "prev_close", "picked": False, "reason": None,
  "A": {"status": "open"}, "B": {"status": "open", "tp": round(prev_close,2), "sl": round(open*0.90, 2)}}.
  Ids already present are not duplicated.
- `settle(entry, day0_minutes, later_days, fee=0.0015) -> dict` returns {"A": ..., "B": ...}.
  A: exit at close of later_days[4] (the 5th session after entry); fewer than 5 days -> {"status":"open"}.
  B: day0_minutes are all 1-minute bars of the entry day from 09:30 to 15:59 (aware ET, ascending) — None means
  not available yet -> {"status":"open","note":"no_day0_minutes"}. On each day0 bar: low <= sl -> exit at sl
  ("sl_d0"), checked before high >= tp -> exit at tp ("tp_d0"). Days 1..5 (later_days): open <= sl -> exit at
  open ("sl_gap"); open >= tp -> exit at open ("tp_gap"); low <= sl -> sl ("sl"); high >= tp -> tp ("tp");
  day 5 without a hit -> close ("time"); fewer than 5 days without a hit -> {"status":"open"}.
  Closed results: {"status":"closed","exit_date","exit_price","reason","net_pct"} with
  net_pct = round((exit/entry - 1 - 2*fee) * 100, 4).
- `update_book(book, minutes_by_id, daily_by_symbol, reasons, picks) -> book`: for each entry, settle variants
  still open (closed ones are never recomputed); later_days = bars after entry date (ascending);
  set "reason" from reasons[id] when present; set picked=True when id in picks.
- `settle_from_disk(home, today, minute_fetch, daily_fetch)`: loads the book, fetches what open entries need
  (minute_fetch(symbol, date) -> list|None; daily_fetch(symbol) -> bars), ingests reasons
  (inbox/reasons/*.json, validated by reasons.validate) and picks (inbox/picks/*.json: {"ids": [...]}),
  saves, returns the book. close_run must call settle_from_disk.

### gapscan/reasons.py
- CATALYST_TYPES (12, as orb_stocks/classify_catalysts.py), SUBSTANCE, MAGNITUDE enums.
- `validate(obj) -> (ok: bool, error: str|None)`: requires "id" str, catalyst_type in CATALYST_TYPES,
  is_idiosyncratic bool, catalyst_substance in SUBSTANCE, magnitude_signal in MAGNITUDE; if is_idiosyncratic is
  False, catalyst_type must be "macro_or_sector_wide". Never deletes inbox files.

### gapscan/more_news.py (Jarvis "read more news" button; `python -m gapscan.more_news SYMBOL LEVEL`)
`run_more_news(cfg, symbol, level, now_et=None, ib_factory=IB, state_dir=None) -> dict` printed as JSON by main().
- level: "body" (bodies of the latest overnight headlines, max 5 articles), "back3d" (headlines since 3 calendar
  days before now, n=50).
- `blocked(now_et) -> str|None`: returns a reason inside Track 1 windows (ET): 09:29–09:36, 09:58–10:05,
  10:18–12:32, 13:43–15:57, 23:18–02:02 (crosses midnight); else None. Blocked -> {"status":"blocked","reason"}.
- Daily cap 20 calls per ET date, counted in state_dir/more_news_{date}.count; over cap -> {"status":"capped"}.
- Connects readonly with cfg.more_news_client_id (default 558). Never qualifies more than the one symbol.
- Result {"status":"ok","symbol","level","headlines":[...],"bodies":[...]}.
- deploy/jarvis_more_news.md documents an authorized_keys line with
  command="/home/raits/gap-scanner/.venv/bin/python -m gapscan.more_news $SSH_ORIGINAL_COMMAND",no-pty,
  no-port-forwarding,no-agent-forwarding,no-X11-forwarding (the wrapper must validate SYMBOL ^[A-Z.]{1,6}$ and
  LEVEL in {body, back3d} before anything else).

### notify / config / deploy
- notify.send(cfg, level, title, body, when_et, payload=None): payload (if given) stored under "payload".
- Config adds: account_usd=40000.0, alloc=0.15, stop_frac=0.10, more_news_client_id=558, sec_contact=None
  (.env: ACCOUNT_USD, ALLOC, STOP_FRAC, MORE_NEWS_CLIENT_ID, SEC_CONTACT).
- deploy: gapscan-premarket-0900.{service,timer} (Mon..Fri 09:00 ET), gapscan-premarket-0925 (09:25),
  gapscan-open.timer 09:31, close 17:30; all Persistent=false; install.sh installs all.

### Analyst consensus (added 2026-12-21, owner request)
- `yahoo.consensus(symbol, http=requests) -> dict|None`: Yahoo quoteSummary modules recommendationTrend,financialData
  (cookie from https://fc.yahoo.com + crumb from /v1/test/getcrumb, one session reused). Returns
  {"key", "mean", "n", "target_mean", "now": {strongBuy,buy,hold,sell,strongSell} (period "0m"),
  "prev": same for "-1m"}; any failure -> None (never raises). Unofficial endpoint: losing it must not break a run.
- premarket_run passes consensus(symbol) to enrich (new keyword argument consensus=None); enrich stores it under
  "consensus". render prints a line starting "consensus:" with key upper-case, mean, n and target when present.
  No flag is derived from consensus (unmeasured).

### Round 3 clarifications (binding for the tests)
- `run_premarket(cfg, mode, now_et=None, ib_factory=IB, yahoo_daily=..., yahoo_pm_dollar_volume=..., consensus_fn=yahoo.consensus, sleep=time.sleep)`.
  The universe is read from cfg.home/universe_2025_2026.txt; SPY is always added to the snapshot request.
  Streaming fields are read from the ticker returned by reqMktData after the injected sleep.
- `run_more_news` validates first: symbol must match ^[A-Z][A-Z.]{0,5}$ and level must be "body" or "back3d",
  otherwise {"status":"invalid"} with no connection. Then blocked(), then the cap, then connect.
- `yahoo.pm_dollar_volume(symbol, today)`: Yahoo chart 1m includePrePost=true range=1d, sum of close*volume for
  bars 04:00–09:29 ET of today; None on failure. Default for yahoo_pm_dollar_volume.
- Default yahoo_daily(symbol) = fetch_bars(symbol, today-120 days, yesterday, cfg.home) bars (errors -> []).

### Round 3b (2026-12-21) — day-5 exit reminder in the 09:00 message
- `paper_open.exits_due(book, today) -> list`: entries whose `calendar.nth_session_after(entry["date"], 5) == today`,
  each {"id","symbol","date","entry","picked","B_status": entry["B"]["status"]}, sorted picked first, then symbol.
  book may be {"entries":[...]} or a list. Empty book -> [].
- `premarket.render(watchlist, mode)`: when watchlist.get("exits_today") is non-empty, right after the first line
  print a line containing "EXIT TODAY" and then one line per exit containing the symbol, the entry date, the entry
  price with two decimals, the word "PICKED" when picked, and "bracket already closed" when B_status == "closed".
  This section is printed even when there are no gap-down items (the "no gap-downs" line still follows).
- `run_premarket` mode "0900" only: after the session-day check and before connecting, load
  reports/paper_open_book.json (missing -> []) and set watchlist["exits_today"] = exits_due(book, today).
  If the run later fails (status "error"), the error notification body must still contain the EXIT TODAY lines.
  Mode "0925" does not repeat the reminder.

### Round 3c (2026-12-21, from the first real dry run on raits-vps)
- qualifyContracts returns None for a symbol IBKR no longer knows (KVUE on 2026-12-21). premarket_run and
  open_scan must skip None entries (never cache them) instead of failing the whole run.
- premarket_run: "last_trade" is ticker.lastTimestamp only. Never fall back to ticker.time (that is the receipt
  time, so an untraded name would look fresh and its bid/ask midpoint could show a false gap).
- Open scan window becomes 09:33–09:55 ET and its timer fires at 09:34 (09:31 is a RAITS MAX_HOLD slot on the
  same Gateway).
- run_premarket gains `clock=lambda: dt.datetime.now(ET)`. Before enriching each item it calls clock(); once
  clock() >= 09:28:00 ET of today it stops enriching. Items not enriched are dropped from "items" and listed in
  watchlist["skipped_for_time"] (symbols, gap order). The run still writes and sends (status "ok"), and render
  prints a line containing "not checked (time)" followed by those symbols. The connection is closed before 09:29.

### Round 3d (2026-12-21, second real dry run as user gapscan, 06:26 ET)
- yahoo.consensus: fc.yahoo.com answers HTTP 404 while setting the cookie (measured from raits-vps); its status
  must be ignored. Only the crumb and quoteSummary responses are checked.
- run_premarket: every wait for streamed IBKR data must let ib_async process ticks. Default `sleep=None` means
  `ib.sleep` of the connected IB object (time.sleep blocks the event loop: measured, tick 165 fields stayed None
  in the run but were filled after 3 s with ib.sleep). An injected sleep is still used when given.
- Snapshots measured at 13.0 s per 50 symbols (156 s for the universe): the 09:25 timer moves to 09:21 ET
  (window 09:20–09:29 unchanged; the 09:28 stop still applies).
