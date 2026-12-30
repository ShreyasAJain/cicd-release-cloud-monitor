from __future__ import annotations

import os
from datetime import datetime, timezone

from sqlalchemy import DateTime, Float, Integer, String, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./cloud_monitor.db")
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args, pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


class ReleaseTask(Base):
    __tablename__ = "release_tasks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(160))
    service: Mapped[str] = mapped_column(String(80), index=True)
    version: Mapped[str] = mapped_column(String(32), default="v0.1.0")
    environment: Mapped[str] = mapped_column(String(32), default="staging")  # dev | staging | prod
    status: Mapped[str] = mapped_column(String(32), default="pending")  # pending | deployed | failed
    owner: Mapped[str] = mapped_column(String(80), default="devops")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )


class CloudMetric(Base):
    __tablename__ = "cloud_metrics"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    service: Mapped[str] = mapped_column(String(80), index=True)
    cpu_pct: Mapped[float] = mapped_column(Float)
    memory_pct: Mapped[float] = mapped_column(Float)
    daily_cost_usd: Mapped[float] = mapped_column(Float, default=0.0)
    alert_status: Mapped[str] = mapped_column(String(32), default="ok")  # ok | warning | critical
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )


def init_db() -> None:
    Base.metadata.create_all(bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
