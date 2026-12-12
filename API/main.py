from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
import uvicorn

from app.config import get_settings
from app.database import init_postgres_schema
from app.routers import (
    auth,
    barcode_correction,
    copy_workflow,
    dashboard,
    health,
    masters,
    project_barcodes,
    project_reports,
    projects,
)

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initialize PostgreSQL schema & indexes cleanly if database is reachable
    try:
        init_postgres_schema()
        print(f"[ANANDA] Connected to PostgreSQL ({settings.PG_HOST}:{settings.PG_PORT}/{settings.PG_DATABASE})")
    except Exception as exc:
        print(f"[ANANDA WARNING] Could not initialize PostgreSQL schema at startup: {exc}")
    print(f"[ANANDA] Swagger UI ready at: http://localhost:{settings.API_PORT}/docs")
    print(f"[ANANDA] Health Check at:  http://localhost:{settings.API_PORT}/api/health")
    yield


app = FastAPI(
    title="ANANDA Exam & Barcode Correction API",
    description="Python + FastAPI + PostgreSQL backend for ANANDA",
    version="2.0.0",
    lifespan=lifespan,
)

# Enable CORS matching ASP.NET AllowAll policy
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Case-insensitive route prefix normalization (matches ASP.NET routing behavior)
@app.middleware("http")
async def normalize_route_casing(request: Request, call_next):
    path = request.scope.get("path", "")
    lower = path.lower()
    if lower.startswith("/api/barcodecorrection"):
        request.scope["path"] = "/api/BarcodeCorrection" + path[len("/api/barcodecorrection"):]
    elif lower.startswith("/api/auth"):
        request.scope["path"] = "/api/auth" + path[len("/api/auth"):]
    elif lower.startswith("/api/health"):
        request.scope["path"] = "/api/health" + path[len("/api/health"):]
    elif lower.startswith("/api/dashboard"):
        request.scope["path"] = "/api/dashboard" + path[len("/api/dashboard"):]
    elif lower.startswith("/api/masters"):
        request.scope["path"] = "/api/masters" + path[len("/api/masters"):]
    elif lower.startswith("/api/projects"):
        request.scope["path"] = "/api/projects" + path[len("/api/projects"):]
    return await call_next(request)


app.include_router(auth.router)
app.include_router(health.router)
app.include_router(dashboard.router)
app.include_router(barcode_correction.router)
app.include_router(masters.router)
app.include_router(projects.router)
app.include_router(copy_workflow.router)
app.include_router(project_barcodes.router)
app.include_router(project_reports.router)


@app.get("/", include_in_schema=False)
@app.get("/swagger", include_in_schema=False)
def root_redirect():
    return RedirectResponse(url="/docs")


if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host=settings.API_HOST,
        port=settings.API_PORT,
        reload=False,
    )
