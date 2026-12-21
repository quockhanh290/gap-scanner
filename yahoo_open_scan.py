#!/usr/bin/env python3
"""Gap-Down Open Scan — BẢN TẠM bằng Yahoo Finance (một đêm duy nhất).

Khanh quyết tối 18/12/2026: dùng tạm Yahoo cho lượt quét mở cửa 21:55 vì
IBKR tunnel chết + Nasdaq bị chặn + Alpaca chưa đăng ký xong.

Khác với ib_open_scan.py (IBKR):
- Nguồn: Yahoo v8 chart (không cần key/crumb), delayed ~15 phút.
- Universe: 593 mã lấy từ tên file trong data_cache_2025_2026/ (danh sách
  top-600 theo cap lần Nasdaq pull gần nhất) — KHÔNG sàng lại cap tối nay,
  vì Nasdaq screener bị chặn. Lọc giá prev_close >= $10 như bản IBKR.
- Không có cờ earnings (Nasdaq calendar bị chặn) — báo cáo ghi rõ.
- Không đụng file trạng thái/báo cáo của bản IBKR: ghi
  reports/gap_scan_<date>_open_yahoo.md + .json và
  reports/.last_open_scan_yahoo.txt riêng.

Mỗi mã chỉ cần 1 call range=5d&interval=1d: bar cuối = phiên hôm nay
(open chốt + last tạm + volume lũy kế), bar kế cuối -> prev close.
Chỉ các mã HIT mới gọi thêm range=15d để tính volume TB10.

Chạy: python3 yahoo_open_scan.py [--test AAPL,MSFT] [--top 600]
In "DUPLICATE <date>" nếu phiên đã báo (file trạng thái riêng).
"""
import argparse, json, os, sys, time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
import requests

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CACHE_DIR = os.path.join(BASE_DIR, "data_cache_2025_2026")
REPORTS = os.path.join(BASE_DIR, "reports")
STATE = os.path.join(REPORTS, ".last_open_scan_yahoo.txt")
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
     "Accept": "application/json"}
ET = ZoneInfo("America/New_York")


def tier_down(gap):
    if gap <= -8:
        return "EXTREME"
    if gap <= -5:
        return "STRONG"
    return "WATCH"


def tier_up(gap):
    if gap >= 8:
        return "EXTREME"
    if gap >= 5:
        return "STRONG"
    return "WATCH"


def fetch_chart(sym, rng="5d", tries=3):
    url = (f"https://query2.finance.yahoo.com/v8/finance/chart/{sym}"
           f"?range={rng}&interval=1d")
    for i in range(tries):
        try:
            r = requests.get(url, timeout=20, headers=H)
            if r.status_code == 200:
                d = r.json()
                res = (d.get("chart") or {}).get("result")
                if res:
                    return res[0]
            elif r.status_code == 429:
                time.sleep(5 * (i + 1))
                continue
            else:
                time.sleep(1.0 * (i + 1))
        except Exception:
            time.sleep(1.0 * (i + 1))
    return None


def parse_bars(res):
    """Trả (session_date_et, open_today, prev_close, last, volume, long_name)
    hoặc None nếu thiếu bar hôm nay."""
    if not res:
        return None
    ts = res.get("timestamp") or []
    q = (res.get("indicators") or {}).get("quote") or [{}]
    q = q[0]
    opens, closes, vols = q.get("open") or [], q.get("close") or [], q.get("volume") or []
    if len(ts) < 2 or len(opens) < 2:
        return None
    last_date = datetime.fromtimestamp(ts[-1], tz=ET).date()
    o, c, v = opens[-1], closes[-1], vols[-1]
    pc = closes[-2]
    meta = res.get("meta") or {}
    if o is None or c is None or pc is None:
        return None
    if meta.get("chartPreviousClose") and abs(pc - meta["chartPreviousClose"]) > 0.01 * max(pc, 1):
        # bar kế cuối lệch bất thường so với chartPreviousClose -> tin bar
        pass
    return {"date": last_date.isoformat(), "open": o, "prev_close": pc,
            "last": c, "volume": v,
            "name": meta.get("longName") or meta.get("shortName") or ""}


