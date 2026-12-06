"""O*NET reference tables, loaded from the committed snapshot at first start."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Index, Integer, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class OnetOccupation(Base):
    __tablename__ = "onet_occupations"

    code: Mapped[str] = mapped_column(Text, primary_key=True)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    family: Mapped[str] = mapped_column(Text, nullable=False)
    job_zone: Mapped[int] = mapped_column(Integer, nullable=False)
    interests: Mapped[dict] = mapped_column(JSONB, nullable=False)
    tasks: Mapped[list] = mapped_column(JSONB, nullable=False)


class OnetElement(Base):
    __tablename__ = "onet_elements"

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    kind: Mapped[str] = mapped_column(Text, nullable=False)  # "skill" | "knowledge"


class OnetOccupationElement(Base):
    __tablename__ = "onet_occupation_elements"

    code: Mapped[str] = mapped_column(
        Text, ForeignKey("onet_occupations.code", ondelete="CASCADE"), primary_key=True
    )
    element_id: Mapped[str] = mapped_column(
        Text, ForeignKey("onet_elements.id", ondelete="CASCADE"), primary_key=True
    )
    im: Mapped[float] = mapped_column(Float, nullable=False)
    # O*NET leaves the level blank for a few rows.
    lv: Mapped[float | None] = mapped_column(Float, nullable=True)


class OnetWorkStyle(Base):
    __tablename__ = "onet_work_styles"

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)


class OnetOccupationWorkStyle(Base):
    __tablename__ = "onet_occupation_work_styles"

    code: Mapped[str] = mapped_column(
        Text, ForeignKey("onet_occupations.code", ondelete="CASCADE"), primary_key=True
    )
    style_id: Mapped[str] = mapped_column(
        Text, ForeignKey("onet_work_styles.id", ondelete="CASCADE"), primary_key=True
    )
    im: Mapped[float] = mapped_column(Float, nullable=False)


class OnetTech(Base):
    __tablename__ = "onet_tech"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(
        Text, ForeignKey("onet_occupations.code", ondelete="CASCADE"), nullable=False, index=True
    )
    example: Mapped[str] = mapped_column(Text, nullable=False)
    commodity: Mapped[str] = mapped_column(Text, nullable=False)
    hot: Mapped[bool] = mapped_column(nullable=False, default=False)


Index("ix_onet_tech_lower_example", func.lower(OnetTech.example))


class OnetMeta(Base):
    __tablename__ = "onet_meta"

    release: Mapped[str] = mapped_column(Text, primary_key=True)
    loaded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
