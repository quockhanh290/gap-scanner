"""Durable notification outbox with optional Jarvis delivery."""

import json
import logging
import os
from pathlib import Path
import tempfile

import requests

LOG = logging.getLogger(__name__)


def _post(cfg, message: dict) -> bool:
    try:
        response = requests.post(
            cfg.jarvis_url, json=message,
            headers={"Authorization": f"Bearer {cfg.jarvis_token or ''}"}, timeout=(3, 10),
        )
        response.raise_for_status()
    except Exception as exc:
        LOG.error("Jarvis notification failed: %s", exc)
        return False
    LOG.info("Jarvis notification delivered with HTTP status %s", response.status_code)
    return True


def _read_backlog(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    with path.open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def _write_backlog(path: Path, messages: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", dir=path.parent, prefix=f".{path.name}.",
            suffix=".tmp", delete=False,
        ) as handle:
            temporary = Path(handle.name)
            for message in messages:
                handle.write(json.dumps(message, ensure_ascii=False, sort_keys=True) + "\n")
        os.replace(temporary, path)
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()


def unsent_count(cfg) -> int:
    path = Path(cfg.home) / "outbox" / "unsent.jsonl"
    if not path.is_file():
        return 0
    with path.open(encoding="utf-8") as handle:
        return sum(1 for line in handle if line.strip())


def send(cfg, level: str, title: str, body: str, when_et, payload=None) -> bool:
    message = {"system": "gap-scanner", "level": level, "title": title,
               "body": body, "et": when_et.isoformat()}
    if payload is not None:
        message["payload"] = payload
    outbox = Path(cfg.home) / "outbox"
    outbox.mkdir(parents=True, exist_ok=True)
    with (outbox / f"{when_et.date().isoformat()}.jsonl").open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(message, ensure_ascii=False, sort_keys=True) + "\n")
    if not cfg.jarvis_url:
        return True

    backlog_path = outbox / "unsent.jsonl"
    backlog = _read_backlog(backlog_path)
    for index, pending in enumerate(backlog):
        if not _post(cfg, pending):
            _write_backlog(backlog_path, backlog[index:] + [message])
            return False

    delivered = _post(cfg, message)
    remaining = [] if delivered else [message]
    _write_backlog(backlog_path, remaining)
    return delivered
