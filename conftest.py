import os

# Set required env vars before any app modules are imported during test collection
os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://test:test@localhost:5432/test")
os.environ.setdefault("ANTHROPIC_API_KEY", "test-key")
os.environ.setdefault("APP_KEY", "test")
os.environ.setdefault("APP_SECRET", "test")
os.environ.setdefault("ADZONE_ID", "test")
