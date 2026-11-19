from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session
from app.routers.audience import router as audience_router
from app.database import get_db
from app.routers.auth import router as auth_router
from app.routers.admin import router as admin_router
from app.routers.segments import router as segments_router
from app.routers.campaigns import router as campaigns_router
from app.routers.templates import router as templates_router
from app.routers.ai import router as ai_router
from app.routers.ai import pipeline_router as campaign_pipeline_router


app = FastAPI(
    title="AI-Powered Multilingual Public Awareness and Mass Communication Platform",
    description=(
        "A platform for managing audiences, planning campaigns, "
        "and communicating public awareness messages."
    ),
    version="1.0.0",
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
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