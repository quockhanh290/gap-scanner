#!/usr/bin/env python3
"""Pull IBKR daily bars for a list of symbols and report the session bar.
Ad-hoc helper for the gap-scan close run (G0b gap-up candidates, GOOGL close,
G0b paper exits) when the session goes the IBKR fallback path.
Usage: .venv/bin/python ibkr_bars.py 2026-12-03 SYM1,SYM2,... [out.json]
"""
import asyncio, json, os, subprocess, sys
from ib_async import IB, Stock

BASE = os.path.dirname(os.path.abspath(__file__))
DATE = sys.argv[1]
SYMS = sys.argv[2].split(",")
OUT = sys.argv[3] if len(sys.argv) > 3 else os.path.join(BASE, "reports", f"ibkr_bars_{DATE}.json")

async def main():
    ib = IB()
    try:
        await ib.connectAsync("127.0.0.1", 14002, clientId=556, readonly=True, timeout=25)
    except Exception:
        subprocess.Popen(["setsid", os.path.join(BASE, ".venv", "bin", "python"), os.path.join(BASE, "ib_fwd.py")],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        await asyncio.sleep(4)
        await ib.connectAsync("127.0.0.1", 14002, clientId=556, readonly=True, timeout=25)
    out = []
    for sym in SYMS:
        try:
            c = Stock(sym, "SMART", "USD")
            await ib.qualifyContractsAsync(c)
            bars = await ib.reqHistoricalDataAsync(c, endDateTime="", durationStr="3 M",
                                                    barSizeSetting="1 day", whatToShow="TRADES", useRTH=True)
            by = {str(b.date): b for b in bars}
            if DATE not in by:
                out.append({"symbol": sym, "error": "no bar for session"})
                continue
            ds = sorted(by)
            i = ds.index(DATE)
            b, prev = by[DATE], by[ds[i - 1]]
            out.append({"symbol": sym, "prev_close": prev.close, "open": b.open, "high": b.high,
                        "low": b.low, "close": b.close, "volume": b.volume,
                        "gap": b.open / prev.close - 1, "day_chg": b.close / prev.close - 1})
        except Exception as e:
            out.append({"symbol": sym, "error": str(e)[:80]})
        await asyncio.sleep(0.7)
    ib.disconnect()
    json.dump(out, open(OUT, "w"), indent=2)
    ok = [o for o in out if "error" not in o]
    err = [o for o in out if "error" in o]
    print(f"pulled={len(ok)} errors={len(err)}")
    for o in ok:
        print(f"{o['symbol']}: prev {o['prev_close']:.2f} open {o['open']:.2f} close {o['close']:.2f} gap {o['gap']*100:+.2f}% day {o['day_chg']*100:+.2f}%")
    for o in err:
        print(f"ERR {o['symbol']}: {o['error']}")

asyncio.run(main())
