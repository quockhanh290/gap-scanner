# Jarvis SSH access (user gapscan on raits-vps)

Jarvis connects with two dedicated keys. Each key may only run `gapscan.jarvis_ssh` in its own role.
The `restrict` option means no pty, no port, agent or X11 forwarding, and no user rc.
Append these two lines to `/home/gapscan/.ssh/authorized_keys`; that file is mode 600 and owned by gapscan.

```text
command="cd /home/gapscan/gap-scanner && exec .venv/bin/python -m gapscan.jarvis_ssh read",restrict ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIMXAYUJwcT559DBQ1FZRX5y5S1r3T68GoYYl261Cm5BI jarvis-gapscan-read
command="cd /home/gapscan/gap-scanner && exec .venv/bin/python -m gapscan.jarvis_ssh write",restrict ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAICyLwqtRtmtQvmz5QOw6cdOrDGDfq18JTwcWr9MbmQfg jarvis-gapscan-write
```

To revoke Jarvis, delete the line for that key. Nothing else depends on it.

What each key can do is in `docs/R4_JARVIS_SSH_SPEC.md`. The guide for Jarvis is in `docs/JARVIS_GUIDE_VI.md`.
