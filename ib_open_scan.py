#!/usr/bin/env python3
"""Gap-Down Open Scan — bản TRONG PHIÊN chạy bằng IBKR (thay cho nến ngày Nasdaq).

Vì sao tồn tại: nến ngày của phiên đang chạy chưa được Nasdaq publish lúc
10:40 ET, nên scanner.py không bao giờ quét được phiên cùng ngày ở bản mở cửa.
Bản này lấy qua IB Gateway (client 556, READ-ONLY, market data DELAYED type 3):
  - open hôm nay + prev close (snapshot delayed — open là số chốt, delayed ~15')
  - giá gần nhất + volume luỹ kế tới hiện tại (tạm tính)
Universe + cờ earnings + phân tầng dùng lại từ scanner.py (Nasdaq).
Đệm thể tích TB10: chỉ tải history Nasdaq cho các mã HIT (nhanh, song song).
Từ 2026-11-02: báo cáo thêm mục GAP-UP tại mở cửa (gap >= +3%) — danh sách
ứng viên G0b để theo dõi trong phiên; điểm vào G0b vẫn là GIÁ ĐÓNG CỬA
(phiếu ở báo cáo đóng cửa 05:30), mục này chỉ là watchlist, không phải lệnh.

Chạy: .venv/bin/python ib_open_scan.py [--top 600] [--min-gap -3]
In "DUPLICATE <date>" nếu phiên đã báo (đọc reports/.last_open_scan.txt).
Xuất: reports/gap_scan_<date>_open.md + .json
"""
import argparse, asyncio, json, os, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE_DIR)
import scanner as S  # get_universe, get_history, get_earnings, tier

from ib_async import IB, Stock

CLIENT_ID = 556
STATE = os.path.join(BASE_DIR, "reports", ".last_open_scan.txt")
REPORTS = os.path.join(BASE_DIR, "reports")


def tier_up(gap):
    if gap >= 8:
        return "EXTREME"
    if gap >= 5:
        return "STRONG"
    return "WATCH"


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


