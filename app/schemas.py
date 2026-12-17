"""Contracts for satellite orbit calculations."""

from datetime import UTC, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sgp4.earth_gravity import wgs72  # type: ignore[import-untyped]
from sgp4.io import twoline2rv, verify_checksum  # type: ignore[import-untyped]

from app.error_codes import ErrorCode


class BaseSchema(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


def _validate_datetime_input(value: object) -> object:
    if not isinstance(value, (str, datetime)):
        raise ValueError("Time must be an ISO 8601 string")

    return value


class TLE(BaseSchema):
    type: Literal["tle"]
    line1: str = Field(min_length=69, max_length=69)
    line2: str = Field(min_length=69, max_length=69)
    name: str | None = Field(default=None, min_length=1, max_length=255)

    @model_validator(mode="after")
    def validate_lines(self) -> "TLE":
        try:
            if not self.line1[68].isdigit() or not self.line2[68].isdigit():
                raise ValueError("TLE checksum must be a digit")

            verify_checksum(self.line1, self.line2)
            twoline2rv(self.line1, self.line2, wgs72)
        except (ValueError, IndexError, OverflowError, ZeroDivisionError) as exc:
            raise ValueError(f"Invalid TLE: {exc}") from exc

        return self


class OMM(BaseSchema):
    """CelesTrak GP JSON fields, with the OMM epoch interpreted as UTC."""

    OBJECT_NAME: str = Field(min_length=1, max_length=255)
    OBJECT_ID: str = Field(pattern=r"^\d{4}-\d{3}[A-Z]{1,3}$")
    EPOCH: datetime
    MEAN_MOTION: float = Field(gt=0, strict=True)
    ECCENTRICITY: float = Field(ge=0, lt=1, strict=True)
    INCLINATION: float = Field(ge=0, le=180, strict=True)
    RA_OF_ASC_NODE: float = Field(ge=0, lt=360, strict=True)
    ARG_OF_PERICENTER: float = Field(ge=0, lt=360, strict=True)
    MEAN_ANOMALY: float = Field(ge=0, lt=360, strict=True)
    EPHEMERIS_TYPE: int = Field(ge=0, strict=True)
    CLASSIFICATION_TYPE: Literal["U", "C", "S"]
    NORAD_CAT_ID: int = Field(gt=0, le=999999999, strict=True)
    ELEMENT_SET_NO: int = Field(ge=0, strict=True)
    REV_AT_EPOCH: int = Field(ge=0, strict=True)
    BSTAR: float = Field(strict=True)
    MEAN_MOTION_DOT: float = Field(strict=True)
    MEAN_MOTION_DDOT: float = Field(strict=True)

    _validate_epoch_input = field_validator(
        "EPOCH", mode="before")(_validate_datetime_input)

    @field_validator("EPOCH")
    @classmethod
    def epoch_utc(cls, value: datetime) -> datetime:
        return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


class OMMInput(BaseSchema):
    type: Literal["omm"]
    elements: OMM


OrbitInput = Annotated[TLE | OMMInput, Field(discriminator="type")]


class CalculationRequest(BaseSchema):
    orbit: OrbitInput
    start: datetime
    end: datetime
    step_seconds: int = Field(ge=1, le=60, strict=True)

    _validate_interval_input = field_validator("start", "end", mode="before")(
        _validate_datetime_input
    )

    @field_validator("start", "end")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        if value.utcoffset() is None:
            raise ValueError("Time must include a timezone")
        return value.astimezone(UTC)

    @model_validator(mode="after")
    def validate_interval(self) -> "CalculationRequest":
        if self.end < self.start:
            raise ValueError("End must not be earlier than start")
        return self


class Coordinate(BaseSchema):
    time: datetime
    latitude_deg: float
    longitude_deg: float
    height_km: float


class CalculationResponse(BaseSchema):
    norad_id: int
    epoch: datetime
    coordinates: list[Coordinate]


class ValidationIssue(BaseSchema):
    location: list[str | int]
    message: str


class ErrorDetail(BaseSchema):
    code: ErrorCode
    message: str
    details: list[ValidationIssue] | None = None


class ErrorResponse(BaseSchema):
    error: ErrorDetail
