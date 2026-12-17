#!/bin/bash
# Locate locally installed JMeter; otherwise download the official binary.
set -euo pipefail
if command -v jmeter >/dev/null 2>&1; then
    command -v jmeter
    exit 0
fi
version=5.6.3
cache="$HOME/.cache/musicstats-jmeter"
dir="$cache/apache-jmeter-$version"
mkdir -p "$cache"
if [[ ! -x "$dir/bin/jmeter" ]]; then
    url="https://archive.apache.org/dist/jmeter/binaries/apache-jmeter-$version.tgz"
    tmp=$(mktemp -d "$cache/download.XXXXXX")
    trap 'rm -rf "$tmp"' EXIT
    curl -fsSL --retry 3 "$url" -o "$tmp/jmeter.tgz"
    curl -fsSL --retry 3 "$url.sha512" -o "$tmp/jmeter.sha512"
    python3 - "$tmp" <<'PY'
import hashlib, pathlib, re, sys
p = pathlib.Path(sys.argv[1])
expected = re.search(r"(?i)\b[0-9a-f]{128}\b", (p / "jmeter.sha512").read_text())
actual = hashlib.sha512((p / "jmeter.tgz").read_bytes()).hexdigest()
if expected is None or actual.lower() != expected[0].lower():
    raise SystemExit("JMeter SHA-512 verification failed")
PY
    tar -xzf "$tmp/jmeter.tgz" -C "$cache"
fi
printf '%s\n' "$dir/bin/jmeter"
