#!/usr/bin/env bash
# Runs the Postman collection against the running stack with Newman (Postman's command-line runner), in Docker.
set -euo pipefail
cd "$(dirname "$0")/.."

docker run --rm --add-host=host.docker.internal:host-gateway \
  -v "$PWD/tests/postman:/etc/newman:ro" \
  postman/newman:6-alpine run ticketrush-auth.postman_collection.json \
  --env-var baseUrl=http://host.docker.internal
