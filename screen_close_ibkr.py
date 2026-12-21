#!/usr/bin/env python3
"""Full X2G1 close screen for a session using IBKR daily bars (Nasdaq-lag fallback).
Hit set = the session's open-scan report (IBKR opens). For each hit, pull 3M daily
bars from IBKR: gap/fill/pos from the session bar, relvol = session vol / prior-10
avg, dist_high60 from prior 59 highs + session high. Frozen X2G1 gates.
Usage: python3 screen_close_ibkr.py 2026-10-30
"""
import asyncio, json, os, statistics as st, sys
from ib_async import IB, Stock

BASE = os.path.dirname(os.path.abspath(__file__))
DATE = sys.argv[1] if len(sys.argv) > 1 else "2026-10-30"

async def main():
    rep = json.load(open(os.path.join(BASE, "reports", f"gap_scan_{DATE}_open.json")))
    hits = rep["hits"]
    print(f"hits tu open-scan: {len(hits)}")
    ib = IB()
    try:
        await ib.connectAsync("127.0.0.1", 14002, clientId=556, readonly=True, timeout=25)
    except Exception:
        import subprocess
        subprocess.Popen(["setsid", os.path.join(BASE, ".venv", "bin", "python"), os.path.join(BASE, "ib_fwd.py")],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        await asyncio.sleep(4)
        await ib.connectAsync("127.0.0.1", 14002, clientId=556, readonly=True, timeout=25)
    out = []
    for h in hits:
        sym = h["symbol"]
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
            gap = b.open / prev.close - 1
            fill = (b.close - b.open) / (prev.close - b.open) if prev.close != b.open else 0.0
            pos = (b.close - b.low) / (b.high - b.low) if b.high != b.low else 0.0
            vols = [by[d].volume for d in ds[max(0, i - 10):i] if by[d].volume]
            relvol_ibkr = b.volume / st.mean(vols) if vols else None
            # rel_volume MUST use the backtest calibration source (Yahoo) end-to-end:
            # IBKR historical daily volumes undercount consolidated volume ~2x.
            relvol = relvol_ibkr
            try:
                import requests as rq
                j = rq.get(f"https://query2.finance.yahoo.com/v8/finance/chart/{sym}?range=3mo&interval=1d",
                           headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}, timeout=15).json()
                res = j["chart"]["result"][0]
                from datetime import datetime, timezone
                yv = {}
                for t, v in zip(res["timestamp"], res["indicators"]["quote"][0]["volume"]):
                    if v:
                        yv[datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%d")] = v
                yds = sorted(yv)
                yi = yds.index(DATE)
                yavg = st.mean([yv[d] for d in yds[max(0, yi - 10):yi]])
                relvol = yv[DATE] / yavg
            except Exception:
                pass
            highs = [by[d].high for d in ds[max(0, i - 59):i]] + [b.high]
            dist = b.close / max(highs) - 1
            gates = {"gap": -0.10 <= gap <= -0.03, "fill>=30": fill >= 0.30, "pos>=0.6": pos >= 0.6,
                     "relvol<=1.5": (relvol is not None and relvol <= 1.5), "dist<=-10%": dist <= -0.10}
            out.append({"symbol": sym, "gap": gap, "fill": fill, "pos": pos, "relvol": relvol,
                        "dist60": dist, "close": b.close, "prev_close": prev.close,
                        "pass": all(gates.values()), "gates": gates})
        except Exception as e:
            out.append({"symbol": sym, "error": str(e)[:80]})
        await asyncio.sleep(0.7)
    ib.disconnect()
    json.dump(out, open(os.path.join(BASE, "reports", f"x2g1_screen_{DATE}.json"), "w"), indent=2)
    passed = [o for o in out if o.get("pass")]
    near = [o for o in out if not o.get("pass") and "gap" in o and sum(o["gates"].values()) == 4]
    errs = [o for o in out if "error" in o]
    print(f"screened={len(out)} errors={len(errs)} PASS={len(passed)} near-miss(4/5)={len(near)}")
    for o in passed:
        print(f"PASS {o['symbol']}: close {o['close']:.2f} gap {o['gap']*100:.2f}% fill {o['fill']*100:.0f}% pos {o['pos']:.2f} relvol {o['relvol']:.2f} dist60 {o['dist60']*100:.1f}% | target {o['prev_close']:.2f} stop {o['close']*0.88:.2f}")
    for o in near:
        bad = [k for k, v in o["gates"].items() if not v]
        print(f"NEAR {o['symbol']}: close {o['close']:.2f} gap {o['gap']*100:.2f}% fill {o['fill']*100:.0f}% pos {o['pos']:.2f} relvol {o['relvol']:.2f} dist60 {o['dist60']*100:.1f}% | fails: {bad}")

asyncio.run(main())
