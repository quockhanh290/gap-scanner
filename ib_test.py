"""One-shot IBKR connectivity + data proof for the gap scanner.
Connects READ-ONLY with the reserved clientId 555 through the local forwarder.
"""
import asyncio
from ib_async import IB, Stock

CLIENT_ID = 555

async def main():
    ib = IB()
    await ib.connectAsync("127.0.0.1", 14002, clientId=CLIENT_ID, readonly=True, timeout=25)
    print("connected:", ib.isConnected())
    print("server time:", await ib.reqCurrentTimeAsync())
    print("accounts:", ib.managedAccounts())
    syms = ["GOOGL", "AMZN", "MRVL"]
    contracts = [Stock(s, "SMART", "USD") for s in syms]
    await ib.qualifyContractsAsync(*contracts)
    tickers = await ib.reqTickersAsync(*contracts)
    for t in tickers:
        print(f"{t.contract.symbol}: last={t.last} bid={t.bid} ask={t.ask} close={t.close} volume={t.volume}")
    bars = await ib.reqHistoricalDataAsync(
        contracts[1], endDateTime="", durationStr="2 D",
        barSizeSetting="1 day", whatToShow="TRADES", useRTH=False)
    for b in bars:
        print("AMZN bar:", b.date, "O", b.open, "H", b.high, "L", b.low, "C", b.close, "V", b.volume)
    ib.disconnect()
    print("disconnected OK")

if __name__ == "__main__":
    asyncio.run(main())