def avg_vol_10(sym):
    res = fetch_chart(sym, rng="15d")
    if not res:
        return None
    q = (res.get("indicators") or {}).get("quote") or [{}]
    vols = [v for v in (q[0].get("volume") or []) if v]
    if len(vols) < 2:
        return None
    prior = vols[:-1][-10:]  # 10 phiên trước phiên hôm nay
    return sum(prior) / len(prior) if prior else None


def fetch_one(sym):
    p = parse_bars(fetch_chart(sym))
    if not p:
        return sym, None
    return sym, p


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--test", default="", help="chỉ quét các mã này, cách nhau bằng dấu phẩy (dry-run)")
    ap.add_argument("--top", type=int, default=600)
    ap.add_argument("--min-price", type=float, default=10.0)
    ap.add_argument("--min-gap", type=float, default=-3.0)
    ap.add_argument("--min-gap-up", type=float, default=3.0)
    a = ap.parse_args()

    today_et = datetime.now(ET).date().isoformat()
    if a.test:
        syms = [s.strip().upper() for s in a.test.split(",") if s.strip()]
    else:
        syms = sorted(fn[:-5] for fn in os.listdir(CACHE_DIR) if fn.endswith(".json"))
        syms = [s for s in syms if s and all(c not in s for c in "^/~")]
        syms = syms[:a.top]
    print(f"Universe: {len(syms)} ma (tu cache, khong sang lai cap) | phien ET hom nay: {today_et}",
          file=sys.stderr, flush=True)

    with ThreadPoolExecutor(max_workers=8) as ex:
        got = dict(ex.map(fetch_one, syms))
    ok = {s: p for s, p in got.items() if p}
    print(f"Lay duoc du lieu: {len(ok)}/{len(syms)}", file=sys.stderr, flush=True)

    # phiên = ngày ET của bar cuối phổ biến nhất (phải là hôm nay, trừ khi test)
    dates = {}
    for p in ok.values():
        dates[p["date"]] = dates.get(p["date"], 0) + 1
    session_date = max(dates, key=dates.get) if dates else today_et
    print(f"Phien (bar cuoi pho bien nhat): {session_date} ({dates.get(session_date, 0)} ma)",
          file=sys.stderr, flush=True)
    if not a.test and session_date != today_et:
        print(f"ERROR: bar moi nhat la {session_date}, khong phai phien hom nay {today_et} — "
              f"Yahoo chua co nen hom nay, DUNG LAI, khong bao cao so cu.",
              file=sys.stderr, flush=True)
        sys.exit(2)
    if not a.test and os.path.exists(STATE) and open(STATE).read().strip() == session_date:
        print(f"DUPLICATE {session_date}")
        return

    hits, up_hits, checked = [], [], 0
    for sym, p in ok.items():
        if p["date"] != session_date:
            continue
        o, pc, last = p["open"], p["prev_close"], p["last"]
        if pc < a.min_price:
            continue
        checked += 1
        gap = (o / pc - 1) * 100
        if gap <= a.min_gap:
            target, tier = hits, tier_down(gap)
        elif gap >= a.min_gap_up:
            target, tier = up_hits, tier_up(gap)
        else:
            continue
        fill = ((last - o) / abs(o - pc) * 100) if o != pc else 0.0
        target.append({"symbol": sym, "name": p["name"], "date": session_date,
                       "prev_close": round(pc, 2), "open": round(o, 2),
                       "close": round(last, 2), "gap_pct": round(gap, 2),
                       "day_change_pct": round((last / pc - 1) * 100, 2),
                       "gap_filled_pct": round(fill, 1),
                       "volume": p["volume"], "rel_volume": None, "tier": tier,
                       "source": "yahoo_delayed"})
    hits.sort(key=lambda x: x["gap_pct"])
    up_hits.sort(key=lambda x: -x["gap_pct"])

    all_hits = hits + up_hits
    if all_hits:
        with ThreadPoolExecutor(max_workers=6) as ex:
            avs = list(ex.map(avg_vol_10, [h["symbol"] for h in all_hits]))
        for h, av in zip(all_hits, avs):
            h["avg_vol_10"] = round(av, 1) if av else None
            if av and h.get("volume"):
                h["rel_volume"] = round(h["volume"] / av, 2)

    os.makedirs(REPORTS, exist_ok=True)
    base = os.path.join(REPORTS, f"gap_scan_{session_date}_open_yahoo")
    with open(base + ".json", "w") as f:
        json.dump({"date": session_date, "checked": checked, "hits": hits,
                   "up_hits": up_hits, "source": "yahoo_delayed",
                   "universe": "cache_593_khong_sang_lai_cap",
                   "earnings": "khong_co_du_lieu"},
                  f, indent=2, ensure_ascii=False)
    icon = {"EXTREME": "🚨", "STRONG": "🔴", "WATCH": "🟠"}
    n = {t: sum(1 for h in hits if h["tier"] == t) for t in icon}
    lines = [f"🔻 GAP-DOWN SAU MỞ CỬA — phiên {session_date} (Yahoo Finance, delayed ~15 phút; gap tại open là số chốt, giá gần nhất + volume là tạm tính)",
             f"Đã quét {checked} mã | {len(hits)} mã gap <= {a.min_gap:.0f}% — 🚨 EXTREME {n['EXTREME']} · 🔴 STRONG {n['STRONG']} · 🟠 WATCH {n['WATCH']}",
             f"   Nguồn tạm một đêm: universe 593 mã từ cache (không sàng lại cap, không có cờ earnings).",
             ""]
    for h in hits:
        if h["tier"] == "WATCH":
            continue
        rv = f"{h['rel_volume']}x" if h.get("rel_volume") else "n/a"
        lines.append(f"{icon[h['tier']]} {h['symbol']} [{h['tier']}] gap {h['gap_pct']}% | {h['prev_close']} -> open {h['open']} -> last {h['close']} ({h['day_change_pct']}%) | lấp gap tạm {h['gap_filled_pct']}% | Vol {rv} TB10 (luỹ kế tới hiện tại)")
        if h.get("name"):
            lines.append(f"   {h['name']}")
    watch = [h for h in hits if h["tier"] == "WATCH"]
    if watch:
        lines.append("")
        lines.append(f"🟠 WATCH ({len(watch)} mã, 8 mã gap mạnh nhất):")
        for h in watch[:8]:
            lines.append(f"🟠 {h['symbol']} gap {h['gap_pct']}% | {h['prev_close']} -> open {h['open']} -> last {h['close']} ({h['day_change_pct']}%)")
    nu = {t: sum(1 for h in up_hits if h["tier"] == t) for t in icon}
    lines.append("")
    lines.append(f"🟢 GAP-UP SAU MỞ CỬA — ứng viên G0b (phiên {session_date}): {len(up_hits)} mã gap >= +{a.min_gap_up:.0f}% — 🚨 EXTREME {nu['EXTREME']} · 🔴 STRONG {nu['STRONG']} · 🟠 WATCH {nu['WATCH']}")
    lines.append("   Chỉ để theo dõi trong phiên: G0b vào tại giá ĐÓNG CỬA (đóng cửa >= $10), phiếu chính thức ở báo cáo đóng cửa 05:30 — không phải lệnh vào tại mở cửa.")
    for h in up_hits:
        if h["tier"] == "WATCH":
            continue
        rv = f"{h['rel_volume']}x" if h.get("rel_volume") else "n/a"
        lines.append(f"{icon[h['tier']]} {h['symbol']} [{h['tier']}] gap +{h['gap_pct']}% | {h['prev_close']} -> open {h['open']} -> last {h['close']} ({h['day_change_pct']}%) | Vol {rv} TB10 (luỹ kế tới hiện tại)")
        if h.get("name"):
            lines.append(f"   {h['name']}")
    uwatch = [h for h in up_hits if h["tier"] == "WATCH"]
    if uwatch:
        lines.append(f"🟠 WATCH-UP ({len(uwatch)} mã, 8 mã gap mạnh nhất):")
        for h in uwatch[:8]:
            lines.append(f"🟠 {h['symbol']} gap +{h['gap_pct']}% | {h['prev_close']} -> open {h['open']} -> last {h['close']} ({h['day_change_pct']}%)")
    report = "\n".join(lines)
    with open(base + ".md", "w") as f:
        f.write(report + "\n")
    if not a.test:
        with open(STATE, "w") as f:
            f.write(session_date)
    print(report)


if __name__ == "__main__":
    main()
