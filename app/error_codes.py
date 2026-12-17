"""Stable error codes returned by the API."""

from enum import StrEnum, auto


class ErrorCode(StrEnum):
    APPLICATION_ERROR = auto()
    ORBIT_CALCULATION_ERROR = auto()
    DATABASE_ERROR = auto()
    VALIDATION_ERROR = auto()
    HTTP_ERROR = auto()
    INTERNAL_ERROR = auto()
