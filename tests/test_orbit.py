import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.orbit import OrbitCalculationError, calculate_coordinates
from app.schemas import CalculationRequest

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


@pytest.fixture
def orbit_inputs() -> tuple[dict, dict]:
    lines = (EXAMPLES / "zarya_tle.txt").read_text().splitlines()
    omm = json.loads((EXAMPLES / "zarya.json").read_text())[0]

    return {
        "type": "tle", "name": lines[0].strip(), "line1": lines[1], "line2": lines[2]
    }, {
        "type": "omm", "elements": omm
    }


def make_request(orbit: dict, **overrides: object) -> CalculationRequest:
    start = datetime(2026, 12, 15, 9, 16, tzinfo=UTC)
    values = {
        "orbit": orbit,
        "start": start,
        "end": start + timedelta(seconds=120),
        "step_seconds": 60,
    }
    values.update(overrides)
    return CalculationRequest.model_validate(values)


def test_tle_and_omm_agree_on_position(orbit_inputs: tuple[dict, dict]) -> None:
    tle, omm = orbit_inputs

    first = calculate_coordinates(make_request(tle))
    second = calculate_coordinates(make_request(omm))

    assert first.norad_id == second.norad_id == 25544
    assert len(first.coordinates) == len(second.coordinates) == 3
    for a, b in zip(first.coordinates, second.coordinates, strict=True):
        assert a.time == b.time
        assert a.latitude_deg == pytest.approx(b.latitude_deg, abs=0.001)
        assert a.longitude_deg == pytest.approx(b.longitude_deg, abs=0.001)
        assert a.height_km == pytest.approx(b.height_km, abs=0.01)
        assert -90 <= a.latitude_deg <= 90
        assert -180 <= a.longitude_deg <= 180


def test_against_astropy_documented_example() -> None:
    # https://docs.astropy.org/en/stable/coordinates/satellites.html
    # Astropy's satellite-coordinates example, JD 2458827.362605 UTC.
    orbit = {
        "type": "tle",
        "line1": "1 25544U 98067A   19343.69339541  .00001764  00000-0  38792-4 0  9991",
        "line2": "2 25544  51.6439 211.2001 0007417  17.6667  85.6398 15.50103472202482",
    }
    time = datetime(2019, 12, 9, 20, 42, 9, 72000, tzinfo=UTC)

    point = calculate_coordinates(make_request(
        orbit, start=time, end=time)).coordinates[0]

    assert point.latitude_deg == pytest.approx(-24.66094, abs=0.01)
    assert point.longitude_deg == pytest.approx(160.34199789, abs=0.01)
    assert point.height_km == pytest.approx(420.17927591, abs=0.1)


def test_end_only_included_on_step_and_single_point(orbit_inputs: tuple[dict, dict]) -> None:
    start = datetime(2026, 12, 15, 9, 16, tzinfo=UTC)
    request = make_request(orbit_inputs[0], end=start + timedelta(seconds=61))

    assert [point.time for point in calculate_coordinates(request).coordinates] == [
        start, start + timedelta(seconds=60)
    ]
    assert len(calculate_coordinates(make_request(
        orbit_inputs[0], end=start)).coordinates) == 1


def test_multiple_batches(orbit_inputs: tuple[dict, dict]) -> None:
    start = datetime(2026, 12, 15, 9, 16, tzinfo=UTC)

    points = calculate_coordinates(
        make_request(
            orbit_inputs[0], start=start, end=start + timedelta(seconds=2048), step_seconds=1
        )
    ).coordinates

    assert len(points) == 2049
    assert points[-1].time == start + timedelta(seconds=2048)


@pytest.mark.parametrize("step", [0, 61, 1.5, "1"])
def test_invalid_step(orbit_inputs: tuple[dict, dict], step: object) -> None:
    with pytest.raises(ValidationError):
        make_request(orbit_inputs[0], step_seconds=step)


def test_invalid_interval_and_timezone(orbit_inputs: tuple[dict, dict]) -> None:
    with pytest.raises(ValidationError):
        make_request(orbit_inputs[0], end=datetime(2026, 1, 1, tzinfo=UTC))

    with pytest.raises(ValidationError):
        make_request(orbit_inputs[0], start=datetime(2026, 12, 15))


def test_invalid_tle_checksum(orbit_inputs: tuple[dict, dict]) -> None:
    tle = dict(orbit_inputs[0])
    tle["line1"] = tle["line1"][:-1] + str((int(tle["line1"][-1]) + 1) % 10)

    with pytest.raises(ValidationError):
        make_request(tle)


def test_invalid_omm(orbit_inputs: tuple[dict, dict]) -> None:
    omm = dict(orbit_inputs[1])
    omm["elements"] = {**omm["elements"], "ECCENTRICITY": 1.0}

    with pytest.raises(ValidationError):
        make_request(omm)


def test_omm_datetime_offsets_and_strict_numbers(orbit_inputs: tuple[dict, dict]) -> None:
    omm = dict(orbit_inputs[1])
    elements = dict(omm["elements"])
    elements["EPOCH"] = "2026-12-15T12:16:25.641696+03:00"
    omm["elements"] = elements

    assert calculate_coordinates(make_request(omm)).epoch == datetime(
        2026, 12, 15, 9, 16, 25, 641696, tzinfo=UTC
    )
    elements["MEAN_MOTION"] = "15.5"
    with pytest.raises(ValidationError):
        make_request(omm)


def test_sgp4_error_is_reported(orbit_inputs: tuple[dict, dict]) -> None:
    omm = dict(orbit_inputs[1])
    omm["elements"] = {**omm["elements"], "MEAN_MOTION": 100.0}

    with pytest.raises(OrbitCalculationError, match="SGP4 error"):
        calculate_coordinates(make_request(omm))
