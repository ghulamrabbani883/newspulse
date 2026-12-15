# NewsPulse

NewsPulse is a full-stack news application for discovering and reading articles,
following topics, saving stories, and managing editorial content. It also
includes AI-assisted search and article analysis, plus asynchronous event and
notification processing.

## Architecture

```mermaid
flowchart LR
    Browser[React + TypeScript SPA]
    Dev[Vite dev server :5173]
    Gateway[Nginx gateway :8080]
    API1[FastAPI API 1]
    API2[FastAPI API 2]
    DB[(PostgreSQL + pgvector)]
    Redis[(Redis)]
    Rabbit[(RabbitMQ)]
    Worker[Celery worker and beat]
    Kafka[Kafka]
    Consumers[Notification and analytics consumers]
    AI[Google Gemini APIs]

    Browser --> Dev
    Dev -->|/api proxy| Gateway
    Browser -->|production static app| Gateway
    Gateway --> API1
    Gateway --> API2
    API1 --> DB
    API2 --> DB
    API1 --> Redis
    API2 --> Redis
    API1 --> Rabbit
    API2 --> Rabbit
    Rabbit --> Worker
    Worker --> DB
    Worker --> Kafka
    Kafka --> Consumers
    Consumers --> DB
    Worker --> AI
    API1 --> AI
    API2 --> AI
```

### Main components

- **Frontend:** React, TypeScript, and Vite. In development, Vite serves the
  app and proxies `/api` requests to Nginx. The Nginx image also builds and
  serves the production frontend bundle.
- **API:** Async FastAPI services with SQLAlchemy and PostgreSQL. Nginx proxies
  API requests to two API containers.
- **Database:** PostgreSQL stores users, articles, topics, publishers,
  preferences, bookmarks, notifications, and event data. The pgvector
  extension stores article embeddings for semantic search.
- **Cache and rate limits:** Redis is used by the API for cached data and
  request-rate counters.
- **Background work:** Celery workers consume tasks from RabbitMQ. Celery beat
  schedules outbox dispatch and email digests.
- **Events:** The transactional outbox is published to Kafka. Dedicated
  consumers process notification and analytics events.
- **AI:** Gemini-backed services provide embeddings and article intelligence
  when the relevant API key is configured.

## Repository layout

```text
backend/
  app/api/          HTTP routes and authorization dependencies
  app/ai/           Embeddings, vector search, RAG, article intelligence
  app/core/         Settings, database, security, cache, rate limiting
  app/kafka/        Event producers, consumers, and replay tools
  app/models/       SQLAlchemy models
  app/repositories/ Database queries
  app/schemas/      API request and response models
  app/services/     Application and business logic
  app/worker/       Celery tasks, outbox, and scheduled jobs
  alembic/          Database migrations
  tests/            Backend unit and integration tests
frontend/
  src/components/   Shared UI and layout components
  src/context/      Authentication and shared UI state
  src/lib/          Typed API client
  src/pages/        Application screens
  src/types/        Frontend API/domain types
docs/               Implementation status and planning documents
deploy/             Production Compose and deployment templates
nginx/              Local gateway and SPA-serving configuration
```

## Roles and access

- **Members** can read published articles, follow or unfollow topics, and use
  their personal account features.
- **Editors and admins** can manage articles, topics, and publishers.
- **Admins only** can manage users and their roles or account status.

The frontend hides routes and controls based on the authenticated role. The API
also checks roles for protected operations; frontend visibility is not the
security boundary.

## Local development

### Requirements

- Docker with the Compose plugin
- Node.js 22 and npm for the Vite development server
- Python 3.12 if running backend tests on the host

### Configure and start services

Create a local environment file and replace the example JWT key with a
generated secret:

```sh
cp backend/.env.example backend/.env
openssl rand -hex 32
```

Copy the generated value into `JWT_SECRET_KEY` in `backend/.env`. Keep this
file private and do not commit it.

Start the development services:

```sh
docker compose up --build -d
docker compose ps
```

Compose starts PostgreSQL, Redis, RabbitMQ, Kafka, the migration job, the API
containers, background workers/consumers, and Nginx. Migrations run before the
API services start.

For frontend hot reload, run Vite in another terminal:

```sh
cd frontend
npm ci
npm run dev
```

Open <http://localhost:5173>. Vite forwards `/api` requests to the local Nginx
gateway on port `8080`. The API documentation is available at
<http://localhost:8080/api/docs>; liveness and readiness endpoints are
<http://localhost:8080/health/live> and
<http://localhost:8080/health/ready>.

Useful commands:

```sh
docker compose logs -f api-1 api-2
docker compose down
```

`docker compose down` preserves named volumes. Avoid `docker compose down -v`
unless you intentionally want to delete local database and broker data.

The root Compose file publishes development service ports and uses
development-oriented credentials. Do not expose this setup as a production
deployment. See [docs/PRODUCTION_DEPLOYMENT.md](docs/PRODUCTION_DEPLOYMENT.md)
for the separate production template and its security requirements.

## Tests and checks

### Frontend

```sh
cd frontend
npm run build
npm run lint
```

### Backend

Create the virtual environment and install backend dependencies:

```sh
cd backend
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

Run tests and Ruff from `backend/`:

```sh
.venv/bin/python -m pytest
.venv/bin/ruff check app tests
```

Backend integration tests can write rows and rate-limit keys. Point
`DATABASE_URL` and `REDIS_URL` at disposable test services before running them;
do not run them against a database containing data you need to preserve.

## Further documentation

- [Implementation status and verification history](docs/IMPLEMENTATION_STATUS.md)
- [Frontend completion plan](docs/FRONTEND_COMPLETION_PLAN.md)
- [Production deployment template](docs/PRODUCTION_DEPLOYMENT.md)
