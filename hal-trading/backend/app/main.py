# backend/app/main.py
import os
import sys
import asyncio
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# ---- Windows event-loop fix (Python 3.11+ / 3.12 / 3.13 safe) ----
if sys.platform.startswith("win"):
    try:
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    except Exception:
        pass

APP_TITLE = "HAL Trading API"
APP_VERSION = "1.0.0"

def create_app() -> FastAPI:
    app = FastAPI(
        title=APP_TITLE,
        version=APP_VERSION,
        openapi_url="/openapi.json",
        docs_url="/docs",
        redoc_url="/redoc",
    )

    # CORS (adjust frontend URL if you have a different port)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://localhost:5173", "http://localhost:3000", "http://127.0.0.1:3000"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Lightweight health endpoints that never touch external services
    @app.get("/", tags=["health"])
    def root():
        return {"ok": True, "app": APP_TITLE, "version": APP_VERSION}

    @app.get("/healthz", tags=["health"])
    def healthz():
        return {"ok": True}

    # IMPORTANT: As  import heavy modules AFTER app is created
    # so if something is slow or problematic, at least health routes work.
    from .api.routes import router as api_router
    app.include_router(api_router, prefix="/api")

    return app

app = create_app()
