import os

# Settings reads DATABASE_URL at import time. No test connects to it.
os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://app:app@localhost:5432/app")
