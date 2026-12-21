"""Probe: how deep does IBKR historical data really go for AMZN?
1-min bars (extended hours) stepped back in time + daily bars max depth."""
import asyncio
from ib_async import IB, Stock

async def probe(ib, c, end, label):
    try:
        bars = await ib.reqHistoricalDataAsync(
            c, endDateTime=end, durationStr="1 D", barSizeSetting="1 min",
            whatToShow="TRADES", useRTH=False)
        if bars:
            print(f"{label}: {len(bars)} nen 1-phut | dau {bars[0].date} | cuoi {bars[-1].date}")
        else:
            print(f"{label}: 0 nen")
    except Exception as e:
        print(f"{label}: LOI {str(e)[:110]}")
    await asyncio.sleep(3)

async def main():
    ib = IB()
    await ib.connectAsync("127.0.0.1", 14002, clientId=555, readonly=True, timeout=25)
    amzn = Stock("AMZN", "SMART", "USD")
    await ib.qualifyContractsAsync(amzn)
    await probe(ib, amzn, "", "hom nay 30/10/2026      ")
    await probe(ib, amzn, "20260803 23:59:59 US/Eastern", "lui ~3 thang (03/08/2026) ")
    await probe(ib, amzn, "20260102 23:59:59 US/Eastern", "lui ~10 thang (02/01/2026)")
    await probe(ib, amzn, "20251031 23:59:59 US/Eastern", "lui dung 1 nam (31/10/2025)")
    await probe(ib, amzn, "20241031 23:59:59 US/Eastern", "lui 2 nam (31/10/2024)   ")
    bars = await ib.reqHistoricalDataAsync(
        amzn, endDateTime="", durationStr="15 Y", barSizeSetting="1 day",
        whatToShow="TRADES", useRTH=True)
    print(f"nen NGAY 15Y: {len(bars)} nen | som nhat {bars[0].date} | moi nhat {bars[-1].date}")
    ib.disconnect()

if __name__ == "__main__":
    asyncio.run(main())
