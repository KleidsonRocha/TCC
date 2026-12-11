import json
import logging
import re
from datetime import datetime, timezone


class JsonFormatter(logging.Formatter):
    # Allow only operational dimensions, never messages, filters, products,
    # customer identifiers, URLs, credentials or arbitrary exception text.
    _safe_fields = {
        "catalog_version", "path", "latency_ms", "stage_latency_ms", "pre_search_path",
        "llm_residual", "search", "handoff", "error", "status_code", "http_status",
        "agent_status", "result_stored", "result_source", "text_length", "poll_by_trace",
        "used_tools", "missing_fields", "next_question_key", "service", "app_env",
    }
    _skip_fields = {
        "args",
        "asctime",
        "created",
        "exc_info",
        "exc_text",
        "filename",
        "funcName",
        "levelname",
        "levelno",
        "lineno",
        "module",
        "msecs",
        "message",
        "msg",
        "name",
        "pathname",
        "process",
        "processName",
        "relativeCreated",
        "stack_info",
        "thread",
        "threadName",
    }

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, object] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "message": record.msg if isinstance(record.msg, str) and re.fullmatch(r"[a-z][a-z0-9_]*", record.msg) else "external_log",
            "logger": record.name,
        }

        for key, value in record.__dict__.items():
            if key in self._safe_fields:
                payload[key] = value

        if record.exc_info:
            payload["error_type"] = record.exc_info[0].__name__

        return json.dumps(payload, ensure_ascii=True)


def configure_logging(level: str = "INFO") -> None:
    root_logger = logging.getLogger()
    root_logger.setLevel(level.upper())
    root_logger.handlers.clear()

    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    root_logger.addHandler(handler)


def get_logger(name: str = "docker-comm") -> logging.Logger:
    return logging.getLogger(name)

