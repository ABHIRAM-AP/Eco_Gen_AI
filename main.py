"""
EcoGen-AI — Root Application
=============================
Mounts both layers as FastAPI sub-applications on a single ASGI server:

  /          → Root health check (this file)
  /ingest/*  → Layer 1: Ingestion & Monitoring
  /analytics/* → Layer 2: Analytical Engine
  /optimize/*  → Layer 3: Optimization & Forecasting
  /auth/*    → Authentication & User Management

Run with:
    uv run uvicorn main:root_app --reload --port 8000
or:
    python main.py
"""

from pathlib import Path
import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from starlette.responses import FileResponse
from starlette.staticfiles import StaticFiles

# Load environment variables (.env)
load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
FRONTEND_DIR = BASE_DIR / "frontend" / "dist"

from src.ingestion_layer.main import app as ingestion_app
from src.analytical_engine.main import app as analytics_app
from src.optimization_layer.api import app as optimization_app
from src.auth.main import auth_app

# Root application
root_app = FastAPI(
    title="EcoGen-AI Platform",
    description=(
        "Unified entry point for the EcoGen-AI carbon footprint platform.\n\n"
        "| Path | Layer | Role |\n"
        "|---|---|---|\n"
        "| `/dashboard` | UI | Interactive Executive Dashboard |\n"
        "| `/ingest` | Layer 1 | Ingestion & Monitoring |\n"
        "| `/analytics` | Layer 2 | Analytical Engine (kWh, gCO2eq) |\n"
        "| `/optimize` | Layer 3 | Optimization & Forecasting (carbon, latency/energy) |\n"
        "| `/auth` | Auth | JWT Authentication & User Management |\n"
    ),
    version="3.0.0",
)

# Enable CORS for local development and multi-origin requests
root_app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def root_health():
    """Platform-wide health check. Lists all mounted sub-applications."""
    return {
        "platform": "EcoGen-AI",
        "status": "operational",
        "dashboard": "/dashboard",
        "layers": {
            "layer1_ingestion": {
                "mount": "/ingest",
                "docs": "/ingest/docs",
                "description": "Intercepts LLM calls and logs runtime, tokens, power draw.",
            },
            "layer2_analytics": {
                "mount": "/analytics",
                "docs": "/analytics/docs",
                "description": "Computes kWh, gCO2eq, benchmarks, and what-if simulations.",
            },
            "layer3_optimization": {
                "mount": "/optimize",
                "docs": "/optimize/docs",
                "description": "Predicts latency/energy and forecasts 24h regional carbon intensity.",
            },
        },
        "auth": {
            "mount": "/auth",
            "endpoints": ["/auth/login", "/auth/me", "/auth/verify", "/auth/register"],
        },
    }


@root_app.get("/dashboard", tags=["Dashboard"])
def get_dashboard():
    """Serves the interactive EcoGen-AI executive frontend dashboard (React build)."""
    index = FRONTEND_DIR / "index.html"
    if not index.exists():
        raise HTTPException(status_code=404, detail="Frontend not built. Run `npm run build` in /frontend.")
    return FileResponse(index)


@root_app.get("/", tags=["Dashboard & Health"])
def root_endpoint(request: Request):
    """
    Platform entry point:
    - In web browsers (Accept: text/html): renders the interactive dashboard.
    - In API clients / test suites (Accept: application/json or */*): returns health JSON.
    """
    accept = request.headers.get("accept", "")
    if "text/html" in accept:
        index = FRONTEND_DIR / "index.html"
        if index.exists():
            return FileResponse(index)
        return root_health()
    return root_health()


# Mount SPA assets & sub-applications
if FRONTEND_DIR.exists():
    root_app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIR / "assets")), name="assets")


root_app.mount("/auth", auth_app)
root_app.mount("/ingest", ingestion_app)
root_app.mount("/analytics", analytics_app)
root_app.mount("/optimize", optimization_app)


@root_app.get("/{full_path:path}", tags=["Dashboard SPA"])
def spa_fallback(full_path: str, request: Request):
    """SPA catch-all: serve index.html for client-side routes, 404 for other files."""
    accept = request.headers.get("accept", "")
    if "text/html" in accept:
        index = FRONTEND_DIR / "index.html"
        if index.exists():
            return FileResponse(index)
    return root_health()


if __name__ == "__main__":
    uvicorn.run("main:root_app", host="0.0.0.0", port=8000, reload=True)