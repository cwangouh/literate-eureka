"""Application setup."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.config import configure_logging, get_settings
from app.database import engine
from app.errors import register_error_handlers
from app.router import router


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    yield
    await engine.dispose()


configure_logging(get_settings())
app = FastAPI(title="Satellite coordinates", lifespan=lifespan)
register_error_handlers(app)
app.include_router(router)
