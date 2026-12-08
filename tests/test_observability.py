"""Observability for the tools: JSON logs, the CLI wrapper, and the watch liveness (0008.22)."""

import io
import json
import logging
import urllib.error
import urllib.request

import pytest

from handlechecker.infrastructure.observability import health
from handlechecker.infrastructure.observability.cli import cli
from handlechecker.infrastructure.observability.logging_setup import configure_logging


def test_stdlib_log_is_one_json_line() -> None:
    stream = io.StringIO()
    configure_logging(stream=stream)

    logging.getLogger("handlechecker.test").warning("probe-check")

    record = json.loads(stream.getvalue().strip().splitlines()[-1])
    assert record["event"] == "probe-check"
    assert record["level"] == "warning"


def test_cli_wrapper_keeps_the_signature_and_result() -> None:
    @cli
    def add(a: int, b: int) -> int:
        return a + b

    assert add(2, 3) == 5
    assert add.__name__ == "add"


def test_watch_health_answers_liveness_only() -> None:
    server = health.start_health(port=0)
    port = server.server_address[1]
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=5) as r:
            assert r.status == 200
            assert json.loads(r.read()) == {"status": "ok"}
        with pytest.raises(urllib.error.HTTPError) as missing:
            urllib.request.urlopen(f"http://127.0.0.1:{port}/ready", timeout=5)
        assert missing.value.code == 404
    finally:
        server.shutdown()
        server.server_close()


def test_health_port_defaults_and_reads_the_env() -> None:
    assert health.port_from_env({}) == health.DEFAULT_PORT
    assert health.port_from_env({"HC_WATCH_HEALTH_PORT": "9090"}) == 9090
