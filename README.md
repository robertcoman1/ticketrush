# TicketRush

TicketRush is an online ticket platform with reserved, numbered seats for concerts, sports matches and shows.
This version contains the authentication flow: Keycloak sign-in, automatic user profiles with roles, and the application database.

## Architecture

```
                      ┌─► /auth ─► keycloak ──► keycloak-db
client ─► gateway:80 ─┤
          (nginx)     └─► /api  ─► ticket-api ×3 ──► app-db
```

| Service | Type | Role |
|---|---|---|
| `gateway` | nginx (open-source) | The only entry point, on port 80 |
| `keycloak` | Keycloak (open-source) | Sign-in (OpenID Connect), users and roles |
| `keycloak-db` | PostgreSQL (open-source) | Keycloak data |
| `ticket-api` | own code, Python / FastAPI | REST API, 3 replicas |
| `app-db` | PostgreSQL (open-source) | User profiles |

Networks: the gateway cannot reach the databases.

| Network | Services |
|---|---|
| `net-edge` | gateway, keycloak, ticket-api |
| `net-auth` (internal) | keycloak, keycloak-db |
| `net-data` (internal) | ticket-api, app-db |

## Run

Requirement: Docker. The script turns on Docker Swarm if necessary.

```bash
./deploy.sh
```

The script generates random passwords in `secrets/`, builds `ticket-api` and deploys the `tickets` stack.
Keycloak needs about 30 seconds to start. Check the status with `docker stack services tickets`.

| URL | Use |
|---|---|
| `http://localhost/api/v1/...` | TicketRush API |
| `http://localhost/auth/admin` | Keycloak admin console. User `admin`, password in `secrets/keycloak_admin_password` |

Stop the stack with `docker stack rm tickets`.

After a change to `gateway/nginx.conf` or `keycloak/realm-tickets.json`, stop the stack, wait 10 seconds, then run `./deploy.sh` again.

## Demo users

Realm `tickets`. The password for all users is `demo123`.

| User | Role |
|---|---|
| `customer1` | customer |
| `organizer1` | organizer |
| `admin1` | admin |

Each role includes the rights of the roles below it: admin > organizer > customer.
New users can register on the Keycloak login page. They get the `customer` role.

## Get a token and call the API

```bash
TOKEN=$(curl -s http://localhost/auth/realms/tickets/protocol/openid-connect/token \
  -d grant_type=password -d client_id=ticketrush-tests \
  -d username=customer1 -d password=demo123 \
  | python3 -c 'import sys,json;print(json.load(sys.stdin)["access_token"])')

curl -s http://localhost/api/v1/me -H "Authorization: Bearer $TOKEN"
```

A token is valid for 5 minutes.

## Endpoints

| Method | Route | Minimum role | Description |
|---|---|---|---|
| GET | `/api/v1/health` | none | Health check |
| GET | `/api/v1/me` | customer | The current profile. The first request creates it from the token |
| GET | `/api/v1/users?page=&size=` | admin | All profiles, 20 per page by default, 100 at most |

| Code | Meaning |
|---|---|
| 400 | Invalid parameters |
| 401 | Missing, expired or invalid token |
| 403 | The role is too low |
| 503 | The Keycloak keys are not available |

Each response has an `X-Replica` header with the ID of the `ticket-api` replica that answered.

## Tests

| Command or file | Content |
|---|---|
| `tests/run-unit.sh` | Unit tests in `ticket-api/tests/`, one folder per feature: `auth`, `profiles`, `roles`. They run in Docker |
| `tests/run-postman.sh` | Runs the Postman collection against the running stack, with Newman in Docker |
| `tests/postman/` | Postman collection, one folder per feature. In Postman: Import, then run it with the Collection Runner |

## Project structure

```
deploy.sh                 build and deploy the stack
docker-stack.yml          Docker Swarm stack
gateway/nginx.conf        gateway routes
keycloak/realm-tickets.json   realm, roles, client and demo users
ticket-api/               API source code and Dockerfile
  app/                    application code
  migrations/             Alembic database migrations
  tests/                  unit tests
tests/                    test scripts and the Postman collection
```
