# Adaptive Task & Triage Tracker API

Phase 1 is a minimal FastAPI and PostgreSQL application with CRUD endpoints for tasks and
triage logs.

## Local tool versions

| Tool | Version |
| --- | --- |
| Git | 2.56.0.windows.1 |
| Project Python (`.venv`) | 3.14.11 |
| Docker client and server | 29.10.2 |
| Minikube | 1.39.0 |
| kubectl client | 1.36.1 |
| Kustomize (bundled with kubectl) | 5.8.1 |
| Kubernetes server (Minikube) | 1.37.0 |

Direct Python dependencies are pinned in `requirements.txt` and
`requirements-runtime.txt`. The Minikube cluster uses the default `standard`
StorageClass, provided by `k8s.io/minikube-hostpath`.

## Local setup

Use Python 3.14. Create a virtual environment and install dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Create a `.env` file in the project root. `.env` is ignored by Git and excluded
from the Docker build context. Use the same password in `POSTGRES_PASSWORD` and
`DATABASE_URL`; URL-encode special characters in the URL password.

```dotenv
POSTGRES_USER=timemanager
POSTGRES_PASSWORD=replace-with-a-local-password
POSTGRES_DB=timemanager
DATABASE_URL=postgresql+psycopg://timemanager:replace-with-a-local-password@localhost:5432/timemanager
```

Start PostgreSQL, for example with Docker. The named volume preserves data when
the container is recreated.

```bash
docker volume create timemanager-db-data
docker run -d --name timemanager-db --env-file .env \
  -p 127.0.0.1:5432:5432 -v timemanager-db-data:/var/lib/postgresql/data \
  postgres:17.6
docker exec timemanager-db pg_isready -U timemanager -d timemanager
```

Wait until `pg_isready` reports that the server is accepting connections.
`app.database` loads `DATABASE_URL` from `.env` when it starts. Initialize the
tables once, then start the application:

```bash
python -m app.init_db
uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000/` for the interactive weekly calendar. It uses the
same API and database as the task endpoints; scheduled dates and completion
updates are saved to PostgreSQL. Use **Add sample week** in the calendar to
populate it with example tasks. Open `http://127.0.0.1:8000/docs` for interactive
API documentation. In another terminal, check the health endpoints:

```bash
curl -i http://127.0.0.1:8000/healthz
curl -i http://127.0.0.1:8000/ready
```

`/ready` returns 503 when PostgreSQL cannot be reached; `/healthz` remains
independent of the database. Restart the database with `docker start
timemanager-db` after stopping it. `init_db` creates missing tables and adds the
nullable calendar schedule column to an existing task table; other schema
changes still require migrations.

## Container image

Build the multi-stage image and confirm its tag:

```bash
docker build -t timemanager:0.1.0 .
docker image ls timemanager:0.1.0
```

For a disposable smoke test without PostgreSQL, start the image with a temporary
SQLite database, initialize it, and verify the non-root user and health:

```bash
docker run -d --rm --name timemanager-image-test -p 127.0.0.1:8001:8000 \
  -e DATABASE_URL=sqlite:////tmp/timemanager-smoke.db timemanager:0.1.0
docker exec timemanager-image-test python -m app.init_db
docker exec timemanager-image-test id
curl -i http://127.0.0.1:8001/ready
docker stop timemanager-image-test
```

The SQLite database is discarded when the container stops. This is only an
image smoke test; use PostgreSQL to demonstrate persistent application data.
For a containerized PostgreSQL connection, provide a `DATABASE_URL` reachable
from the container: `localhost` inside a container refers to that container,
not the host database. Initialize the database before serving application
requests; the image does not run schema initialization automatically.

## Tests

```bash
python -m pytest -q
ruff check .
```

The unit tests use an in-memory SQLite database and a simulated connectivity
failure; run the `/ready` checks above to verify a real PostgreSQL connection.

## Endpoints

- `GET /` - interactive weekly calendar
- `GET /healthz` - liveness without external dependencies
- `GET /ready` - readiness with an active PostgreSQL connectivity check
- `/tasks` - task CRUD
- `/triage` - triage log CRUD
- `GET /balance` - 10 points per completed task and 25 points per log with reason
  `PIVOT` and `is_high_value_pivot` set to true
