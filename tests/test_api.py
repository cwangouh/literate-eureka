import json
from pathlib import Path
from unittest.mock import AsyncMock, Mock

import httpx
import pytest
from sqlalchemy.exc import OperationalError

from app.config import Settings
from app.database import get_session
from app.main import app
from app.orbit import _timescale, calculate_coordinates
from app.schemas import CalculationRequest

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


@pytest.fixture
def payload():
    elements = json.loads((EXAMPLES / "zarya.json").read_text())[0]
    return {
        "orbit": {"type": "omm", "elements": elements},
        "start": "2026-12-15T09:16:00Z",
        "end": "2026-12-15T09:17:00Z",
        "step_seconds": 60,
    }


@pytest.fixture
def session():
    db = AsyncMock()

    async def override():
        yield db

    app.dependency_overrides[get_session] = override
    yield db
    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_calculation_endpoint(payload, session):
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post("/coordinates", json=payload)

    assert response.status_code == 200
    assert response.json()["norad_id"] == 25544
    assert len(response.json()["coordinates"]) == 2
    session.execute.assert_awaited_once()
    session.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_validation_and_http_errors_have_common_format(payload, session):
    payload["step_seconds"] = 0

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        invalid = await client.post("/coordinates", json=payload)
        missing = await client.get("/missing")

    assert invalid.status_code == 422
    assert invalid.json()["error"]["code"] == "validation_error"
    assert invalid.json()["error"]["details"]
    assert missing.status_code == 404
    assert set(missing.json()["error"]) == {"code", "message", "details"}
    session.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_database_error_is_not_exposed(payload, session):
    session.execute.side_effect = OperationalError(
        "secret sql", {}, Exception("secret"))

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post("/coordinates", json=payload)

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "database_error"
    assert "secret" not in response.text
    session.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_orbit_error_returns_common_format(payload, session):
    payload["orbit"]["elements"]["MEAN_MOTION"] = 100.0

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post("/coordinates", json=payload)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "orbit_calculation_error"
    session.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_unexpected_error_is_not_exposed(payload, session):
    session.execute.side_effect = RuntimeError("secret details")

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app, raise_app_exceptions=False),
        base_url="http://test",
    ) as client:
        response = await client.post("/coordinates", json=payload)

    assert response.status_code == 500
    assert response.json()["error"]["code"] == "internal_error"
    assert "secret details" not in response.text


def test_settings_are_loaded_from_environment(monkeypatch):
    monkeypatch.setenv("ORBIT_BATCH_SIZE", "5")
    monkeypatch.setenv("LOG_LEVEL", "debug")

    settings = Settings()

    assert settings.orbit_batch_size == 5
    assert settings.log_level == "DEBUG"


def test_batch_size_from_settings_is_used(payload, monkeypatch):
    monkeypatch.setattr(
        "app.orbit.get_settings", lambda: Settings(orbit_batch_size=1))
    timescale = Mock(wraps=_timescale())
    monkeypatch.setattr("app.orbit._timescale", lambda: timescale)

    result = calculate_coordinates(CalculationRequest.model_validate(payload))

    assert len(result.coordinates) == 2
    assert timescale.from_datetimes.call_count == 2
