#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
host=${1:?Ubuntu host required}
uid=${2:?synthetic user ID required}
tid=${3:?synthetic track ID required}
port=${4:-8000}
# Jenkins may run with a restricted PATH; use the installed Homebrew JDK.
if ! java -version >/dev/null 2>&1; then
    for candidate in /opt/homebrew/opt/openjdk*/libexec/openjdk.jdk/Contents/Home; do
        if [[ -x "$candidate/bin/java" ]]; then
            export JAVA_HOME="$candidate"
            export PATH="$JAVA_HOME/bin:$PATH"
            break
        fi
    done
fi
java -version
jmeter=$(bash scripts/get-jmeter.sh)
output="reports"
mkdir -p "$output"
run_plan() {
    local name=$1 plan=$2 seconds=$3 cached=$4 steps=$5 methods=$6
    "$jmeter" -n -t "$plan" \
      "-Jhost=$host" "-Jport=$port" "-Juser_id=$uid" "-Jtrack_id=$tid" \
      "-Jstep_seconds=$seconds" "-Juse_cache=$cached" \
      -Jjmeter.save.saveservice.output_format=csv \
      -Jjmeter.save.saveservice.print_field_names=true \
      -l "$output/$name.jtl" -j "$output/$name.log" \
      -e -o "$output/$name-html" || return 1
    python3 load/summarize.py "$output/$name.jtl" "$output/$name.json" \
      --expected-steps "$steps" --expected-methods "$methods" --max-p95 500 --max-errors 1
}
# Finish comparison even if the mixed scenario fails; retain all available evidence.
status=0
run_plan mixed load/musicstats.jmx "${STEP_SECONDS:-20}" true 3 3 || status=1
# Read-only comparison on identical data. Warm each path before measurement.
curl -fsS "http://$host:$port/statistics/$uid?use_cache=false" >/dev/null
run_plan cache-off load/cache-comparison.jmx "${CACHE_SECONDS:-20}" false 1 1 || status=1
curl -fsS "http://$host:$port/statistics/$uid?use_cache=true" >/dev/null
run_plan cache-on load/cache-comparison.jmx "${CACHE_SECONDS:-20}" true 1 1 || status=1
if [[ -f "$output/cache-off.json" && -f "$output/cache-on.json" ]]; then
    python3 load/compare.py "$output/cache-off.json" "$output/cache-on.json" "$output/cache-comparison.json"
fi
exit "$status"
