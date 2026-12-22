"""Universe file parsing."""

from pathlib import Path


def load_universe(path: str | Path) -> list[str]:
    symbols: list[str] = []
    seen: set[str] = set()
    for raw in Path(path).read_text(encoding="utf-8").splitlines():
        symbol = raw.strip().upper()
        if not symbol or symbol.startswith("#") or symbol == "SPY" or symbol in seen:
            continue
        seen.add(symbol)
        symbols.append(symbol)
    if len(symbols) < 100:
        raise ValueError(f"universe must contain at least 100 symbols, got {len(symbols)}")
    return symbols
