"""Turn alerts, logs and changes into one list of events in time order.

No AI is used here, so the timeline can't contain made-up events.
"""

import re
from datetime import datetime, timezone

# A full date and time at the start of a line, such as 2026-12-31T23:40:12
TIME_AT_START = re.compile(
    r"^\s*\[?(\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(?::\d{2}(?:[.,]\d+)?)?"
    r"(?:Z|[+-]\d{2}:?\d{2})?)\]?\s*"
)
LEVEL = re.compile(r"\b(DEBUG|INFO|NOTICE|WARN|WARNING|ERROR|FATAL|CRITICAL)\b")
ERROR_LEVELS = {"ERROR", "FATAL", "CRITICAL"}
WARNING_LEVELS = {"WARN", "WARNING"}

# If two events share the same time, show the change first, then logs, then alerts.
SOURCE_ORDER = {"changes": 0, "logs": 1, "alerts": 2}


def read_time(line):
    """Split a line into (time, rest of the line). The time is None if it's missing or invalid."""
    match = TIME_AT_START.match(line)
    if not match:
        return None, line.strip()
    try:
        time = datetime.fromisoformat(match.group(1).replace(",", "."))
    except ValueError:  # The shape is right but the date isn't real, such as month 13.
        return None, line.strip()
    if time.tzinfo is None:
        time = time.replace(tzinfo=timezone.utc)  # No time zone given, so treat it as UTC.
    return time.astimezone(timezone.utc), line[match.end():].strip()


def find_type(source, text):
    """Name the kind of event: change, alert, error, warning or normal."""
    if source == "changes":
        return "change"
    if source == "alerts":
        return "alert"
    level = LEVEL.search(text)
    if level and level.group(1) in ERROR_LEVELS:
        return "error"
    if level and level.group(1) in WARNING_LEVELS:
        return "warning"
    return "normal"


def describe_gap(seconds):
    """Turn a number of seconds into words, such as '7 min 48 s'."""
    seconds = abs(round(seconds))
    hours, rest = divmod(seconds, 3600)
    minutes, seconds = divmod(rest, 60)
    parts = [(hours, "h"), (minutes, "min"), (seconds, "s")]
    return " ".join(f"{number} {unit}" for number, unit in parts if number) or "0 s"


def find_start(events, start_id=None):
    """Find the event where the trouble began.

    Use the engineer's choice if there is one. Otherwise use the first error,
    or the first alert if there are no errors.
    """
    for event in events:
        if event["id"] == start_id:
            return event
    for wanted in ("error", "alert"):
        for event in events:
            if event["type"] == wanted:
                return event
    return None


def build_timeline(clues, start_id=None):
    """Return every event in time order, plus the lines that have no usable time."""
    events, untimed = [], []
    for source in SOURCE_ORDER:
        for number, line in enumerate(clues.get(source, "").splitlines(), start=1):
            if not line.strip():
                continue
            time, text = read_time(line)
            event = {
                "id": f"{source}-{number}",
                "source": source,
                "line": number,
                "quote": line.strip(),
                "text": text,
            }
            if time is None:
                untimed.append(event)
            else:
                events.append({**event, "time": time, "type": find_type(source, text)})

    events.sort(key=lambda event: (event["time"], SOURCE_ORDER[event["source"]], event["line"]))

    start = find_start(events, start_id)
    for event in events:
        if start and event["type"] == "change":
            gap = (event["time"] - start["time"]).total_seconds()
            if gap == 0:
                event["note"] = "At the same time as the trouble started"
            else:
                side = "before" if gap < 0 else "after"
                event["note"] = f"{describe_gap(gap)} {side} the trouble started"

    # Dates become text last, because JSON has no date type.
    for event in events:
        event["time"] = event["time"].strftime("%Y-%m-%dT%H:%M:%S")

    return {"events": events, "untimed": untimed, "start_id": start["id"] if start else None}
