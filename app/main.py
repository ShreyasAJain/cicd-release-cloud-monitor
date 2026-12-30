from __future__ import annotations

import os
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.database import CloudMetric, ReleaseTask, get_db, init_db

STATIC_DIR = Path(__file__).resolve().parent / "static"
DAILY_BUDGET_USD = float(os.getenv("DAILY_BUDGET_USD", "10.0"))


class TaskIn(BaseModel):
    title: str = Field(..., min_length=3, max_length=160)
    service: str = Field(..., min_length=2, max_length=80)
    version: str = Field(default="v1.0.0", max_length=32)
    environment: str = Field(default="staging", pattern="^(dev|staging|prod)$")
    status: str = Field(default="pending", pattern="^(pending|deployed|failed)$")
    owner: str = Field(default="shreyas", max_length=80)


class TaskOut(TaskIn):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: datetime


class TaskStatusUpdate(BaseModel):
    status: str = Field(..., pattern="^(pending|deployed|failed)$")


class MetricIn(BaseModel):
    service: str = Field(..., min_length=2, max_length=80)
    cpu_pct: float = Field(..., ge=0.0, le=100.0)
    memory_pct: float = Field(..., ge=0.0, le=100.0)
    daily_cost_usd: float = Field(..., ge=0.0)


class MetricOut(MetricIn):
    model_config = ConfigDict(from_attributes=True)
    id: int
    alert_status: str
    recorded_at: datetime


def classify_metric(cpu_pct: float, memory_pct: float, daily_cost_usd: float) -> str:
    if cpu_pct >= 90 or memory_pct >= 90 or daily_cost_usd >= DAILY_BUDGET_USD:
        return "critical"
    if cpu_pct >= 75 or memory_pct >= 75 or daily_cost_usd >= DAILY_BUDGET_USD * 0.8:
        return "warning"
    return "ok"


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="Automated CI/CD Release & Cloud Monitor",
    version="1.0.0",
    description="Release tracker with container health & AWS cost-threshold monitoring.",
    lifespan=lifespan,
)

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/", include_in_schema=False)
def dashboard():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/health")
def health():
    return {"status": "ok", "service": "cicd-release-cloud-monitor"}


@app.get("/api/v1/tasks", response_model=list[TaskOut])
def list_tasks(db: Session = Depends(get_db)):
    return list(db.scalars(select(ReleaseTask).order_by(desc(ReleaseTask.created_at))))


@app.post("/api/v1/tasks", response_model=TaskOut, status_code=201)
def create_task(payload: TaskIn, db: Session = Depends(get_db)):
    row = ReleaseTask(**payload.model_dump(), created_at=datetime.now(timezone.utc))
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@app.patch("/api/v1/tasks/{task_id}", response_model=TaskOut)
def update_task_status(task_id: int, payload: TaskStatusUpdate, db: Session = Depends(get_db)):
    row = db.scalar(select(ReleaseTask).where(ReleaseTask.id == task_id))
    if row is None:
        raise HTTPException(status_code=404, detail="Task not found")
    row.status = payload.status
    db.commit()
    db.refresh(row)
    return row


@app.get("/api/v1/metrics", response_model=list[MetricOut])
def list_metrics(db: Session = Depends(get_db)):
    return list(db.scalars(select(CloudMetric).order_by(desc(CloudMetric.recorded_at)).limit(50)))


@app.post("/api/v1/metrics", response_model=MetricOut, status_code=201)
def record_metric(payload: MetricIn, db: Session = Depends(get_db)):
    status_flag = classify_metric(payload.cpu_pct, payload.memory_pct, payload.daily_cost_usd)
    row = CloudMetric(
        **payload.model_dump(),
        alert_status=status_flag,
        recorded_at=datetime.now(timezone.utc),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@app.get("/api/v1/overview")
def overview(db: Session = Depends(get_db)):
    tasks = list(db.scalars(select(ReleaseTask)))
    metrics = list(db.scalars(select(CloudMetric).order_by(desc(CloudMetric.recorded_at)).limit(50)))
    return {
        "total_tasks": len(tasks),
        "deployed_tasks": sum(1 for t in tasks if t.status == "deployed"),
        "failed_tasks": sum(1 for t in tasks if t.status == "failed"),
        "critical_alerts": sum(1 for m in metrics if m.alert_status == "critical"),
        "daily_budget_usd": DAILY_BUDGET_USD,
        "latest_cost_usd": metrics[0].daily_cost_usd if metrics else 0.0,
    }
