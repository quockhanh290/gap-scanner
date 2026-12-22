"""Configuration loading for the gap scanner."""

from dataclasses import dataclass
import os
from pathlib import Path
from typing import Mapping


@dataclass(frozen=True)
class Config:
    ib_host: str = "127.0.0.1"
    ib_port: int = 4002
    ib_client_id: int = 556
    home: Path = Path(__file__).resolve().parents[1]
    jarvis_url: str | None = None
    jarvis_token: str | None = None
    account_usd: float = 50000.0
    alloc: float = 0.15
    stop_frac: float = 0.10
    more_news_client_id: int = 558
    sec_contact: str | None = None


def _dotenv(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip()
        if value[:1] == value[-1:] and value[:1] in {'"', "'"}:
            value = value[1:-1]
        values[key] = value
    return values


def load_config(env: Mapping[str, str] = os.environ) -> Config:
    """Load defaults, then ``<home>/.env``, then the supplied environment."""
    repo_root = Path(__file__).resolve().parents[1]
    home = Path(env.get("GAPSCAN_HOME", repo_root)).expanduser().resolve()
    values = _dotenv(home / ".env")
    values.update(env)
    # GAPSCAN_HOME from .env is intentionally supported when the caller did not
    # set it. Re-read that directory's dotenv once if it changes the home.
    configured_home = Path(values.get("GAPSCAN_HOME", home)).expanduser().resolve()
    if configured_home != home and "GAPSCAN_HOME" not in env:
        values = {**_dotenv(configured_home / ".env"), **values}
    return Config(
        ib_host=values.get("IB_HOST", "127.0.0.1"),
        ib_port=int(values.get("IB_PORT", "4002")),
        ib_client_id=int(values.get("IB_CLIENT_ID", "556")),
        home=configured_home,
        jarvis_url=values.get("JARVIS_URL") or None,
        jarvis_token=values.get("JARVIS_TOKEN") or None,
        account_usd=float(values.get("ACCOUNT_USD", "50000.0")),
        alloc=float(values.get("ALLOC", "0.15")),
        stop_frac=float(values.get("STOP_FRAC", "0.10")),
        more_news_client_id=int(values.get("MORE_NEWS_CLIENT_ID", "558")),
        sec_contact=values.get("SEC_CONTACT") or None,
    )
