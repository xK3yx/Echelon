import datetime as dt

from sqlalchemy import Date, Integer
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class AiBudget(Base):
    """How many AI-calling requests have been spent on each UTC day."""

    __tablename__ = "ai_budget"

    day: Mapped[dt.date] = mapped_column(Date, primary_key=True)
    count: Mapped[int] = mapped_column(Integer, nullable=False)
