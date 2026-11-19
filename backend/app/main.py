import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session
from app.core.config import settings
from app.routers.audience import router as audience_router
from app.database import get_db
from app.routers.auth import router as auth_router
from app.routers.admin import router as admin_router
from app.routers.segments import router as segments_router
from app.routers.campaigns import router as campaigns_router
from app.routers.templates import router as templates_router
from app.routers.ai import router as ai_router
from app.routers.ai import pipeline_router as campaign_pipeline_router
from app.routers.channels import router as channels_router
from app.routers.sending import router as sending_router
from app.routers.delivery import router as delivery_router
from app.routers.scheduling import router as scheduling_router
from app.services.scheduler import scheduler_loop
from app.routers.engagement import router as engagement_router
from app.routers.webhooks import router as webhooks_router
from app.routers.analytics import router as analytics_router
from app.routers.announcements import router as announcements_router
from app.routers.automation import router as automation_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    scheduler_task = asyncio.create_task(scheduler_loop())
    try:
        yield
    finally:
        scheduler_task.cancel()
        try:
            await scheduler_task
        except asyncio.CancelledError:
            pass

app = FastAPI(
    title="AI-Powered Multilingual Public Awareness and Mass Communication Platform",
    description=(
        "A platform for managing audiences, planning campaigns, "
        "and communicating public awareness messages."
    ),
    version="1.0.0",
    lifespan=lifespan,
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        origin.strip()
        for origin in settings.CORS_ORIGINS.split(",")
        if origin.strip()
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(audience_router)

app.include_router(auth_router)

app.include_router(admin_router)

app.include_router(segments_router)

app.include_router(campaigns_router)

app.include_router(templates_router)

app.include_router(ai_router)

app.include_router(campaign_pipeline_router)

app.include_router(channels_router)

app.include_router(sending_router)

app.include_router(delivery_router)
app.include_router(scheduling_router)
app.include_router(engagement_router)
app.include_router(webhooks_router)
app.include_router(analytics_router)
app.include_router(announcements_router)
app.include_router(automation_router)

@app.get("/")
def home():
    return {
        "message": (
            "Welcome to the Public Awareness and "
            "Mass Communication Platform API"
        )
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "message": "Backend is running successfully",
    }


@app.get("/health/db")
def database_health_check(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))

        return {
            "status": "healthy",
            "database": "connected",
            "message": "PostgreSQL connection is working",
        }

    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail="Database connection failed",
        ) from exc