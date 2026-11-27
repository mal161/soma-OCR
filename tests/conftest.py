import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app

KEY_A = "test-key-a"
KEY_B = "test-key-b"
BASE_ENV = {"API_KEYS": f"client-a:{KEY_A},client-b:{KEY_B}"}


@pytest.fixture
def make_client():
    """Builds a TestClient for an app made from BASE_ENV plus any overrides."""

    def _make(**overrides: str) -> TestClient:
        env = {**BASE_ENV, **overrides}
        return TestClient(create_app(Settings.from_env(env)))

    return _make


@pytest.fixture
def client(make_client) -> TestClient:
    return make_client()


@pytest.fixture
def auth() -> dict[str, str]:
    return {"Authorization": f"Bearer {KEY_A}"}
