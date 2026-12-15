"""Satellite metadata stored in the registry."""

from datetime import date

from sqlalchemy import Date, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Satellite(Base):
    __tablename__ = "satellites"

    norad_id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    international_designator: Mapped[str | None] = mapped_column(String(32))
    launch_date: Mapped[date | None] = mapped_column(Date)
