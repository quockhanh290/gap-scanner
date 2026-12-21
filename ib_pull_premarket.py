"""Pull 1-min extended-hours bars for gap-down event days from IBKR.

For each event in reports/premarket_events.json, fetch that trading day's
1-min bars (04:00-20:00 ET, useRTH=False) via the local forwarder
(127.0.0.1:14002 -> Tailscale -> Legion Gateway, clientId 555, READ-ONLY)
and store raw bars in data_cache_premarket/<SYM>_<DATE>.json.

Pacing: ~5 requests/min max (IBKR guideline: <=60 historical req / 10 min).
Resumable: progress in data_cache_premarket/progress.json; rerun skips done.
Usage: python3 ib_pull_premarket.py [--limit N]
"""
import asyncio, json, os, sys, time
from ib_async import IB, Stock

BASE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(BASE, "data_cache_premarket")
EVENTS = os.path.join(BASE, "reports", "premarket_events.json")
PROGRESS = os.path.join(CACHE, "progress.json")
SLEEP_BETWEEN = 9.0  # seconds between request starts (plus request time)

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
                await ib.connectAsync("127.0.0.1", 14002, clientId=555,
                                      readonly=True, timeout=25)
            return
        except Exception as e:
            print(f"[connect] {e} -> retry in 20s", flush=True)
            await asyncio.sleep(20)

async def main():
    limit = None
    if "--limit" in sys.argv:
        limit = int(sys.argv[sys.argv.index("--limit") + 1])
    os.makedirs(CACHE, exist_ok=True)
    events = json.load(open(EVENTS))
    prog = load_progress()
    todo = [e for e in events
            if prog.get(f"{e['symbol']}_{e['date']}", {}).get("status") not in ("done", "empty")]
    if limit:
        todo = todo[:limit]
    print(f"events total={len(events)} todo_now={len(todo)}", flush=True)

    ib = IB()
    await ensure_connection(ib)
    # qualify all needed symbols once
    syms = sorted({e["symbol"] for e in todo})
    contracts = {}
    batch = [Stock(s, "SMART", "USD") for s in syms]
    for i in range(0, len(batch), 50):
        q = await ib.qualifyContractsAsync(*batch[i:i + 50])
        for c in q:
            contracts[c.symbol] = c
        await asyncio.sleep(1)
    print(f"qualified {len(contracts)}/{len(syms)} symbols", flush=True)

    done = skipped = failed = 0
    t0 = time.time()
    for n, e in enumerate(todo, 1):
        key = f"{e['symbol']}_{e['date']}"
        c = contracts.get(e["symbol"])
        if c is None:
            prog[key] = {"status": "no_contract"}
            save_progress(prog); skipped += 1
            continue
        end = f"{e['date'].replace('-', '')} 23:59:59 US/Eastern"
        bars, err = None, None
        for attempt in range(3):
            try:
                await ensure_connection(ib)
                bars = await ib.reqHistoricalDataAsync(
                    c, endDateTime=end, durationStr="1 D",
                    barSizeSetting="1 min", whatToShow="TRADES", useRTH=False)
                break
            except Exception as ex:
                err = str(ex)[:160]
                if "162" in err or "pacing" in err.lower():
                    print(f"[{key}] pacing -> backoff 60s", flush=True)
                    await asyncio.sleep(60)
                else:
                    await asyncio.sleep(10)
        if bars:
            out = [{"date": b.date.isoformat(), "open": b.open, "high": b.high,
                    "low": b.low, "close": b.close, "volume": b.volume,
                    "wap": b.average, "count": b.barCount} for b in bars]
            path = os.path.join(CACHE, key + ".json")
            tmp = path + ".tmp"
            json.dump(out, open(tmp, "w"))
            os.replace(tmp, path)
            prog[key] = {"status": "done", "bars": len(out)}
            done += 1
        elif bars is not None and len(bars) == 0:
            prog[key] = {"status": "empty"}
            skipped += 1
        else:
            prog[key] = {"status": "failed", "err": err}
            failed += 1
        save_progress(prog)
        if n % 25 == 0 or n == len(todo):
            el = (time.time() - t0) / 60
            print(f"[{n}/{len(todo)}] done={done} empty/skip={skipped} failed={failed} "
                  f"elapsed={el:.1f}m", flush=True)
        await asyncio.sleep(SLEEP_BETWEEN)
    ib.disconnect()
    print(f"PULL FINISHED done={done} skipped={skipped} failed={failed}", flush=True)

if __name__ == "__main__":
    asyncio.run(main())
