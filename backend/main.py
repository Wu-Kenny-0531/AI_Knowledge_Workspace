import os
from pathlib import Path
import uvicorn
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from app.core.config import settings
from app.db.init_db import init_database
from app.api.v1.documents import router as documents_router
from app.api.v1.tools import router as tools_router
from app.api.v1.tasks import router as tasks_router
from app.api.v1.results import router as results_router
from app.api.v1.settings import router as settings_router

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initialize DB on startup
    await init_database()
    # Synchronize physical files in backend/storage/uploads with SQLite database
    from app.db.sync import sync_storage_folder
    sync_result = await sync_storage_folder()
    print(f"[Lifespan Startup] Storage sync complete: {sync_result}")
    # Populate bundled sample docs & demo result if starting on a fresh cloud/empty DB
    from app.db.seed_demo import seed_demo_if_empty
    await seed_demo_if_empty()
    yield

app = FastAPI(
    title=settings.APP_NAME,
    description="Backend API for AI Knowledge Workspace (AI 個人知識工作站)",
    version="0.1.0",
    lifespan=lifespan
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register API routers
app.include_router(documents_router, prefix=settings.API_V1_STR)
app.include_router(tools_router, prefix=settings.API_V1_STR)
app.include_router(tasks_router, prefix=settings.API_V1_STR)
app.include_router(results_router, prefix=settings.API_V1_STR)
app.include_router(settings_router, prefix=settings.API_V1_STR)

@app.get("/api/health", tags=["Health"])
async def health_check():
    return {
        "status": "healthy",
        "app_name": settings.APP_NAME,
        "version": "0.1.0",
        "database": "sqlite_connected",
        "llm_provider": settings.LLM_PROVIDER
    }

# Mount Frontend static build if available
frontend_dist = Path(__file__).resolve().parent.parent / "frontend" / "dist"
if frontend_dist.exists() and (frontend_dist / "index.html").exists():
    app.mount("/", StaticFiles(directory=str(frontend_dist), html=True), name="frontend")

if __name__ == "__main__":
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