async def run(top_n, min_cap, min_price, min_gap, min_gap_up=3.0):
    universe = S.get_universe(top_n, min_cap)
    print(f"Universe: {len(universe)} ma", file=sys.stderr, flush=True)
    ensure_forwarder()
    ib = IB()
    await ib.connectAsync("127.0.0.1", 14002, clientId=CLIENT_ID,
                          readonly=True, timeout=30)
    ib.reqMarketDataType(3)  # delayed
    # ngay phien moi nhat theo SPY daily bars (1 request)
    spy = Stock("SPY", "SMART", "USD")
    await ib.qualifyContractsAsync(spy)
    bars = await ib.reqHistoricalDataAsync(
        spy, endDateTime="", durationStr="3 D", barSizeSetting="1 day",
        whatToShow="TRADES", useRTH=True)
    session_date = str(bars[-1].date)[:10]
    if os.path.exists(STATE) and open(STATE).read().strip() == session_date:
        print(f"DUPLICATE {session_date}")
        ib.disconnect()
        return
    # qualify theo lo
    contracts = {}
    raw = [Stock(u["symbol"], "SMART", "USD") for u in universe]
    for i in range(0, len(raw), 100):
        q = await ib.qualifyContractsAsync(*raw[i:i + 100])
        for c in q:
            if c is None:
                continue  # contract không resolve được (vd OXY.WS) — bỏ qua, không crash
            contracts[c.symbol] = c
        await asyncio.sleep(0.5)
    print(f"Qualified: {len(contracts)}/{len(universe)}", file=sys.stderr, flush=True)
    # snapshots delayed theo lo 50
    ticks = {}
    items = list(contracts.items())
    for i in range(0, len(items), 50):
        chunk = [c for _, c in items[i:i + 50]]
        tks = await ib.reqTickersAsync(*chunk)
        for t in tks:
            ticks[t.contract.symbol] = t
        await asyncio.sleep(1.5)
    ib.disconnect()
    # ghep hits (ca hai phia: down <= min_gap, up >= min_gap_up)
    by_sym = {u["symbol"]: u for u in universe}
    hits, up_hits, checked = [], [], 0
    for sym, t in ticks.items():
        o, pc = t.open, t.close
        if not o or not pc or o != o or pc != pc:  # None/NaN
            continue
        checked += 1
        if pc < min_price:
            continue
        gap = (o / pc - 1) * 100
        if gap <= min_gap:
            target, tier = hits, S.tier(gap)
        elif gap >= min_gap_up:
            target, tier = up_hits, tier_up(gap)
        else:
            continue
        last = t.last if t.last and t.last == t.last else o
        fill = ((last - o) / abs(o - pc) * 100) if o != pc else 0.0
        u = by_sym.get(sym, {})
        target.append({**u, "symbol": sym, "date": session_date,
                       "prev_close": pc, "open": o, "close": last,
                       "gap_pct": round(gap, 2),
                       "day_change_pct": round((last / pc - 1) * 100, 2),
                       "gap_filled_pct": round(fill, 1),
                       "volume": t.volume if t.volume and t.volume == t.volume else None,
                       "rel_volume": None, "tier": tier,
                       "source": "ibkr_delayed"})
    hits.sort(key=lambda x: x["gap_pct"])
    up_hits.sort(key=lambda x: -x["gap_pct"])
    # rel_volume cho hits tu Nasdaq history (song song, chi hits)
    all_hits = hits + up_hits
    if all_hits:
        def avg_vol(h):
            bars_h = S.get_history(h["symbol"])
            vols = [b["volume"] for b in bars_h[1:11] if b.get("volume")]
            h["avg_vol_10"] = (sum(vols) / len(vols)) if vols else None
            if h["avg_vol_10"] and h.get("volume"):
                h["rel_volume"] = round(h["volume"] / h["avg_vol_10"], 2)
            return h
        with ThreadPoolExecutor(max_workers=6) as ex:
            all_hits = list(ex.map(avg_vol, all_hits))
        hits = [h for h in all_hits if h["gap_pct"] < 0]
        up_hits = [h for h in all_hits if h["gap_pct"] > 0]
        # earnings: ngay phien + hom truoc
        d0 = date.fromisoformat(session_date)
        earn = {}
        for delta in (0, 1):
            for sym, e in S.get_earnings((d0 - timedelta(days=delta)).isoformat()).items():
                earn.setdefault(sym, e)
        for h in all_hits:
            if h["symbol"] in earn:
                h["earnings"] = earn[h["symbol"]]
    # xuat bao cao
    os.makedirs(REPORTS, exist_ok=True)
    base = os.path.join(REPORTS, f"gap_scan_{session_date}_open")
    with open(base + ".json", "w") as f:
        json.dump({"date": session_date, "checked": checked, "hits": hits,
                   "up_hits": up_hits},
                  f, indent=2, ensure_ascii=False)
    icon = {"EXTREME": "🚨", "STRONG": "🔴", "WATCH": "🟠"}
    n = {t: sum(1 for h in hits if h["tier"] == t) for t in icon}
    lines = [f"🔻 GAP-DOWN SAU MỞ CỬA — phiên {session_date} (IBKR trong phiên, delayed ~15 phút; gap tại open là số chốt, giá gần nhất + volume là tạm tính)",
             f"Đã quét {checked} mã | {len(hits)} mã gap <= {min_gap:.0f}% — 🚨 EXTREME {n['EXTREME']} · 🔴 STRONG {n['STRONG']} · 🟠 WATCH {n['WATCH']}", ""]
    for h in hits:
        if h["tier"] == "WATCH":
            continue
        e = h.get("earnings")
        tag = f" | 📊 Earnings: EPS {e['eps_actual']} vs dự báo {e['eps_forecast']} (surprise {e['surprise_pct']}%)" if e and e.get("eps_actual") else ""
        rv = f"{h['rel_volume']}x" if h.get("rel_volume") else "n/a"
        lines.append(f"{icon[h['tier']]} {h['symbol']} [{h['tier']}] gap {h['gap_pct']}% | {h['prev_close']} -> open {h['open']} -> last {h['close']} ({h['day_change_pct']}%) | lấp gap tạm {h['gap_filled_pct']}% | Vol {rv} TB10 (luỹ kế tới hiện tại){tag}")
        lines.append(f"   {h.get('name','')} — cap ${h.get('market_cap',0)/1e9:.1f}B — {h.get('sector','')}")
    watch = [h for h in hits if h["tier"] == "WATCH"]
    if watch:
        lines.append("")
        lines.append(f"🟠 WATCH ({len(watch)} mã, 8 mã gap mạnh nhất):")
        for h in watch[:8]:
            lines.append(f"🟠 {h['symbol']} gap {h['gap_pct']}% | {h['prev_close']} -> open {h['open']} -> last {h['close']} ({h['day_change_pct']}%)")
    # muc GAP-UP: ung vien G0b (watchlist — diem vao la gia DONG CUA, phieu o bao cao 05:30)
    nu = {t: sum(1 for h in up_hits if h["tier"] == t) for t in icon}
    lines.append("")
    lines.append(f"🟢 GAP-UP SAU MỞ CỬA — ứng viên G0b (phiên {session_date}): {len(up_hits)} mã gap >= +{min_gap_up:.0f}% — 🚨 EXTREME {nu['EXTREME']} · 🔴 STRONG {nu['STRONG']} · 🟠 WATCH {nu['WATCH']}")
    lines.append("   Chỉ để theo dõi trong phiên: G0b vào tại giá ĐÓNG CỬA (đóng cửa >= $10), phiếu chính thức ở báo cáo đóng cửa 05:30 — không phải lệnh vào tại mở cửa.")
    for h in up_hits:
        if h["tier"] == "WATCH":
            continue
        e = h.get("earnings")
        tag = f" | 📊 Earnings: EPS {e['eps_actual']} vs dự báo {e['eps_forecast']} (surprise {e['surprise_pct']}%)" if e and e.get("eps_actual") else ""
        rv = f"{h['rel_volume']}x" if h.get("rel_volume") else "n/a"
        lines.append(f"{icon[h['tier']]} {h['symbol']} [{h['tier']}] gap +{h['gap_pct']}% | {h['prev_close']} -> open {h['open']} -> last {h['close']} ({h['day_change_pct']}%) | Vol {rv} TB10 (luỹ kế tới hiện tại){tag}")
        lines.append(f"   {h.get('name','')} — cap ${h.get('market_cap',0)/1e9:.1f}B — {h.get('sector','')}")
    uwatch = [h for h in up_hits if h["tier"] == "WATCH"]
    if uwatch:
        lines.append(f"🟠 WATCH-UP ({len(uwatch)} mã, 8 mã gap mạnh nhất):")
        for h in uwatch[:8]:
            lines.append(f"🟠 {h['symbol']} gap +{h['gap_pct']}% | {h['prev_close']} -> open {h['open']} -> last {h['close']} ({h['day_change_pct']}%)")
    report = "\n".join(lines)
    with open(base + ".md", "w") as f:
        f.write(report + "\n")
    with open(STATE, "w") as f:
        f.write(session_date)
    print(report)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--top", type=int, default=600)
    ap.add_argument("--min-cap", type=float, default=2e9)
    ap.add_argument("--min-price", type=float, default=10.0)
    ap.add_argument("--min-gap", type=float, default=-3.0)
    ap.add_argument("--min-gap-up", type=float, default=3.0)
    a = ap.parse_args()
    asyncio.run(run(a.top, a.min_cap, a.min_price, a.min_gap, a.min_gap_up))
