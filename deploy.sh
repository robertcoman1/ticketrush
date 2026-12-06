#!/usr/bin/env bash
# Builds ticket-api and deploys the "tickets" stack on Docker Swarm.
set -euo pipefail
cd "$(dirname "$0")"

if [ "$(docker info --format '{{.Swarm.LocalNodeState}}')" != "active" ]; then
  docker swarm init >/dev/null
  echo "Docker Swarm turned on (1 node: this machine)"
fi

# A new tag on every build, so Swarm sees a new image and replaces the replicas.
export TICKET_API_TAG="$(date +%Y%m%d%H%M%S)"
docker build -t "ticketrush/ticket-api:$TICKET_API_TAG" ticket-api

docker stack deploy --detach=true -c docker-stack.yml tickets
echo "Deployed. Keycloak needs about 30 seconds. Check with: docker stack services tickets"
