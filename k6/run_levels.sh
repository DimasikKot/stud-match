#!/usr/bin/env bash
set -uo pipefail

cd "$(dirname "$0")/../.."
mkdir -p scripts/k6/results

if [ -z "${K6_ADMIN_EMAIL:-}" ] || [ -z "${K6_ADMIN_PASSWORD:-}" ]; then
  echo "Set K6_ADMIN_EMAIL and K6_ADMIN_PASSWORD first"
  exit 1
fi

LEVELS="${LEVELS:-1 25 50 75 100 125 150 175 200 225 250 275 300}"
DURATION="${DURATION:-60s}"

for v in $LEVELS; do
  out="scripts/k6/results/level_${v}.json"
  echo "=== level ${v} VUs, duration ${DURATION} ==="
  MSYS_NO_PATHCONV=1 docker run --rm -i \
    --add-host=stud-match.mooo.com:${TARGET_IP:-85.15.190.8} \
    -e K6_ADMIN_EMAIL -e K6_ADMIN_PASSWORD \
    -e VUS="$v" -e DURATION="$DURATION" \
    -v "$(pwd -W)/scripts/k6:/scripts" \
    grafana/k6 run --summary-export="/scripts/results/level_${v}.json" /scripts/studmatch.js \
    > "scripts/k6/results/level_${v}.log" 2>&1
  echo "exit=$? -> $out"
done

echo "Done. Results in scripts/k6/results/"
