import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Configure isolated test environment BEFORE importing app modules
os.environ["DATABASE_URL"] = "sqlite:///./test_productsignal.db"
os.environ["AI_PROVIDER"] = "demo"
os.environ["RUN_JOBS_SYNC"] = "true"
os.environ["RATE_LIMIT_AUTH_PER_MINUTE"] = "500"
os.environ["COOKIE_SECURE"] = "false"

from app.core.database import Base, engine  # noqa: E402
from app.core.rate_limit import rate_limiter  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(autouse=True)
def reset_db():
    rate_limiter.reset()
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def register_and_headers(client: TestClient, email: str, workspace: str = "Workspace A"):
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "full_name": "Test User",
            "password": "StrongPassword123!",
            "workspace_name": workspace,
        },
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    headers = {
        "Authorization": f"Bearer {data['access_token']}",
        "X-CSRF-Token": data["csrf_token"],
    }
    return data, headers
