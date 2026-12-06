#!/usr/bin/env bash
# Builds ticket-api and deploys the "tickets" stack on Docker Swarm.
set -euo pipefail
cd "$(dirname "$0")"

# Random passwords, created once; secrets/ is ignored by git.
mkdir -p secrets
for name in app_db_password keycloak_db_password keycloak_admin_password; do
  if [ ! -s "secrets/$name" ]; then
    openssl rand -hex 16 | tr -d '\n' > "secrets/$name"
    chmod 600 "secrets/$name"
    echo "Generated secrets/$name"
  fi
done

if [ "$(docker info --format '{{.Swarm.LocalNodeState}}')" != "active" ]; then
  docker swarm init >/dev/null
  echo "Docker Swarm turned on (1 node: this machine)"
fi

# A new tag on every build, so Swarm sees a new image and replaces the replicas.
export TICKET_API_TAG="$(date +%Y%m%d%H%M%S)"
docker build -t "ticketrush/ticket-api:$TICKET_API_TAG" ticket-api

docker stack deploy --detach=true -c docker-stack.yml tickets
echo "Deployed. Keycloak needs about 30 seconds. Check with: docker stack services tickets"
echo "Keycloak console: http://localhost/auth/admin  (admin / $(cat secrets/keycloak_admin_password))"
