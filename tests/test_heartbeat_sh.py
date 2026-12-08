"""Shell heartbeat: no request without HC_PING_KEY; URLs carry the slug and end with ?create=1."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

LIB = Path(__file__).resolve().parents[1] / "scripts" / "monitors" / "lib" / "heartbeat.sh"
BASH = shutil.which("bash")
pytestmark = pytest.mark.skipif(BASH is None, reason="bash is required")

FAKE_CURL = (
    "#!/usr/bin/env bash\n"
    'for a in "$@"; do case "$a" in https://*) echo "$a" >> "$CURL_LOG";; esac; done\n'
)


def _run(tmp_path: Path, command: str, key: str | None) -> list[str]:
    """Run command with a fake curl on PATH; return the URLs it was called with."""
    log = tmp_path / "urls.txt"
    fake = tmp_path / "curl"
    fake.write_text(FAKE_CURL, encoding="utf-8")
    fake.chmod(0o755)
    env = {**os.environ, "PATH": f"{tmp_path}{os.pathsep}{os.environ['PATH']}"}
    env.pop("HC_PING_KEY", None)
    env["CURL_LOG"] = str(log)
    if key is not None:
        env["HC_PING_KEY"] = key
    script = f'source "{LIB}"; {command}'
    # S603: fixed bash binary and a test-owned script string, not user input.
    subprocess.run([str(BASH), "-c", script], check=True, env=env)  # noqa: S603
    return log.read_text(encoding="utf-8").split() if log.exists() else []


def test_no_request_without_key(tmp_path: Path) -> None:
    assert _run(tmp_path, 'hc_ping chinese-fragment-monitor ""', None) == []


@pytest.mark.parametrize("suffix", ["", "/start", "/fail"])
def test_every_ping_names_the_slug_and_ends_with_create(tmp_path: Path, suffix: str) -> None:
    urls = _run(tmp_path, f'hc_ping ismlarcom-watchdog "{suffix}"', "KEY")
    expected = f"https://hc-ping.com/KEY/bot-handlechecker-ismlarcom-watchdog{suffix}?create=1"
    assert urls == [expected]
