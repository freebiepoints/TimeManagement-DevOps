import os
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.init_db import initialize_database
from app.database import Base, get_db
from app.main import app


def test_homepage_serves_calendar():
    response = TestClient(app).get("/")
    assert response.status_code == 200
    assert "A calmer way to plan." in response.text


def test_init_db_adds_schedule_column_to_existing_table(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'existing.db'}")
    with engine.begin() as connection:
        connection.execute(
            text(
                "CREATE TABLE flexible_tasks ("
                "id INTEGER PRIMARY KEY, title VARCHAR(200) NOT NULL, "
                "category VARCHAR(100) NOT NULL, duration INTEGER NOT NULL, "
                "status VARCHAR(16) NOT NULL)"
            )
        )

    initialize_database(engine)

    columns = {column["name"] for column in inspect(engine).get_columns("flexible_tasks")}
    assert "scheduled_at" in columns


def test_database_url_loads_from_dotenv(tmp_path):
    database_url = "sqlite:///local-test.db"
    (tmp_path / ".env").write_text(f"DATABASE_URL={database_url}\n")
    environment = os.environ.copy()
    environment.pop("DATABASE_URL", None)
    environment["PYTHONPATH"] = str(Path(__file__).resolve().parents[1])

    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "from app.database import DATABASE_URL; print(DATABASE_URL)",
        ],
        cwd=tmp_path,
        env=environment,
        capture_output=True,
        text=True,
        check=True,
    )

    assert result.stdout.strip() == database_url


@pytest.fixture()
def db():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        session = TestingSessionLocal()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    yield TestingSessionLocal
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def client(db):
    with TestClient(app) as test_client:
        yield test_client


def test_healthz(client):
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_ready_with_database(client):
    response = client.get("/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ready", "database": "ok"}


def test_ready_when_database_is_unavailable(client):
    class UnavailableSession:
        def execute(self, statement):
            raise OperationalError("SELECT 1", {}, Exception("unavailable"))

    app.dependency_overrides[get_db] = lambda: UnavailableSession()
    assert client.get("/healthz").status_code == 200
    response = client.get("/ready")
    assert response.status_code == 503
    assert response.json()["detail"] == "PostgreSQL is unavailable"


def test_task_crud_and_balance(client):
    created = client.post(
        "/tasks",
        json={"title": "Write report", "category": "school", "duration": 60},
    )
    assert created.status_code == 201
    task_id = created.json()["id"]

    updated = client.patch(f"/tasks/{task_id}", json={"status": "COMPLETED"})
    assert updated.status_code == 200
    assert updated.json()["status"] == "COMPLETED"

    triage = client.post(
        "/triage",
        json={
            "reason": "PIVOT",
            "is_high_value_pivot": True,
            "resolution": "Started the higher-value assignment.",
        },
    )
    assert triage.status_code == 201

    balance = client.get("/balance")
    assert balance.status_code == 200
    assert balance.json() == {
        "points": 35,
        "completed_tasks": 1,
        "high_value_pivots": 1,
    }

    deleted = client.delete(f"/tasks/{task_id}")
    assert deleted.status_code == 204
    assert client.get(f"/tasks/{task_id}").status_code == 404


def test_triage_crud_and_scoring(client):
    created = client.post(
        "/triage",
        json={"reason": "DISRUPTION", "is_high_value_pivot": True, "resolution": "Retry"},
    )
    triage_id = created.json()["id"]
    assert client.get("/balance").json()["points"] == 0
    assert client.get(f"/triage/{triage_id}").json()["reason"] == "DISRUPTION"
    assert len(client.get("/triage").json()) == 1
    assert client.patch(f"/triage/{triage_id}", json={"reason": "PIVOT"}).status_code == 200
    assert client.get("/balance").json()["points"] == 25
    assert client.patch(f"/triage/{triage_id}", json={"resolution": None}).status_code == 422
    assert client.delete(f"/triage/{triage_id}").status_code == 204
    assert client.get(f"/triage/{triage_id}").status_code == 404


def test_task_validation_and_missing_resources(client):
    assert client.post("/tasks", json={"title": "x", "category": "y", "duration": 0}).status_code == 422
    task_id = client.post(
        "/tasks", json={"title": "x", "category": "y", "duration": 5}
    ).json()["id"]
    assert client.patch(f"/tasks/{task_id}", json={"title": None}).status_code == 422
    assert client.patch("/tasks/9999", json={"title": "x"}).status_code == 404
    assert client.delete("/triage/9999").status_code == 404


def test_task_schedule_can_be_added_and_cleared(client):
    created = client.post(
        "/tasks",
        json={
            "title": "Plan the week",
            "category": "Planning",
            "duration": 30,
            "scheduled_at": "2026-12-14T09:00:00Z",
        },
    )
    assert created.status_code == 201
    task_id = created.json()["id"]
    assert created.json()["scheduled_at"] == "2026-12-14T09:00:00Z"

    cleared = client.patch(f"/tasks/{task_id}", json={"scheduled_at": None})
    assert cleared.status_code == 200
    assert cleared.json()["scheduled_at"] is None
