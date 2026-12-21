#!/usr/bin/env python3
"""
Gap-Down Scanner Bot (US stocks) — v1
Mẫu chuẩn: GOOGL 2026-10-29 — prev close 324.89 -> open 286.875 = gap -11.70%,
đóng cửa -12.64%, sau earnings miss (EPS 2.12 vs forecast 2.94, surprise -27.9%).

Luồng:
  1. Universe: top N mã theo market cap từ Nasdaq screener (1 call, chỉ lấy danh sách + cap).
  2. Mỗi mã: Nasdaq historical API -> 2 phiên gần nhất + ~10 phiên tính volume TB.
     gap_pct = open_hôm_nay / close_hôm_trước - 1
  3. Lọc: gap <= ngưỡng, giá >= min_price, cap >= min_cap. Phân tầng:
     EXTREME <= -8% | STRONG -8..-5% | WATCH -5..-3%
  4. Gắn cờ earnings nếu mã có lịch/report earnings hôm nay hoặc hôm qua (Nasdaq calendar).
  5. Xuất reports/gap_scan_<date>.md + .json, in bản tóm tắt kiểu Telegram ra stdout.
     Nếu có env TELEGRAM_BOT_TOKEN + TELEGRAM_CHAT_ID thì gửi Telegram, không có thì bỏ qua.

Chỉ dùng stdlib + requests. Chạy: python3 scanner.py [--date YYYY-MM-DD] [--top 600] [--min-gap -3]
--date = ngày phiên Mỹ cần quét (mặc định: phiên gần nhất có dữ liệu).
"""
import argparse, json, os, sys, time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
import requests

H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
     "Accept": "application/json"}
BASE = "https://api.nasdaq.com"
PACE_S = 0.12  # rate discipline: nhẹ nhàng với nguồn free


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


def get_universe(top_n, min_cap):
    j = get_json(f"{BASE}/api/screener/stocks?tableonly=true&limit={top_n}&offset=0")
    rows = (((j or {}).get("data") or {}).get("table") or {}).get("rows") or []
    out = []
    for r in rows:
        cap = money(r.get("marketCap")) or 0
        sym = (r.get("symbol") or "").strip()
        # bỏ mã có ký tự lạ (preferred shares, units...) cho sạch
        if not sym or any(c in sym for c in "^/~"): continue
        nm = r.get("name") or ""
        # loại công cụ phái sinh/cổ phiếu ưu đãi đội lốt: depositary preferred, ZONES, notes...
        if any(k in nm for k in ("Depositary Shares representing", "ZONES", "Notes due", "% Cumulative", "% Depositary")): continue
        if cap >= min_cap:
            out.append({"symbol": sym, "name": r.get("name") or "", "market_cap": cap,
                        "sector": r.get("sector") or ""})
    return out


def get_history(sym, days_back=20):
    today = date.today()
    frm = (today - timedelta(days=days_back)).isoformat()
    j = get_json(f"{BASE}/api/quote/{sym}/historical?assetclass=stocks&fromdate={frm}&todate={today.isoformat()}&random=1")
    rows = (((j or {}).get("data") or {}).get("tradesTable") or {}).get("rows") or []
    bars = []
    for r in rows:  # API trả mới -> cũ
        bars.append({"date": r.get("date"), "open": money(r.get("open")), "high": money(r.get("high")),
                     "low": money(r.get("low")), "close": money(r.get("close")),
                     "volume": money(r.get("volume"))})
    return [b for b in bars if b["open"] is not None and b["close"] is not None]


def get_earnings(d_iso):
    j = get_json(f"{BASE}/api/calendar/earnings?date={d_iso}")
    rows = ((j or {}).get("data") or {}).get("rows") or []
    m = {}
    for r in rows:
        m[r.get("symbol")] = {"eps_forecast": r.get("epsForecast"), "eps_actual": r.get("eps"),
                              "surprise_pct": r.get("surprise")}
    return m


def tier(gap):
    if gap <= -8: return "EXTREME"
    if gap <= -5: return "STRONG"
    return "WATCH"


