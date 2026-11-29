"""Structured logging and execution tracing utilities."""

from __future__ import annotations

import json
import logging
import os
import time
from contextlib import contextmanager
from contextvars import ContextVar, Token
from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any, Iterator

session_id_ctx: ContextVar[str] = ContextVar("session_id", default="-")

_LOGGING_CONFIGURED = False


def set_session_id(session_id: str) -> Token[str]:
    """Bind a session ID to the current execution context."""
    return session_id_ctx.set(session_id)


def reset_session_id(token: Token[str]) -> None:
    """Restore the previous session ID in the current execution context."""
    session_id_ctx.reset(token)


def get_session_id() -> str:
    """Return the active session ID for the current execution context."""
    return session_id_ctx.get()


class StructuredFormatter(logging.Formatter):
    """Formats log records as single-line structured text with JSON metadata."""

    def format(self, record: logging.LogRecord) -> str:
        timestamp = datetime.fromtimestamp(record.created, tz=timezone.utc).strftime(
            "%Y-%m-%dT%H:%M:%SZ"
        )
        session_id = getattr(record, "session_id", None) or get_session_id()
        base = (
            f"{timestamp} | {record.levelname:<8} | {record.name} | "
            f"session={session_id} | {record.getMessage()}"
        )
        extra_data = getattr(record, "extra_data", None)
        if extra_data:
            try:
                serialized = json.dumps(extra_data, default=str)
                base = f"{base} | data={serialized}"
            except TypeError:
                base = f"{base} | data={extra_data!r}"
        if record.exc_info:
            base = f"{base}\n{self.formatException(record.exc_info)}"
        return base


def setup_logging(
    log_level: str | None = None,
    log_file: str | None = None,
    force: bool = False,
) -> logging.Logger:
    """Configure application-wide console and rotating file logging."""
    global _LOGGING_CONFIGURED
    root_logger = logging.getLogger("event_agent")

    if _LOGGING_CONFIGURED and not force:
        return root_logger

    level_name = (log_level or os.getenv("LOG_LEVEL", "INFO")).upper()
    level = getattr(logging, level_name, logging.INFO)
    file_path = log_file if log_file is not None else os.getenv("LOG_FILE", "logs/agent.log")

    root_logger.setLevel(level)
    root_logger.propagate = False

    if force:
        for handler in list(root_logger.handlers):
            root_logger.removeHandler(handler)
            handler.close()

    if not root_logger.handlers:
        formatter = StructuredFormatter()

        stream_handler = logging.StreamHandler()
        stream_handler.setLevel(level)
        stream_handler.setFormatter(formatter)
        root_logger.addHandler(stream_handler)

        if file_path:
            target = Path(file_path)
            target.parent.mkdir(parents=True, exist_ok=True)
            file_handler = RotatingFileHandler(
                target,
                maxBytes=5 * 1024 * 1024,
                backupCount=3,
                encoding="utf-8",
            )
            file_handler.setLevel(level)
            file_handler.setFormatter(formatter)
            root_logger.addHandler(file_handler)

    _LOGGING_CONFIGURED = True
    return root_logger


def get_logger(name: str) -> logging.Logger:
    """Return a child logger under the application namespace."""
    setup_logging()
    normalized = name if name.startswith("event_agent.") else f"event_agent.{name}"
    return logging.getLogger(normalized)


@contextmanager
def log_execution(
    logger: logging.Logger,
    action: str,
    **metadata: Any,
) -> Iterator[dict[str, Any]]:
    """Log start, duration, and errors for an operational step."""
    start = time.perf_counter()
    trace: dict[str, Any] = {
        "action": action,
        "status": "started",
        "metadata": metadata,
    }
    logger.info("Starting %s", action, extra={"extra_data": metadata or None})
    try:
        yield trace
    except Exception as exc:
        duration_ms = round((time.perf_counter() - start) * 1000, 2)
        trace["status"] = "error"
        trace["duration_ms"] = duration_ms
        trace["error"] = str(exc)
        logger.exception(
            "Failed %s after %.2fms: %s",
            action,
            duration_ms,
            exc,
            extra={"extra_data": {**metadata, "duration_ms": duration_ms}},
        )
        raise
    else:
        duration_ms = round((time.perf_counter() - start) * 1000, 2)
        trace["status"] = "completed"
        trace["duration_ms"] = duration_ms
        logger.info(
            "Completed %s in %.2fms",
            action,
            duration_ms,
            extra={"extra_data": {**metadata, "duration_ms": duration_ms}},
        )
