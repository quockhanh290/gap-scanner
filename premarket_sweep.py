#!/usr/bin/env python3
"""Premarket sweep — TOÀN THỊ TRƯỜNG (top 600) trước giờ mở cửa.

Khác ib_open_scan (chạy sau mở cửa, gap tại open là số chốt): bản này chạy
trong premarket, lấy last price delayed (IBKR type 3) so với prev close
để lên danh sách ứng viên gap-down của phiên sắp mở.
CẢNH BÁO ĐÃ ĐO (EXP-09): gap premarket LẠC QUAN hệ thống so với gap mở cửa
thật — lệch ~+1,7pp lúc 08:00 ET, ~+0,65pp lúc 09:00 ET, MAE ~2pp.
→ Đây là danh sách THEO DÕI, không phải phiếu lệnh. Số chốt: open scan 21:55,
phiếu chốt ở báo cáo đóng cửa.

Chạy: .venv/bin/python premarket_sweep.py [--top 600] [--min-gap -3]
Không đụng file state của open/close scan.
"""
import argparse, asyncio, json, os, subprocess, sys, time
from datetime import datetime
from zoneinfo import ZoneInfo

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE_DIR)
import scanner as S

from ib_async import IB, Stock

CLIENT_ID = 556
REPORTS = os.path.join(BASE_DIR, "reports")


def ensure_forwarder():
    import socket
    s = socket.socket()
    s.settimeout(2)
    try:
        s.connect(("127.0.0.1", 14002))
        s.close()
        return
    except Exception:
        pass
    subprocess.Popen(
        [os.path.join(BASE_DIR, ".venv", "bin", "python"),
         os.path.join(BASE_DIR, "ib_fwd.py")],
        stdout=open("/tmp/ib_fwd.log", "ab"), stderr=subprocess.STDOUT,
        stdin=subprocess.DEVNULL, start_new_session=True, cwd=BASE_DIR)
    time.sleep(3)


def valid(x):
    return x is not None and x == x and x > 0


async def run(top_n, min_cap, min_price, min_gap, side="down"):
    universe = S.get_universe(top_n, min_cap)
    print(f"Universe: {len(universe)} ma", file=sys.stderr, flush=True)
    ensure_forwarder()
    ib = IB()
    await ib.connectAsync("127.0.0.1", 14002, clientId=CLIENT_ID,
                          readonly=True, timeout=30)
    ib.reqMarketDataType(3)  # delayed
    contracts = {}
    raw = [Stock(u["symbol"], "SMART", "USD") for u in universe]
    for i in range(0, len(raw), 100):
        q = await ib.qualifyContractsAsync(*raw[i:i + 100])
        for c in q:
            contracts[c.symbol] = c
        await asyncio.sleep(0.5)
    print(f"Qualified: {len(contracts)}/{len(universe)}", file=sys.stderr, flush=True)
    ticks = {}
    items = list(contracts.items())
    for i in range(0, len(items), 50):
        chunk = [c for _, c in items[i:i + 50]]
        try:
            tks = await asyncio.wait_for(ib.reqTickersAsync(*chunk), timeout=60)
            for t in tks:
                ticks[t.contract.symbol] = t
        except Exception as e:
            print(f"chunk {i}: {type(e).__name__} {e}", file=sys.stderr, flush=True)
        await asyncio.sleep(1.5)
    ib.disconnect()
    by_sym = {u["symbol"]: u for u in universe}
    hits, checked = [], 0
    for sym, t in ticks.items():
        last, pc = t.last, t.close
        if not valid(pc) or pc < min_price:
            continue
        checked += 1
        if not valid(last):
            continue
        gap = (last / pc - 1) * 100
        if side == "down" and gap > min_gap:
            continue
        if side == "up" and gap < abs(min_gap):
            continue
        u = by_sym.get(sym, {})
        hits.append({**u, "symbol": sym, "prev_close": pc, "pre_last": last,
                     "pre_gap_pct": round(gap, 2), "tier": S.tier(gap) if side == "down" else "GAP-UP"})
    hits.sort(key=lambda x: x["pre_gap_pct"], reverse=(side == "up"))
    now_et = datetime.now(ZoneInfo("America/New_York")).strftime("%H:%M ET")
    rel = "<=" if side == "down" else ">="
    print(f"PREMARKET SWEEP {now_et} (delayed ~15') — checked {checked} ma, {len(hits)} ma pre-gap {rel} {abs(min_gap):.0f}% ({side})")
    for h in hits[:30]:
        print(f"{h['symbol']} [{h['tier']}] pre-gap {h['pre_gap_pct']}% | prev {h['prev_close']} -> pre-last {h['pre_last']} | "
              f"{h.get('name','')} — cap ${h.get('market_cap',0)/1e9:.1f}B — {h.get('sector','')}")
    out = os.path.join(REPORTS, f"premarket_sweep_{side}_{datetime.now(ZoneInfo('America/New_York')).date()}.json")
    with open(out, "w") as f:
        json.dump({"checked": checked, "hits": hits}, f, indent=2, ensure_ascii=False)
    print(f"saved {out}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--top", type=int, default=600)
    ap.add_argument("--min-cap", type=float, default=2e9)
    ap.add_argument("--min-price", type=float, default=10.0)
    ap.add_argument("--min-gap", type=float, default=-3.0)
    ap.add_argument("--side", choices=["down", "up"], default="down")
    a = ap.parse_args()
    asyncio.run(run(a.top, a.min_cap, a.min_price, a.min_gap, a.side))
