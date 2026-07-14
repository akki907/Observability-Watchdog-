"""Synthetic log generator with deliberate error-spike windows."""

import json
import os
import random
import uuid
from datetime import datetime, timedelta
from typing import Literal

SERVICES = ["auth-service", "payment-api", "order-service", "inventory-api", "gateway"]
LEVELS_NORMAL = ["INFO", "DEBUG", "WARN"]
ERROR_MESSAGES = [
    "Connection timeout to downstream service",
    "Database query failed: deadlock detected",
    "HTTP 500 Internal Server Error",
    "NullPointerException in handler",
    "Rate limit exceeded for client",
    "Circuit breaker open for payment-api",
]
INFO_MESSAGES = [
    "Request processed successfully",
    "Cache hit for user profile",
    "Health check passed",
    "Background job completed",
    "Session validated",
]


def _is_spike_window(minute_offset: int) -> bool:
    """Return True during baked-in error spike windows."""
    return minute_offset in {15, 16, 45, 46}


def generate_log_line(
    timestamp: datetime,
    *,
    force_error: bool = False,
    service: str | None = None,
) -> str:
    """Generate a single synthetic log line."""
    minute_offset = timestamp.minute
    in_spike = _is_spike_window(minute_offset)
    error_probability = 0.35 if in_spike or force_error else 0.03

    chosen_service = service or random.choice(SERVICES)
    is_error = force_error or random.random() < error_probability

    if is_error:
        level = "ERROR"
        message = random.choice(ERROR_MESSAGES)
        status_code = random.choice([500, 502, 503, 504])
        latency_ms = round(random.uniform(800, 4500), 2)
    else:
        level = random.choice(LEVELS_NORMAL)
        message = random.choice(INFO_MESSAGES)
        status_code = random.choice([200, 201, 204])
        latency_ms = round(random.uniform(20, 350), 2)

    trace_id = uuid.uuid4().hex[:16]
    return (
        f"{timestamp.strftime('%Y-%m-%dT%H:%M:%S.%fZ')} [{level}] "
        f"{chosen_service} - {message} "
        f"latency={latency_ms}ms status={status_code} trace_id={trace_id}"
    )


def generate_log_lines(
    count: int = 500,
    *,
    start_time: datetime | None = None,
    interval_seconds: float = 1.0,
    output_format: Literal["text", "json"] = "text",
) -> list[str]:
    """Generate a batch of synthetic log lines."""
    start = start_time or datetime.utcnow() - timedelta(minutes=60)
    lines: list[str] = []

    for index in range(count):
        timestamp = start + timedelta(seconds=index * interval_seconds)
        text_line = generate_log_line(timestamp)

        if output_format == "json":
            parts = text_line.split(" ", 3)
            level = parts[1].strip("[]")
            service = parts[2]
            remainder = parts[3]
            message_part, meta = remainder.split(" latency=", 1)
            latency_part, rest = meta.split("ms status=", 1)
            status_part, trace_part = rest.split(" trace_id=", 1)
            payload = {
                "timestamp": timestamp.isoformat() + "Z",
                "level": level,
                "service": service,
                "message": message_part.strip(" -"),
                "latency_ms": float(latency_part),
                "status_code": int(status_part),
                "trace_id": trace_part,
            }
            lines.append(json.dumps(payload))
        else:
            lines.append(text_line)

    return lines


def write_sample_log_file(path: str, count: int = 500) -> None:
    """Write synthetic logs to a file."""
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    lines = generate_log_lines(count=count)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines))
