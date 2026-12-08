"""Shell heartbeat: off without HC_PING_KEY; every URL names the check slug and ends with ?create=1."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

LIB = Path(__file__).resolve().parents[1] / "scripts" / "monitors" / "lib" / "heartbeat.sh"
BASH = shutil.which("bash")
pytestmark = pytest.mark.skipif(BASH is None, reason="bash is required")


def _run(tmp_path: Path, command: str, key: str | None) -> list[str]:
    """Run command with a fake curl on PATH; return the URLs it was called with."""
    log = tmp_path / "urls.txt"
    fake = tmp_path / "curl"
    fake.write_text(f'#!/usr/bin/env bash\nfor a in "$@"; do case "$a" in https://*) echo "$a" >> "{log}";; esac; done\n', encoding="utf-8")
    fake.chmod(0o755)
    env = {**os.environ, "PATH": f"{tmp_path}{os.pathsep}{os.environ['PATH']}"}
    env.pop("HC_PING_KEY", None)
    if key is not None:
        env["HC_PING_KEY"] = key
    subprocess.run([BASH, "-c", f'source "{LIB}"; {command}'], check=True, env=env)
    return log.read_text(encoding="utf-8").split() if log.exists() else []


def test_no_request_without_key(tmp_path: Path) -> None:
    assert _run(tmp_path, 'hc_ping chinese-fragment-monitor ""', None) == []


@pytest.mark.parametrize("suffix", ["", "/start", "/fail"])
def test_every_ping_names_the_slug_and_ends_with_create(tmp_path: Path, suffix: str) -> None:
    urls = _run(tmp_path, f'hc_ping ismlarcom-watchdog "{suffix}"', "KEY")
    assert urls == [f"https://hc-ping.com/KEY/bot-handlechecker-ismlarcom-watchdog{suffix}?create=1"]
