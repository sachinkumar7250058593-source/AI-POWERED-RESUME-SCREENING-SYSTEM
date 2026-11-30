import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

load_dotenv(Path(__file__).parent / ".env")

from auth import validate_auth_configuration
from database import initialize_database
from routes.auth import router as auth_router
from routes.analysis import router as analysis_router
from routes.history import router as history_router
from routes.preferences import router as preferences_router
from routes.resume import router as resume_router

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
allowed_origins = [
    origin.strip().rstrip("/")
    for origin in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173",
    ).split(",")
    if origin.strip()
]


@asynccontextmanager
async def lifespan(_: FastAPI):
    validate_auth_configuration()
    initialize_database()
    yield


app = FastAPI(title="ResumeAI API", description="Private, local resume-to-job relevance analysis.", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["*"],
)


@app.middleware("http")
async def enforce_request_origin(request: Request, call_next):
    origin = request.headers.get("origin")
    if (
        request.method in {"POST", "PUT", "PATCH", "DELETE"}
        and origin
        and origin.rstrip("/") not in allowed_origins
    ):
        return JSONResponse(
            status_code=403,
            content={"detail": "Requests from this origin are not allowed."},
        )
    return await call_next(request)


app.include_router(auth_router)
app.include_router(analysis_router)
app.include_router(history_router)
app.include_router(preferences_router)
app.include_router(resume_router)


@app.get("/api/health")
def health():
    return {"status": "ok"}
