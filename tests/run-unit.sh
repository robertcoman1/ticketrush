#!/usr/bin/env bash
# Runs the ticket-api unit tests inside Docker (the "test" stage of the Dockerfile); no local Python needed.
set -euo pipefail
cd "$(dirname "$0")/.."

docker build -q --target test -t ticketrush/ticket-api:test ticket-api >/dev/null
docker run --rm ticketrush/ticket-api:test pytest -v -p no:cacheprovider "$@"
