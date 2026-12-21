# Jarvis read-more-news command

Install a dedicated SSH key with a forced wrapper command. The wrapper must reject input before invoking Python
unless the symbol matches `^[A-Z.]{1,6}$` and the level is exactly `body` or `back3d`.

```text
command="/home/gapscan/gap-scanner/.venv/bin/python -m gapscan.more_news $SSH_ORIGINAL_COMMAND",no-pty,no-port-forwarding,no-agent-forwarding,no-X11-forwarding ssh-ed25519 <JARVIS_PUBLIC_KEY>
```

The Python entry point performs the stricter binding validation `^[A-Z][A-Z.]{0,5}$`, applies Track 1 blocks
and the daily cap, and connects to IBKR read-only.
