from contextlib import asynccontextmanager
from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session
from app.core.config import get_settings
from app.database.session import get_db
from app.database.seed import init_and_seed
from app.routers import (
    admin_system,
    auth,
    colleges,
    drives,
    exams,
    interviews,
    questions,
    results,
    security,
    student_exams,
    students,
    ws,
)
from app.services.websocket_manager import ws_manager

settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    if settings.REDIS_URL:
        await ws_manager.start(settings.REDIS_URL)
    if settings.AUTO_SEED_ON_STARTUP:
        try:
            init_and_seed()
        except Exception as exc:
            print(f"[Diaspark Hiring] Startup DB init/seed skipped or deferred: {exc}")
    try:
        yield
    finally:
        if settings.REDIS_URL:
            await ws_manager.stop()


app = FastAPI(
    title="Diaspark Hiring API",
    description="Online Recruitment, Aptitude & Interview Management System for Diaspark Pvt. Ltd.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(colleges.router)
app.include_router(students.router)
app.include_router(drives.router)
app.include_router(questions.router)
app.include_router(exams.router)
app.include_router(student_exams.router)
app.include_router(results.router)
app.include_router(interviews.router)
app.include_router(security.router)
app.include_router(admin_system.router)
app.include_router(ws.router)


@app.get("/api/health", tags=["Health"])
def health_check():
    return {"status": "ok", "product": "Diaspark Hiring"}


@app.get("/api/ready", tags=["Health"])
def readiness_check(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ready", "product": "Diaspark Hiring"}
