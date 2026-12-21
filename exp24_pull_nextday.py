#!/usr/bin/env python3
"""EXP-24 helper — pull day+1 1-min bars (04:00-20:00 ET, useRTH=False) from IBKR.

Reads reports/exp24_pull_list.json [{symbol, day1_date}], stores bars in
data_cache_nextday/<SYM>_<DAY1>.json via the local forwarder
(127.0.0.1:14002 -> Legion Gateway, clientId 556, READ-ONLY).
Pattern mirrors ib_pull_premarket.py (clientId 555 there; 556 here per task).

Pacing: 9s between request starts; 60s backoff on pacing errors (162).
Resumable: progress in data_cache_nextday/progress.json; existing files skipped.

Usage:
  python3 exp24_pull_nextday.py --probe   # 5 items spread across the date range
  python3 exp24_pull_nextday.py           # full pull (resumable)
  python3 exp24_pull_nextday.py --limit N
"""
import asyncio, json, os, sys, time
from ib_async import IB, Stock

BASE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(BASE, "data_cache_nextday")
PULL_LIST = os.path.join(BASE, "reports", "exp24_pull_list.json")
PROGRESS = os.path.join(CACHE, "progress.json")
SLEEP_BETWEEN = 9.0


def load_progress():
    if os.path.exists(PROGRESS):
        return json.load(open(PROGRESS))
    return {}


def save_progress(p):
    tmp = PROGRESS + ".tmp"
    json.dump(p, open(tmp, "w"))
    os.replace(tmp, PROGRESS)


async def ensure_connection(ib):
    while True:
        try:
            if not ib.isConnected():
                await ib.connectAsync("127.0.0.1", 14002, clientId=556,
                                      readonly=True, timeout=25)
            return
        except Exception as e:
            print(f"[connect] {e} -> retry in 20s", flush=True)
            await asyncio.sleep(20)


async def main():
    probe = "--probe" in sys.argv
    limit = None
    if "--limit" in sys.argv:
        limit = int(sys.argv[sys.argv.index("--limit") + 1])
    os.makedirs(CACHE, exist_ok=True)
    items = json.load(open(PULL_LIST))
    prog = load_progress()

    def done(it):
        k = f"{it['symbol']}_{it['day1_date']}"
        return (os.path.exists(os.path.join(CACHE, k + ".json"))
                or prog.get(k, {}).get("status") in ("done", "empty"))

    todo = [it for it in items if not done(it)]
    if probe:
        src = sorted(items, key=lambda x: x["day1_date"])
        idx = sorted({0, len(src) // 4, len(src) // 2, 3 * len(src) // 4, len(src) - 1})
        todo = [src[i] for i in idx]
        print(f"PROBE: {[ (t['symbol'], t['day1_date']) for t in todo ]}", flush=True)
    if limit:
        todo = todo[:limit]
    print(f"pull list total={len(items)} todo_now={len(todo)}", flush=True)

    ib = IB()
    await ensure_connection(ib)
    syms = sorted({it["symbol"] for it in todo})
    contracts = {}
    batch = [Stock(s, "SMART", "USD") for s in syms]
    for i in range(0, len(batch), 50):
        q = await ib.qualifyContractsAsync(*batch[i:i + 50])
        for c in q:
            contracts[c.symbol] = c
        await asyncio.sleep(1)
    print(f"qualified {len(contracts)}/{len(syms)} symbols", flush=True)

    n_done = n_empty = n_failed = 0
    t0 = time.time()
    for n, it in enumerate(todo, 1):
        key = f"{it['symbol']}_{it['day1_date']}"
        c = contracts.get(it["symbol"])
        if c is None:
            prog[key] = {"status": "no_contract"}
            save_progress(prog)
            n_failed += 1
            continue
        t_start = time.time()
        end = f"{it['day1_date'].replace('-', '')} 23:59:59 US/Eastern"
        bars, err = None, None
        for attempt in range(3):
            try:
                await ensure_connection(ib)
                bars = await ib.reqHistoricalDataAsync(
                    c, endDateTime=end, durationStr="1 D",
                    barSizeSetting="1 min", whatToShow="TRADES", useRTH=False)
                break
            except Exception as ex:
                err = str(ex)[:200]
                if "162" in err or "pacing" in err.lower():
                    print(f"[{key}] pacing -> backoff 60s", flush=True)
                    await asyncio.sleep(60)
                else:
                    await asyncio.sleep(10)
        dt = time.time() - t_start
        if bars:
            out = [{"date": b.date.isoformat(), "open": b.open, "high": b.high,
                    "low": b.low, "close": b.close, "volume": b.volume,
                    "wap": b.average, "count": b.barCount} for b in bars]
            path = os.path.join(CACHE, key + ".json")
            tmp = path + ".tmp"
            json.dump(out, open(tmp, "w"))
            os.replace(tmp, path)
            prog[key] = {"status": "done", "n_bars": len(out)}
            n_done += 1
            print(f"[{n}/{len(todo)}] {key} {len(out)} bars in {dt:.1f}s", flush=True)
        elif bars is not None and len(bars) == 0:
            prog[key] = {"status": "empty", "err": err}
            n_empty += 1
            print(f"[{n}/{len(todo)}] {key} EMPTY (err={err})", flush=True)
        else:
            prog[key] = {"status": "failed", "err": err}
            n_failed += 1
            print(f"[{n}/{len(todo)}] {key} FAILED err={err}", flush=True)
        save_progress(prog)
        wait = SLEEP_BETWEEN - (time.time() - t_start)
        if wait > 0 and n < len(todo):
            await asyncio.sleep(wait)
    print(f"DONE ok={n_done} empty={n_empty} failed={n_failed} "
          f"elapsed={time.time() - t0:.0f}s", flush=True)
    ib.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