def scan(target_date, top_n, min_cap, min_price, min_gap):
    universe = get_universe(top_n, min_cap)
    print(f"Universe: {len(universe)} mã (top {top_n} theo cap, cap >= ${min_cap/1e9:.0f}B)", file=sys.stderr, flush=True)
    hits, checked, latest_dates = [], 0, {}
    with ThreadPoolExecutor(max_workers=6) as ex:
        all_bars = list(ex.map(lambda u: get_history(u["symbol"]), universe))
    print(f"Đã tải history cho {len(all_bars)} mã", file=sys.stderr, flush=True)
    for u, bars in zip(universe, all_bars):
        if len(bars) < 2: continue
        # chọn phiên đích: nếu --date thì khớp ngày, không thì lấy phiên mới nhất
        idx = None
        for i, b in enumerate(bars):
            d_iso = None
            try:
                mm, dd, yy = b["date"].split("/")
                d_iso = f"{yy}-{mm}-{dd}"
            except Exception: pass
            latest_dates[d_iso] = latest_dates.get(d_iso, 0) + 1
            if target_date and d_iso == target_date: idx = i; break
            if not target_date: idx = 0; break
        if idx is None or idx + 1 >= len(bars): continue
        cur, prev = bars[idx], bars[idx + 1]
        checked += 1
        if cur["open"] is None or prev["close"] in (None, 0): continue
        gap = (cur["open"] / prev["close"] - 1) * 100
        if gap > min_gap or cur["close"] < min_price: continue
        day_chg = (cur["close"] / prev["close"] - 1) * 100
        fill = ((cur["close"] - cur["open"]) / abs(cur["open"] - prev["close"]) * 100) if cur["open"] != prev["close"] else 0.0
        vols = [b["volume"] for b in bars[idx + 1: idx + 11] if b["volume"]]
        avg_vol = sum(vols) / len(vols) if vols else None
        rel_vol = (cur["volume"] / avg_vol) if (avg_vol and cur["volume"]) else None
        hits.append({**u, "date": cur["date"], "prev_close": prev["close"], "open": cur["open"],
                     "high": cur["high"], "low": cur["low"], "close": cur["close"],
                     "gap_pct": round(gap, 2), "day_change_pct": round(day_chg, 2),
                     "gap_filled_pct": round(fill, 1), "volume": cur["volume"],
                     "rel_volume": round(rel_vol, 2) if rel_vol else None,
                     "tier": tier(gap)})
    hits.sort(key=lambda x: x["gap_pct"])
    return hits, checked


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default=None, help="phiên Mỹ YYYY-MM-DD, vd 2026-10-29")
    ap.add_argument("--top", type=int, default=600)
    ap.add_argument("--min-cap", type=float, default=2e9)
    ap.add_argument("--min-price", type=float, default=10.0)
    ap.add_argument("--min-gap", type=float, default=-3.0, help="ngưỡng gap % (số âm)")
    a = ap.parse_args()

    hits, checked = scan(a.date, a.top, a.min_cap, a.min_price, a.min_gap)
    scan_date = hits[0]["date"] if hits else (a.date or "latest")

    # earnings flags: ngày phiên + ngày trước đó (report sau giờ đóng cửa hôm trước -> gap hôm nay)
    earn = {}
    if hits:
        mm, dd, yy = hits[0]["date"].split("/")
        d0 = date(int(yy), int(mm), int(dd))
        for delta in (0, 1):
            for sym, e in get_earnings((d0 - timedelta(days=delta)).isoformat()).items():
                earn.setdefault(sym, e)
        for h in hits:
            if h["symbol"] in earn: h["earnings"] = earn[h["symbol"]]

    os.makedirs(os.path.join(os.path.dirname(os.path.abspath(__file__)), "reports"), exist_ok=True)
    try:
        _mm, _dd, _yy = scan_date.split("/"); file_date = f"{_yy}-{_mm}-{_dd}"
    except Exception: file_date = scan_date
    base = os.path.join(os.path.dirname(os.path.abspath(__file__)), "reports", f"gap_scan_{file_date}")
    with open(base + ".json", "w") as f: json.dump({"date": scan_date, "checked": checked, "hits": hits}, f, indent=2, ensure_ascii=False)

    lines = [f"🔻 GAP-DOWN SCAN — phiên {scan_date} (US)", f"Đã quét {checked} mã | {len(hits)} mã gap <= {a.min_gap:.0f}%", ""]
    icon = {"EXTREME": "🚨", "STRONG": "🔴", "WATCH": "🟠"}
    for h in hits:
        e = h.get("earnings")
        tag = f" | 📊 Earnings: EPS {e['eps_actual']} vs dự báo {e['eps_forecast']} (surprise {e['surprise_pct']}%)" if e and e.get("eps_actual") else ""
        lines.append(f"{icon[h['tier']]} {h['symbol']} [{h['tier']}] gap {h['gap_pct']}% | {h['prev_close']} -> open {h['open']} -> close {h['close']} ({h['day_change_pct']}%) | lấp gap {h['gap_filled_pct']}% | Vol {h['rel_volume']}x TB{tag}")
        lines.append(f"   {h['name']} — cap ${h['market_cap']/1e9:.1f}B — {h['sector']}")
    report = "\n".join(lines)
    with open(base + ".md", "w") as f: f.write(report + "\n")
    print(report)

    tok, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if tok and chat and hits:
        try:
            requests.post(f"https://api.telegram.org/bot{tok}/sendMessage",
                          json={"chat_id": chat, "text": report[:4000]}, timeout=20)
            print("[telegram] sent", file=sys.stderr)
        except Exception as ex:
            print(f"[telegram] fail: {ex}", file=sys.stderr)


if __name__ == "__main__":
    main()
