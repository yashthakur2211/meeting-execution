"""Application settings loaded from environment variables."""

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All runtime configuration sourced from the environment / .env file."""

    model_config = SettingsConfigDict(
        # Works whether invoked from the project root or from backend/
        env_file=("backend/.env", ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── Application ────────────────────────────────────────────────────────
    ENV: str = "development"
    # No default — app will fail to start if SECRET_KEY is not set in the environment
    SECRET_KEY: str
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    FRONTEND_URL: str = "http://localhost:5173"
    TASK_TOKEN_EXPIRY_DAYS: int = 7

    @field_validator("SECRET_KEY")
    @classmethod
    def secret_key_must_be_strong(cls, v: str) -> str:
        if len(v) < 32:
            raise ValueError(
                'SECRET_KEY must be at least 32 characters. Generate one with: python -c "import secrets; print(secrets.token_hex(32))"'
            )
        return v

    # ── Database ───────────────────────────────────────────────────────────
    # Option A — single URL (simple passwords only, no special chars like @)
    DATABASE_URL: str = (
        "postgresql+asyncpg://postgres:postgres@localhost:5432/meeting_platform"
    )

    # Option B — individual components (recommended for Azure / passwords with
    # special characters such as @, #, etc. — no URL encoding required)
    DB_HOST: str = ""
    DB_PORT: int = 5432
    DB_USER: str = ""
    DB_PASSWORD: str = ""
    DB_NAME: str = "meeting_platform"

    @property
    def safe_database_url(self):
        """Return a SQLAlchemy URL object (or plain string for local dev).

        Returns a URL *object* — not a string — when DB_HOST is set so that
        special characters in the password (!, @, #, etc.) are never
        percent-encoded and then potentially mis-decoded by asyncpg.
        SQLAlchemy's create_async_engine() accepts both str and URL objects.
        """
        if self.DB_HOST:
            from sqlalchemy.engine import URL

            return URL.create(
                drivername="postgresql+asyncpg",
                username=self.DB_USER,
                password=self.DB_PASSWORD,
                host=self.DB_HOST,
                port=self.DB_PORT,
                database=self.DB_NAME,
            )
        return self.DATABASE_URL

    # ── Redis / Celery ─────────────────────────────────────────────────────
    REDIS_URL: str = "redis://localhost:6379/0"

    # ── Firebase ───────────────────────────────────────────────────────────
    # Same value as VITE_FIREBASE_API_KEY in the frontend .env.local
    FIREBASE_WEB_API_KEY: str = ""

    # ── Azure Speech ───────────────────────────────────────────────────────
    AZURE_SPEECH_KEY: str = ""
    AZURE_SPEECH_REGION: str = "eastus"

    # ── Azure OpenAI ───────────────────────────────────────────────────────
    AZURE_OPENAI_ENDPOINT: str = ""
    AZURE_OPENAI_KEY: str = ""
    AZURE_OPENAI_DEPLOYMENT: str = "gpt-4.1"
    AZURE_OPENAI_API_VERSION: str = "2024-12-01-preview"

    # ── Azure Blob Storage ─────────────────────────────────────────────────
    AZURE_STORAGE_CONNECTION_STRING: str = ""
    AZURE_STORAGE_CONTAINER: str = "recordings"

    # ── Email ──────────────────────────────────────────────────────────────
    # Azure Communication Services (primary)
    AZURE_COMMUNICATION_CONNECTION_STRING: str = ""
    AZURE_COMMUNICATION_SENDER: str = ""  # e.g. DoNotReply@<your-domain>.azurecomm.net

    SENDGRID_API_KEY: str = ""
    RESEND_API_KEY: str = ""
    EMAIL_FROM: str = "noreply@meetingplatform.com"

    # ── Azure Durable Functions ────────────────────────────────────────────
    # Base URL of the Azure Functions app.  Locally this is the Functions
    # host (default port 7071).  In production set to the Functions app URL.
    AZURE_FUNCTIONS_BASE_URL: str = "http://localhost:7071"
    # Optional function key for production (set AZURE_FUNCTIONS_KEY in .env)
    AZURE_FUNCTIONS_KEY: str = ""
    EMAIL_FROM_NAME: str = "Meeting Platform"

    # SMTP (MailHog/Mailpit for local dev; also used as final fallback)
    SMTP_HOST: str = "localhost"
    SMTP_PORT: int = 1025
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_TLS: bool = False

    # ── Calendar OAuth — Google ────────────────────────────────────────────
    # Obtain from https://console.cloud.google.com → APIs & Services → Credentials
    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""

    # ── Calendar OAuth — Microsoft ─────────────────────────────────────────
    # Obtain from https://portal.azure.com → App registrations
    MICROSOFT_CLIENT_ID: str = ""
    MICROSOFT_CLIENT_SECRET: str = ""

    # ── Backend public URL (used to build OAuth redirect_uri) ─────────────
    # In production set this to e.g. https://api.yourdomain.com
    BACKEND_URL: str = "http://localhost:8000"

    # ── Computed properties ────────────────────────────────────────────────
    @property
    def is_production(self) -> bool:
        return self.ENV == "production"

    @property
    def celery_broker_url(self) -> str:
        return self.REDIS_URL

    @property
    def celery_result_backend(self) -> str:
        return self.REDIS_URL

    @field_validator("DATABASE_URL")
    @classmethod
    def validate_database_url(cls, v: str) -> str:
        if not v.startswith(("postgresql+asyncpg://", "postgresql://", "sqlite")):
            raise ValueError("DATABASE_URL must be a PostgreSQL or SQLite URL")
        return v


# Module-level singleton — import this everywhere
settings = Settings()
