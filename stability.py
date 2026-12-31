"""Offline Xray log statistics. Never emit raw input or contact the network."""

import argparse
import json
import math
import re
import statistics
import sys
from pathlib import Path

MAX_LINE = 65_536
MAX_LINES = 200_000
MAX_BYTES = 16 * 1024 * 1024

COUNTERS = (
    "lines", "accepted", "observatory_timeout", "observatory_eof",
    "observatory_other", "socks_timeout", "socks_eof", "socks_other",
    "other_timeout", "other_eof", "other_error", "unclassified",
)

# Only the beginning of a record determines its type. Raw details are discarded.
STAMP = r"(?:\d{4}[./-]\d{2}[./-]\d{2}\s+\d{2}:\d{2}:\d{2}(?:\.\d+)?\s+)?"
LATENCY = re.compile(
    r"^" + STAMP + r"(?:Задержка|Latency)\s*:\s*(-?\d{1,9})\s*(?:мс|ms)\b",
    re.IGNORECASE,
)
ACCESS = re.compile(r"^" + STAMP + r"from\s+\S+\s+(accepted|rejected)\b", re.I)
ERROR = re.compile(r"^" + STAMP + r"\[(?:warning|error)\]\s+(?:\[\d+\]\s+)?", re.I)
TIMEOUT = re.compile(r"\b(?:timeout|time[ -]?out|timed out|deadline exceeded)\b", re.I)
EOF = re.compile(r"\beof\b", re.I)

# Entirely invented records, with a reserved non-resolving example domain.
DEMO = (
    "2030/01/01 00:00:00 [Warning] app/observatory/burst: error ping https://example.invalid/check: context deadline exceeded",
    "2030/01/01 00:00:01 from demo-client accepted demo-target",
    "2030.01.01 00:00:02 Задержка: 120 мс",
    "2030.01.01 00:00:03 Задержка: 140 мс",
    "2030.01.01 00:00:04 Задержка: -1 мс",
    "2030/01/01 00:00:05 [Warning] app/observatory/burst: error ping demo-node: EOF",
    "2030/01/01 00:00:06 from demo-client rejected proxy/socks: failed to read request > EOF",
    "2030.01.01 00:00:07 Задержка: 160 мс",
    "2030.01.01 00:00:08 Задержка: 220 мс",
)


class InputLimitError(ValueError):
    """Input is too large for this bounded analysis."""


def error_kind(message):
    if TIMEOUT.search(message):
        return "timeout"
    if EOF.search(message):
        return "eof"
    return "other"


def analyze(lines):
    """Aggregate only fixed categories and numeric samples in input order."""
    counts = dict.fromkeys(COUNTERS, 0)
    samples = []
    failures = streak = longest = total_chars = 0
    for line in lines:
        total_chars += len(line)
        if (len(line) > MAX_LINE or counts["lines"] >= MAX_LINES
                or total_chars > MAX_BYTES):
            raise InputLimitError()
        counts["lines"] += 1
        line = line.strip()
        latency = LATENCY.match(line)
        if latency:
            value = int(latency.group(1))
            if value >= 0:
                samples.append(value)
                streak = 0
            elif value == -1:
                failures += 1
                streak += 1
                longest = max(longest, streak)
            else:
                counts["unclassified"] += 1
            continue

        access = ACCESS.match(line)
        error = ERROR.match(line)
        if access and access.group(1).lower() == "accepted":
            counts["accepted"] += 1
            continue
        if not (error or access):
            counts["unclassified"] += 1
            continue
        message = line[(error or access).end():].lstrip()
        kind = error_kind(message)
        lower = message.lower()
        if lower.startswith("app/observatory/"):
            category = "observatory_" + kind
        elif lower.startswith("proxy/socks:") or lower.startswith("proxy/socks/"):
            category = "socks_" + kind
        else:
            category = "other_error" if kind == "other" else "other_" + kind
        counts[category] += 1

    ordered = sorted(samples)
    checks = len(samples) + failures
    return {
        "events": counts,
        "latency": {
            "checks": checks,
            "successful": len(samples),
            "failed": failures,
            "success_percent": round(100 * len(samples) / checks, 2) if checks else None,
            "longest_failure_streak": longest,
            "min_ms": min(samples) if samples else None,
            "max_ms": max(samples) if samples else None,
            "mean_ms": round(statistics.mean(samples), 2) if samples else None,
            "median_ms": statistics.median(samples) if samples else None,
            "p95_ms": ordered[math.ceil(0.95 * len(ordered)) - 1] if ordered else None,
        },
    }


def file_lines(path):
    # Binary bounded reads prevent malformed or very long input from exhausting memory.
    with Path(path).open("rb") as source:
        size = 0
        while True:
            raw = source.readline(MAX_LINE + 1)
            if not raw:
                return
            size += len(raw)
            if len(raw) > MAX_LINE or size > MAX_BYTES:
                raise InputLimitError()
            yield raw.decode("utf-8-sig", errors="replace")


def render_text(report):
    rows = ["Offline connection diagnostics", "", "Event counts"]
    rows += [f"  {key}: {value}" for key, value in report["events"].items()]
    rows += ["", "Recorded latency checks"]
    rows += [f"  {key}: {value if value is not None else 'n/a'}"
             for key, value in report["latency"].items()]
    rows += [
        "",
        "Accepted records do not prove successful connections.",
        "A failed latency check does not identify its cause.",
        "Observatory warnings may refer to different nodes than the active connection.",
        "SOCKS EOF can occur when a local client closes early.",
        "Statistics cover only the supplied records; no live checks were made.",
    ]
    return "\n".join(rows)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--demo", action="store_true", help="use built-in synthetic data")
    source.add_argument("--log", metavar="PATH", help="read only the explicitly selected local log")
    parser.add_argument("--json", action="store_true", help="output aggregate JSON")
    args = parser.parse_args(argv)
    try:
        report = analyze(DEMO if args.demo else file_lines(args.log))
    except (OSError, ValueError):
        # Exception messages can contain sensitive local paths and raw content.
        print("Cannot analyze input: unreadable or exceeds safety limits.", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2) if args.json else render_text(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
