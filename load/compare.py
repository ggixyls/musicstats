"""Generate a comparison from two actual JMeter summary JSON files."""
import json
import sys
from pathlib import Path

before = json.loads(Path(sys.argv[1]).read_text())["overall"]
after = json.loads(Path(sys.argv[2]).read_text())["overall"]
result = {
    "cache_off": before,
    "cache_on": after,
    "p95_change_ms": after["p95_ms"] - before["p95_ms"],
    "throughput_change_rps": round(after["throughput_rps"] - before["throughput_rps"], 3),
}
Path(sys.argv[3]).write_text(json.dumps(result, indent=2) + "\n")
print(json.dumps(result, indent=2))
