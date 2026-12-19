import os
from pathlib import Path
from pydantic_settings import BaseSettings

BASE_DIR = Path(__file__).resolve().parent.parent.parent

class Settings(BaseSettings):
    APP_NAME: str = "AI Knowledge Workspace"
    DEBUG: bool = True
    API_V1_STR: str = "/api/v1"
    
    # Storage and Database paths - always anchor to backend/storage
    STORAGE_DIR: Path = BASE_DIR / "storage"
    UPLOAD_DIR: Path = BASE_DIR / "storage" / "uploads"
    DATABASE_URL: str = f"sqlite+aiosqlite:///{BASE_DIR.as_posix()}/storage/workspace.db"
    
    # LLM Settings
    LLM_PROVIDER: str = "mock"
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o-mini"
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "llama3.2"

    # CORS
    CORS_ORIGINS: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
    ]

    class Config:
        env_file = [str(BASE_DIR / ".env"), str(BASE_DIR.parent / ".env")]
        extra = "ignore"

settings = Settings()

render_url = os.getenv("RENDER_EXTERNAL_URL", "").strip()
if render_url and render_url not in settings.CORS_ORIGINS:
    settings.CORS_ORIGINS.append(render_url)

# Sync loaded settings to os.environ so all libraries and sub-modules see them
if settings.GEMINI_API_KEY and not os.getenv("GEMINI_API_KEY"):
    os.environ["GEMINI_API_KEY"] = settings.GEMINI_API_KEY
if settings.LLM_PROVIDER and not os.getenv("LLM_PROVIDER"):
    os.environ["LLM_PROVIDER"] = settings.LLM_PROVIDER
if settings.GEMINI_MODEL and not os.getenv("GEMINI_MODEL"):
    os.environ["GEMINI_MODEL"] = settings.GEMINI_MODEL
if settings.OPENAI_API_KEY and not os.getenv("OPENAI_API_KEY"):
    os.environ["OPENAI_API_KEY"] = settings.OPENAI_API_KEY
if settings.OPENAI_MODEL and not os.getenv("OPENAI_MODEL"):
    os.environ["OPENAI_MODEL"] = settings.OPENAI_MODEL

# Force resolve paths to absolute under backend/storage if relative paths were passed
if not settings.STORAGE_DIR.is_absolute():
    settings.STORAGE_DIR = (BASE_DIR / settings.STORAGE_DIR).resolve()
if not settings.UPLOAD_DIR.is_absolute():
    settings.UPLOAD_DIR = (BASE_DIR / "storage" / "uploads").resolve()

# Ensure directories exist
os.makedirs(settings.STORAGE_DIR, exist_ok=True)
os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
