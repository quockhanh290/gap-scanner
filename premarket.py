#!/usr/bin/env python3
"""
Pre-market Gap-Down Scanner (US) — quét gap TRƯỚC giờ mở cửa.
Nguồn: Nasdaq extended-trading API (markettype=pre) — last trade premarket,
pre-market volume, so với giá đóng cửa phiên trước (previousInfo).
gap_pre = last_pre / prev_close - 1.

Chạy: python3 premarket.py [--top 600] [--min-gap -3] [--min-vol 50000] [--symbols NVDA,AAPL,...]
Lưu ý thanh khoản: premarket trước 07:00 ET rất mỏng; khoảng đáng tin nhất 08:00–09:30 ET.
"""
import argparse, json, os, sys, time
from concurrent.futures import ThreadPoolExecutor
import requests

H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
     "Accept": "application/json"}
BASE = "https://api.nasdaq.com"


def get_json(url, tries=2):
    for i in range(tries):
        try:
            r = requests.get(url, timeout=15, headers=H)
            if r.status_code == 200:
                return r.json()
            time.sleep(1.0 * (i + 1))
        except Exception:
            time.sleep(1.0 * (i + 1))
    return None


def money(s):
    if s is None: return None
    try: return float(str(s).replace("$", "").replace(",", "").replace("%", ""))
    except Exception: return None


def get_universe(top_n, min_cap=2e9):
    j = get_json(f"{BASE}/api/screener/stocks?tableonly=true&limit={top_n}&offset=0")
    rows = (((j or {}).get("data") or {}).get("table") or {}).get("rows") or []
    out = []
    for r in rows:
        cap = money(r.get("marketCap")) or 0
        sym = (r.get("symbol") or "").strip()
        nm = r.get("name") or ""
        if not sym or any(c in sym for c in "^/~"): continue
        if any(k in nm for k in ("Depositary Shares representing", "ZONES", "Notes due", "% Cumulative", "% Depositary")): continue
        if cap >= min_cap:
            out.append({"symbol": sym, "name": nm, "market_cap": cap})
    return out


def get_pre(sym):
    j = get_json(f"{BASE}/api/quote/{sym}/extended-trading?assetclass=stocks&markettype=pre")
    d = (j or {}).get("data") or {}
    rows = ((d.get("infoTable") or {}).get("rows") or [])
    prev_close = money(str(d.get("previousInfo") or "").replace("Market Close:", ""))
    if not rows: return None
    cons = rows[0].get("consolidated") or ""   # "$281.743 -2.077 (-0.73%)"
    last = money(cons.split(" ")[0]) if cons else None
    vol = money(rows[0].get("volume"))
    if last is None or not prev_close: return None
    return {"symbol": sym, "prev_close": prev_close, "pre_last": last,
            "pre_gap_pct": round((last / prev_close - 1) * 100, 2),
            "pre_volume": vol or 0,
            "pre_high": rows[0].get("highPrice"), "pre_low": rows[0].get("lowPrice")}


def tier(g):
    return "EXTREME" if g <= -8 else ("STRONG" if g <= -5 else "WATCH")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--top", type=int, default=600)
    ap.add_argument("--min-gap", type=float, default=-3.0)
    ap.add_argument("--min-vol", type=float, default=50000, help="premarket volume tối thiểu (lọc nhiễu mã chưa giao dịch)")
    ap.add_argument("--symbols", default=None, help="quét danh sách cụ thể, cách nhau dấu phẩy — bỏ qua universe")
    a = ap.parse_args()

    if a.symbols:
        universe = [{"symbol": s.strip(), "name": "", "market_cap": 0} for s in a.symbols.split(",") if s.strip()]
        a.min_vol = 0
    else:
        universe = get_universe(a.top)
    print(f"Universe: {len(universe)} mã", file=sys.stderr, flush=True)

    with ThreadPoolExecutor(max_workers=6) as ex:
        results = list(ex.map(lambda u: get_pre(u["symbol"]), universe))
    info = {u["symbol"]: u for u in universe}
    hits = []
    for r in results:
        if not r: continue
        if r["pre_gap_pct"] <= a.min_gap and r["pre_volume"] >= a.min_vol:
            r.update({"name": info[r["symbol"]]["name"], "market_cap": info[r["symbol"]]["market_cap"],
                      "tier": tier(r["pre_gap_pct"])})
            hits.append(r)
    hits.sort(key=lambda x: x["pre_gap_pct"])

    icon = {"EXTREME": "🚨", "STRONG": "🔴", "WATCH": "🟠"}
    lines = [f"🌅 PREMARKET GAP-DOWN — {len(hits)} mã gap <= {a.min_gap:.0f}% (pre-vol >= {a.min_vol:,.0f})", ""]
    for h in hits:
        lines.append(f"{icon[h['tier']]} {h['symbol']} [{h['tier']}] pre-gap {h['pre_gap_pct']}% | prev close {h['prev_close']} -> pre {h['pre_last']} | pre-vol {h['pre_volume']:,.0f}")
        if h["name"]: lines.append(f"   {h['name']} — cap ${h['market_cap']/1e9:.1f}B")
    report = "\n".join(lines)
    print(report)

    os.makedirs(os.path.join(os.path.dirname(os.path.abspath(__file__)), "reports"), exist_ok=True)
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "reports", "premarket_last.json")
    with open(out, "w") as f: json.dump({"hits": hits}, f, indent=2, ensure_ascii=False)


if __name__ == "__main__":
    main()
