from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import func, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import FlexibleTask, TaskStatus, TriageLog, TriageReason
from app.schemas import (
    BalancePointsResponse,
    FlexibleTaskCreate,
    FlexibleTaskResponse,
    FlexibleTaskUpdate,
    TriageLogCreate,
    TriageLogResponse,
    TriageLogUpdate,
)


app = FastAPI(title="Adaptive Task & Triage Tracker API", version="0.1.0")
STATIC_DIR = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/", include_in_schema=False)
def dashboard() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/ready")
def readiness(db: Session = Depends(get_db)) -> dict[str, str]:
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="PostgreSQL is unavailable",
        ) from exc
    return {"status": "ready", "database": "ok"}


@app.post("/tasks", response_model=FlexibleTaskResponse, status_code=status.HTTP_201_CREATED)
def create_task(payload: FlexibleTaskCreate, db: Session = Depends(get_db)) -> FlexibleTask:
    task = FlexibleTask(**payload.model_dump())
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


@app.get("/tasks", response_model=list[FlexibleTaskResponse])
def list_tasks(db: Session = Depends(get_db)) -> list[FlexibleTask]:
    return db.query(FlexibleTask).order_by(FlexibleTask.id).all()


@app.get("/tasks/{task_id}", response_model=FlexibleTaskResponse)
def get_task(task_id: int, db: Session = Depends(get_db)) -> FlexibleTask:
    task = db.get(FlexibleTask, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return task


@app.patch("/tasks/{task_id}", response_model=FlexibleTaskResponse)
def update_task(
    task_id: int, payload: FlexibleTaskUpdate, db: Session = Depends(get_db)
) -> FlexibleTask:
    task = db.get(FlexibleTask, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(task, field, value)
    db.commit()
    db.refresh(task)
    return task


@app.delete("/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(task_id: int, db: Session = Depends(get_db)) -> None:
    task = db.get(FlexibleTask, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    db.delete(task)
    db.commit()


@app.post("/triage", response_model=TriageLogResponse, status_code=status.HTTP_201_CREATED)
def create_triage(payload: TriageLogCreate, db: Session = Depends(get_db)) -> TriageLog:
    triage = TriageLog(**payload.model_dump())
    db.add(triage)
    db.commit()
    db.refresh(triage)
    return triage


@app.get("/triage", response_model=list[TriageLogResponse])
def list_triage(db: Session = Depends(get_db)) -> list[TriageLog]:
    return db.query(TriageLog).order_by(TriageLog.id).all()


@app.get("/triage/{triage_id}", response_model=TriageLogResponse)
def get_triage(triage_id: int, db: Session = Depends(get_db)) -> TriageLog:
    triage = db.get(TriageLog, triage_id)
    if triage is None:
        raise HTTPException(status_code=404, detail="Triage log not found")
    return triage


@app.patch("/triage/{triage_id}", response_model=TriageLogResponse)
def update_triage(
    triage_id: int, payload: TriageLogUpdate, db: Session = Depends(get_db)
) -> TriageLog:
    triage = get_triage(triage_id, db)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(triage, field, value)
    db.commit()
    db.refresh(triage)
    return triage


@app.delete("/triage/{triage_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_triage(triage_id: int, db: Session = Depends(get_db)) -> None:
    triage = get_triage(triage_id, db)
    db.delete(triage)
    db.commit()


@app.get("/balance", response_model=BalancePointsResponse)
def balance_points(db: Session = Depends(get_db)) -> BalancePointsResponse:
    completed = db.query(func.count(FlexibleTask.id)).filter(
        FlexibleTask.status == TaskStatus.COMPLETED
    ).scalar()
    pivots = db.query(func.count(TriageLog.id)).filter(
        TriageLog.reason == TriageReason.PIVOT, TriageLog.is_high_value_pivot.is_(True)
    ).scalar()
    completed = completed or 0
    pivots = pivots or 0
    return BalancePointsResponse(
        points=(completed * 10) + (pivots * 25),
        completed_tasks=completed,
        high_value_pivots=pivots,
    )
