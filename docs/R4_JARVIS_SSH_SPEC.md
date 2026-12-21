# Round 4: Jarvis → scanner over SSH (two keys, forced command)

Jarvis (jarvis-vps, tailnet) reaches user `gapscan` on raits-vps with two dedicated ed25519 keys.
Each key is pinned in `~gapscan/.ssh/authorized_keys` to one forced command with `restrict`:

```text
command="cd /home/gapscan/gap-scanner && exec .venv/bin/python -m gapscan.jarvis_ssh read",restrict ssh-ed25519 AAAA... jarvis-gapscan-read
command="cd /home/gapscan/gap-scanner && exec .venv/bin/python -m gapscan.jarvis_ssh write",restrict ssh-ed25519 AAAA... jarvis-gapscan-write
```

The command Jarvis types arrives in `SSH_ORIGINAL_COMMAND`. It is never handed to a shell.

## Module `gapscan/jarvis_ssh.py`

```python
def dispatch(role: str, command: str, stdin_bytes: bytes, cfg, news_fn=None, now_et=None) -> tuple[int, dict]
def main() -> None
```

- `news_fn` defaults to `more_news.run_more_news` (signature `(cfg, symbol, level)`); `now_et` defaults to
  now in America/New_York.
- Parse `command` with `str.split()` only (no shlex, no shell).
- Exit codes:
  - `0` when the result status is `ok`.
  - `2` for `invalid` / `forbidden`.
  - `1` for anything else (`blocked`, `capped`, `error`).

### Commands

| Command | Roles | Input | Result |
|---|---|---|---|
| `ping` | read, write | none | `{"status":"ok","role":role,"et":iso}` |
| `news SYMBOL LEVEL` | read only | none | whatever `news_fn` returns, unchanged |
| `reason` | write only | JSON on stdin | see below |
| `picks` | write only | JSON on stdin | see below |

General rules:
- Unknown role → `invalid`.
- Unknown command, wrong number of tokens, or empty command → `invalid`.
- A known command from the wrong role → `forbidden`. Nothing is called and nothing is written.

`news` before calling `news_fn`:
- `SYMBOL` must match `^[A-Z][A-Z.]{0,5}$`.
- `LEVEL` must be `body` or `back3d`.
- Otherwise the result is `invalid` and `news_fn` is not called.

Stdin:
- Only `reason` and `picks` read stdin.
- More than 65536 bytes, invalid UTF-8, or invalid JSON → `invalid`.

### reason

Input is one object or a list of 1–20 objects. Each object must:
- Pass `reasons.validate`.
- Have an `id` that matches `^\d{4}-\d{2}-\d{2}-[A-Z][A-Z.]{0,5}$`, where the date part is a real calendar date.

The batch is all or nothing:
- If any object fails, the result is `{"status":"invalid","errors":[{"index":i,"error":msg},...]}` and nothing is written.
- Otherwise each object, plus `"received_et": now_et.isoformat()`, is written atomically to
  `<home>/inbox/reasons/<id>.json`: write a temp file in the same directory, then `os.replace`.
  A later write for the same id replaces the earlier one.
- The result is `{"status":"ok","written":[ids in input order]}`.

### picks

Input is `{"fills":[...]}` with 1–50 fills, from Questrade activities. Each fill has these fields:

| Field | Rule |
|---|---|
| `date` | ISO calendar date |
| `symbol` | matches the symbol regex |
| `side` | `Buy` or `Sell`, case-insensitive; stored as `Buy` / `Sell` |
| `qty` | number > 0 |
| `price` | number > 0 |
| `fee` | optional, number ≥ 0 |

Booleans are not numbers. The batch is all or nothing, with the same error shape as `reason`.

On success, the fills are grouped by date. For each date, the scanner merges them into
`<home>/inbox/picks/<date>.json`:

```json
{"date": "2026-12-21", "ids": ["2026-12-21-TECK"], "fills": [ ...normalised fills... ]}
```

- `ids` is the sorted union, with the existing file, of `<date>-<symbol>` for every **Buy** fill.
- `fills` is the existing list plus the new fills. A fill equal to one already stored is not added again.
- The write is atomic.
- The result is `{"status":"ok","dates":[sorted dates]}`.

`paper_open.settle_from_disk` already reads `ids` from every picks file. It is unchanged in this round.

### main()

- `role = sys.argv[1]`, and `command = os.environ.get("SSH_ORIGINAL_COMMAND", "")`.
- Stdin is read only for `reason` / `picks`, at most 65537 bytes.
- Print exactly one line, `json.dumps(result, sort_keys=True)`, then `sys.exit(code)`.
- A missing role argument → `invalid`, exit 2.

### Must not

- Use subprocess, `os.system`, `shell=True`, `eval`, or `exec(`.
- Import anything from RAITS, or reference `/home/raits`.
- Call `placeOrder` or `reqHistoricalData`.
- Write outside `<home>/inbox/reasons` and `<home>/inbox/picks`.

## Deploy

`deploy/jarvis_ssh.md` holds the two authorized_keys lines above, with the real public keys.
It replaces `deploy/jarvis_more_news.md`.
