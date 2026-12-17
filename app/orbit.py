"""Compute satellite positions with Skyfield and SGP4."""

from collections.abc import Iterable
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from typing import Any, cast

from skyfield.api import EarthSatellite, load, wgs84  # type: ignore[import-untyped]

from app.config import get_settings
from app.errors import OrbitCalculationError
from app.schemas import TLE, CalculationRequest, CalculationResponse, Coordinate, OMMInput


@lru_cache(maxsize=1)
def _timescale() -> Any:
    return load.timescale(builtin=True)


def calculate_coordinates(request: CalculationRequest) -> CalculationResponse:
    ts = _timescale()
    orbit = request.orbit

    if isinstance(orbit, TLE):
        satellite = EarthSatellite(orbit.line1, orbit.line2, orbit.name, ts)
    elif isinstance(orbit, OMMInput):
        fields = orbit.elements.model_dump()
        fields["EPOCH"] = orbit.elements.EPOCH.astimezone(UTC).replace(tzinfo=None).strftime(
            "%Y-%m-%dT%H:%M:%S.%f"
        )
        satellite = EarthSatellite.from_omm(ts, fields)
    else:
        raise TypeError("Unsupported orbital data")

    count = (request.end -
             request.start) // timedelta(seconds=request.step_seconds) + 1
    coordinates: list[Coordinate] = []
    batch_size = get_settings().orbit_batch_size
    for offset in range(0, count, batch_size):
        timestamps = [
            request.start + timedelta(seconds=index * request.step_seconds)
            for index in range(offset, min(offset + batch_size, count))
        ]
        positions = satellite.at(ts.from_datetimes(timestamps))

        # An array of times makes Skyfield attach one message per position.
        messages = cast(list[str | None], getattr(positions, "message"))
        for timestamp, message in zip(timestamps, messages, strict=True):
            if message:
                raise OrbitCalculationError(
                    f"SGP4 error at {timestamp.isoformat()}: {message}")

        geographic = wgs84.geographic_position_of(positions)
        for timestamp, latitude, longitude, height in zip(
            timestamps,
            cast(Iterable[float], geographic.latitude.degrees),
            cast(Iterable[float], geographic.longitude.degrees),
            cast(Iterable[float], geographic.elevation.km),
            strict=True,
        ):
            coordinates.append(
                Coordinate(
                    time=timestamp,
                    latitude_deg=float(latitude),
                    longitude_deg=float(longitude),
                    height_km=float(height),
                )
            )

    return CalculationResponse(
        norad_id=satellite.model.satnum,
        epoch=cast(datetime, satellite.epoch.utc_datetime()),
        coordinates=coordinates,
    )
