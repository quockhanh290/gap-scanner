"""A real process: a caught run error must exit non-zero AND leave ERROR lines on stderr (the systemd journal).

The VPS-wide watcher reads journals only; it cannot read files under the scanner's home.
"""
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

SCRIPT = textwrap.dedent("""
    import sys
    from pathlib import Path
    from gapscan import close_run, notify
    from gapscan.config import Config

    home, post_ok = Path(sys.argv[1]), sys.argv[2] == "ok"

    class Response:
        status_code = 200
        def raise_for_status(self):
            pass

    def post(*a, **k):
        if post_ok:
            return Response()
        raise ConnectionError("jarvis down")

    def broken(cfg, now_et):
        raise KeyError("SPY")

    notify.requests.post = post
    close_run._run_close = broken
    close_run.load_config = lambda: Config(home=home, jarvis_url="http://jarvis.test/gap/ingest",
                                           jarvis_token="SECRET-TOKEN-123")
    close_run.main()
""")


def run(tmp_path, post):
    script = tmp_path / "drive.py"
    script.write_text(SCRIPT, encoding="utf-8")
    return subprocess.run([sys.executable, str(script), str(tmp_path), post], cwd=ROOT,
                          capture_output=True, text=True, timeout=60,
                          env={**__import__("os").environ, "PYTHONPATH": str(ROOT)})


def test_a_caught_close_error_exits_one_and_logs_the_error_even_when_jarvis_got_it(tmp_path):
    proc = run(tmp_path, "ok")
    assert proc.returncode == 1, proc.stderr
    error_lines = [x for x in proc.stderr.splitlines() if "ERROR" in x]
    assert error_lines, proc.stderr
    assert any("SPY" in x for x in error_lines), proc.stderr
    assert "SECRET-TOKEN-123" not in proc.stderr + proc.stdout


def test_an_undelivered_error_report_says_jarvis_notification_failed_on_stderr(tmp_path):
    proc = run(tmp_path, "down")
    assert proc.returncode == 1, proc.stderr
    assert "Jarvis notification failed" in proc.stderr
    assert "SECRET-TOKEN-123" not in proc.stderr + proc.stdout
