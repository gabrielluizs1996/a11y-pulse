import os

os.environ.setdefault(
    "DATABASE_URL",
    "postgresql+psycopg://a11ypulse:a11ypulse@localhost:5432/a11ypulse",
)
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")
