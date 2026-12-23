"""FastAPI application entry point.

Run from the project root:
    python -m uvicorn backend.app.main:app --reload
"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from backend.app.config import settings
from backend.app.database import SessionLocal, init_db
from backend.app.routes import alerts, analysis, datasets, diseases, records, regions, system
from backend.app.services import seed

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("pews")


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    if settings.auto_seed:
        db = SessionLocal()
        try:
            result = seed.seed_if_empty(db)
            log.info("Startup seed result: %s", result)
        except Exception:  # noqa: BLE001 - never block startup; the UI shows empty states
            log.exception("Automatic seeding failed; the API will start with the existing data.")
        finally:
            db.close()
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "Research-oriented decision-support prototype for infectious-disease surveillance. "
        "It does NOT diagnose disease or predict a pandemic with certainty. Bundled sample data is simulated."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

for r in (system.router, regions.router, diseases.router, records.router, analysis.router,
          alerts.router, datasets.router):
    app.include_router(r)


@app.exception_handler(RequestValidationError)
async def validation_handler(_: Request, exc: RequestValidationError):
    errors = [
        {"field": ".".join(str(p) for p in e["loc"] if p != "body"), "message": e["msg"]}
        for e in exc.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": "Validation failed.", "errors": errors})


@app.exception_handler(SQLAlchemyError)
async def db_handler(_: Request, exc: SQLAlchemyError):
    log.exception("Database error")
    return JSONResponse(status_code=500, content={"detail": "A database error occurred."})


@app.exception_handler(Exception)
async def unhandled_handler(_: Request, exc: Exception):
    log.exception("Unhandled error")
    return JSONResponse(status_code=500, content={"detail": "Internal server error."})
# --------------------------------------------------
# Homepage Endpoint
# --------------------------------------------------

@app.get("/", tags=["System"])
async def home():
    return {
        "message": "Pandemic Early Warning System API",
        "status": "online",
        "documentation": "/docs",
        "health": "/health"
    }


# --------------------------------------------------
# Health Check Endpoint
# --------------------------------------------------

@app.get("/health", tags=["System"])
async def health():
    return {
        "status": "healthy",
        "service": "Pandemic Early Warning System"
    }
