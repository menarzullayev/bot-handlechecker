"""Entry-point wrapper: structured logs for every command-line tool (0008.22)."""

import functools
from collections.abc import Callable
from typing import Any

from handlechecker.infrastructure.observability.logging_setup import configure_logging


def cli[F: Callable[..., Any]](fn: F) -> F:
    @functools.wraps(fn)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        configure_logging()
        return fn(*args, **kwargs)

    return wrapper  # type: ignore[return-value]  # functools.wraps keeps the signature
