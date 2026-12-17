"""Extract honest metrics from JMeter CSV, fail the pipeline on SLA breaches."""
import argparse
import csv
import json
import math
from collections import defaultdict
from pathlib import Path


def summarize(rows):
    if not rows:
        raise ValueError("JMeter returned no samples")
    times = sorted(int(r["elapsed"]) for r in rows)
    first = min(int(r["timeStamp"]) for r in rows)
    last = max(int(r["timeStamp"]) + int(r["elapsed"]) for r in rows)
    duration = max((last - first) / 1000, 0.001)
    errors = sum(r["success"].lower() != "true" for r in rows)
    return {
        "samples": len(rows),
        "duration_s": round(duration, 3),
        "throughput_rps": round(len(rows) / duration, 3),
        "p90_ms": times[math.ceil(0.90 * len(times)) - 1],
        "p95_ms": times[math.ceil(0.95 * len(times)) - 1],
        "p99_ms": times[math.ceil(0.99 * len(times)) - 1],
        "errors": errors,
        "error_pct": round(100 * errors / len(rows), 4),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--max-p95", type=int, default=500)
    parser.add_argument("--max-errors", type=float, default=1.0)
    parser.add_argument("--expected-steps", type=int, default=3)
    parser.add_argument("--expected-methods", type=int, default=3)
    args = parser.parse_args()
    with args.input.open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    by_step = defaultdict(list)
    by_label = defaultdict(list)
    for row in rows:
        by_step[row["label"].split()[0]].append(row)
        by_label[row["label"]].append(row)
    result = {
        "limits": {"p95_ms": args.max_p95, "error_pct": args.max_errors},
        "overall": summarize(rows),
        "steps": {key: summarize(values) for key, values in sorted(by_step.items())},
        "methods": {key: summarize(values) for key, values in sorted(by_label.items())},
    }
    def breached(metrics):
        return (
            metrics["p95_ms"] > args.max_p95
            or metrics["errors"] * 100 / metrics["samples"] > args.max_errors
        )

    incomplete = len(by_step) != args.expected_steps or any(
        len({r["label"] for r in step_rows}) != args.expected_methods
        for step_rows in by_step.values()
    )
    failed = incomplete or breached(result["overall"]) or any(
        breached(value) for value in result["steps"].values()
    )
    result["first_threshold_breach"] = next(
        (key for key, value in result["steps"].items() if breached(value)), None
    )
    result["passed"] = not failed
    result["incomplete"] = incomplete
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
    raise SystemExit(1 if failed else 0)


if __name__ == "__main__":
    main()
