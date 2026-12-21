"""Durable notification outbox with optional Jarvis delivery."""

import json
import logging
from pathlib import Path

import requests

LOG = logging.getLogger(__name__)


def send(cfg, level: str, title: str, body: str, when_et, payload=None) -> None:
    message = {"system": "gap-scanner", "level": level, "title": title,
               "body": body, "et": when_et.isoformat()}
    if payload is not None:
        message["payload"] = payload
    outbox = Path(cfg.home) / "outbox"
    outbox.mkdir(parents=True, exist_ok=True)
    with (outbox / f"{when_et.date().isoformat()}.jsonl").open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(message, ensure_ascii=False, sort_keys=True) + "\n")
    if cfg.jarvis_url:
        try:
            response = requests.post(
                cfg.jarvis_url, json=message,
                headers={"Authorization": f"Bearer {cfg.jarvis_token or ''}"}, timeout=10,
            )
            response.raise_for_status()
        except Exception as exc:
            LOG.error("Jarvis notification failed: %s", exc)
