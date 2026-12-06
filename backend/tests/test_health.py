import pytest
from fastapi.testclient import TestClient

from app.db.session import create_engine
from app.main import create_app

# Nothing listens on port 1, so connecting fails fast with "connection refused".
UNREACHABLE_DB = "postgresql+asyncpg://nobody:nothing@127.0.0.1:1/none"


def test_health_returns_ok() -> None:
    with TestClient(create_app()) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_ready_returns_503_without_leaking_details_when_db_is_down() -> None:
    app = create_app()
    with TestClient(app) as client:
        app.state.engine = create_engine(UNREACHABLE_DB)

        response = client.get("/health/ready")

    assert response.status_code == 503
    assert response.json() == {"status": "unavailable"}


def test_health_stays_ok_when_db_is_down() -> None:
    app = create_app()
    with TestClient(app) as client:
        app.state.engine = create_engine(UNREACHABLE_DB)

        response = client.get("/health")

    assert response.status_code == 200


@pytest.mark.db
@pytest.mark.usefixtures("require_db")
def test_ready_returns_200_when_db_answers() -> None:
    with TestClient(create_app()) as client:
        response = client.get("/health/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ready"}
