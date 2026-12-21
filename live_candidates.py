#!/usr/bin/env python3
"""Live check (delayed snapshots) of today's candidate names + index regime.
Fill% = (last-open)/(prev_close-open) for gap-down names; range pos = (last-low)/(high-low).
Regime: SPY last vs MA200 from daily cache (through yesterday) + 20-session return.
"""
import asyncio, json, os, statistics as st
from ib_async import IB, Stock

BASE = os.path.dirname(os.path.abspath(__file__))
SYMS = ["SPY", "QQQ", "AMZN", "EME", "PWR", "GOOGL"]

def avg_vol10(sym):
    fp = os.path.join(BASE, "data_cache_2025_2026", f"{sym}.json")
    if not os.path.exists(fp):
        return None
    rows = json.load(open(fp))
    vols = [r["volume"] for r in rows[-10:] if r.get("volume")]
    return st.mean(vols) if vols else None

def spy_regime(spy_last):
    rows = json.load(open(os.path.join(BASE, "data_cache_2025_2026", "SPY.json")))
    closes = [r["close"] for r in rows]
    ma200 = st.mean(closes[-200:])
    ret20 = closes[-1] / closes[-21] - 1
    gate_halt = (spy_last < ma200) and (ret20 < -0.08)
    return ma200, ret20, gate_halt

async def main():
    ib = IB()
    await ib.connectAsync("127.0.0.1", 14002, clientId=556, readonly=True, timeout=25)
    ib.reqMarketDataType(3)
    cons = []
    for s in SYMS:
        c = Stock(s, "SMART", "USD")
        await ib.qualifyContractsAsync(c)
        cons.append(c)
    tks = await ib.reqTickersAsync(*cons)
    data = {}
    for s, t in zip(SYMS, tks):
        data[s] = {"last": t.last if t.last == t.last else t.close,
                   "open": t.open, "high": t.high, "low": t.low,
                   "prev_close": t.close, "volume": t.volume}
    ib.disconnect()
    spy = data["SPY"]
    ma200, ret20, halt = spy_regime(spy["last"])
    print(f"SPY last {spy['last']:.2f} (prev {spy['prev_close']:.2f}, {spy['last']/spy['prev_close']-1:+.2%}) | MA200 {ma200:.2f} | SPY tren MA200: {spy['last'] > ma200} | ret20 {ret20*100:+.1f}% | Cong regime G1 DUNG giao dich: {halt}")
    q = data["QQQ"]
    print(f"QQQ last {q['last']:.2f} ({q['last']/q['prev_close']-1:+.2%})")
    for s in ["AMZN", "EME", "PWR", "GOOGL"]:
        d = data[s]
        gap = d["open"] / d["prev_close"] - 1
        fill = (d["last"] - d["open"]) / (d["prev_close"] - d["open"]) if d["prev_close"] != d["open"] else 0
        pos = (d["last"] - d["low"]) / (d["high"] - d["low"]) if d["high"] != d["low"] else 0
        av = avg_vol10(s)
        proj_rv = None
        if av and d["volume"] == d["volume"]:
            proj_rv = (d["volume"] / 0.55) / av  # ~55% of day volume by 13:30 ET
        print(f"{s}: prev {d['prev_close']:.2f} open {d['open']:.2f} (gap {gap*100:+.2f}%) last {d['last']:.2f} | fill {fill*100:+.0f}% | rangepos {pos:.2f} | low {d['low']:.2f} high {d['high']:.2f}" + (f" | proj relvol {proj_rv:.2f}" if proj_rv else ""))

asyncio.run(main())
