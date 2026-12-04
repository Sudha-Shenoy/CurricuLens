"""
CurricuLens Configuration Module
Loads application configuration, CORS origins, security settings, and configurable persistent storage paths.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Locate backend root directory
BASE_DIR = Path(__file__).resolve().parent.parent

# Load environment variables from .env if present
env_file = BASE_DIR / ".env"
if env_file.exists():
    load_dotenv(dotenv_path=env_file)
else:
    load_dotenv()


PRODUCTION_FRONTEND_ORIGIN = "https://curriculens.onrender.com"


def _resolve_cors_origins(
    raw_cors: str,
    required_origins: list[str] | None = None,
) -> list[str]:
    """Parses comma-separated CORS origins cleanly and strips unsafe wildcards for credentialed requests."""
    origins: list[str] = []
    for origin in (raw_cors or "").split(","):
        cleaned = origin.strip().rstrip("/")
        if not cleaned or cleaned == "*":
            continue
        if cleaned not in origins:
            origins.append(cleaned)
    for req in required_origins or []:
        cleaned_req = req.strip().rstrip("/")
        if cleaned_req and cleaned_req != "*" and cleaned_req not in origins:
            origins.append(cleaned_req)
    return origins


def resolve_data_dir() -> Path:
    """Resolves persistent data directory from CURRICULENS_DATA_DIR or defaults to backend/data."""
    configured = (os.getenv("CURRICULENS_DATA_DIR") or "").strip()
    if configured:
        data_path = Path(configured).expanduser().resolve()
    else:
        data_path = (BASE_DIR / "data").resolve()
    data_path.mkdir(parents=True, exist_ok=True)
    return data_path


class Settings:
    """Application settings with environment variable fallback."""

    APP_NAME: str = os.getenv("APP_NAME", "CurricuLens")
    APP_TITLE: str = "AI-Powered Curriculum Intelligence & Syllabus Evaluation System"
    APP_VERSION: str = "0.1.0"
    APP_ENV: str = os.getenv("APP_ENV", "development").strip().lower()
    IS_PRODUCTION: bool = APP_ENV == "production"

    DEBUG: bool = os.getenv(
        "DEBUG",
        "false" if APP_ENV == "production" else "true",
    ).lower() in ("true", "1", "yes")

    ENABLE_API_DOCS: bool = os.getenv(
        "ENABLE_API_DOCS",
        "false" if APP_ENV == "production" else "true",
    ).lower() in ("true", "1", "yes")

    # Neural SentenceTransformer (~530 MB RSS) exceeds Render Free Tier 512 MB RAM;
    # default to lightweight semantic fallback in production unless explicitly enabled.
    ENABLE_NEURAL_EMBEDDINGS: bool = os.getenv(
        "ENABLE_NEURAL_EMBEDDINGS",
        "false" if APP_ENV == "production" else "true",
    ).lower() in ("true", "1", "yes")

    HOST: str = os.getenv("HOST", "127.0.0.1")
    PORT: int = int(os.getenv("PORT", "8001"))

    SESSION_TTL_HOURS: int = max(1, int(os.getenv("SESSION_TTL_HOURS", "24")))

    # Configurable persistent storage root
    DATA_DIR: Path = resolve_data_dir()

    # CORS configuration (explicit origins only; never wildcard '*' with credentials)
    _default_cors = (
        PRODUCTION_FRONTEND_ORIGIN
        if APP_ENV == "production"
        else f"http://localhost:5173,http://127.0.0.1:5173,http://localhost:5174,http://127.0.0.1:5174,{PRODUCTION_FRONTEND_ORIGIN}"
    )
    _raw_cors = os.getenv("CORS_ORIGINS") or _default_cors
    CORS_ORIGINS: list[str] = _resolve_cors_origins(
        _raw_cors,
        required_origins=[PRODUCTION_FRONTEND_ORIGIN],
    )


settings = Settings()
