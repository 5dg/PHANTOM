from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from phantom_api.main import create_app


@pytest.fixture
def client(tmp_path: Path) -> TestClient:
    return TestClient(create_app(tmp_path / "phantom-test.sqlite3"))
