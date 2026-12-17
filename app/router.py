"""HTTP routes for satellite coordinate calculations."""

import logging
from typing import Annotated, Any

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql import ColumnElement
from starlette.concurrency import run_in_threadpool

from app.database import get_session
from app.errors import DatabaseError
from app.models import Satellite
from app.orbit import calculate_coordinates
from app.schemas import TLE, CalculationRequest, CalculationResponse, ErrorResponse

logger = logging.getLogger(__name__)
router = APIRouter()


def _tle_international_designator(line: str) -> str | None:
    raw = line[9:17].strip()
    if len(raw) < 6 or not raw[:5].isdigit():
        return None

    year = int(raw[:2])
    return f"{1900 + year if year >= 57 else 2000 + year}-{raw[2:]}"


@router.post(
    "/coordinates",
    response_model=CalculationResponse,
    responses={
        422: {"model": ErrorResponse, "description": "Validation or orbit calculation error"},
        503: {"model": ErrorResponse, "description": "Database error"},
        500: {"model": ErrorResponse, "description": "Unexpected application error"},
    },
)
async def calculate(
    request: CalculationRequest, session: Annotated[AsyncSession, Depends(get_session)]
) -> CalculationResponse:
    result = await run_in_threadpool(calculate_coordinates, request)
    orbit = request.orbit
    if isinstance(orbit, TLE):
        name = orbit.name
        designator = _tle_international_designator(orbit.line1)
    else:
        name = orbit.elements.OBJECT_NAME
        designator = orbit.elements.OBJECT_ID

    statement = insert(Satellite).values(
        norad_id=result.norad_id,
        name=name or f"NORAD {result.norad_id}",
        international_designator=designator,
    )
    updates: dict[str, ColumnElement[Any]] = {
        "international_designator": func.coalesce(
            statement.excluded.international_designator, Satellite.international_designator
        )
    }

    if name:
        updates["name"] = statement.excluded.name
    statement = statement.on_conflict_do_update(
        index_elements=[Satellite.norad_id], set_=updates)

    try:
        await session.execute(statement)
        await session.commit()
    except (SQLAlchemyError, OSError) as exc:
        logger.exception("Failed to save satellite metadata")
        raise DatabaseError("Failed to save satellite metadata") from exc

    return result
