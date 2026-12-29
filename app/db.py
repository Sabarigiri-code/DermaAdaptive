import os
from dotenv import load_dotenv
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import declarative_base, sessionmaker

load_dotenv()

DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = os.getenv("DB_PORT", "3306")
DB_NAME = os.getenv("DB_NAME", "skincare_db")
DB_USER = os.getenv("DB_USER", "root")
DB_PASSWORD = os.getenv("DB_PASSWORD", "root")

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    f"mysql+pymysql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}?charset=utf8mb4"
)

# Use SQLite fallback if MySQL is unreachable or during test environments
try:
    engine = create_engine(
        DATABASE_URL,
        pool_pre_ping=True,
        pool_recycle=3600,
        pool_size=10,
        max_overflow=20
    )
except Exception:
    engine = create_engine("sqlite:///./skincare.db", connect_args={"check_same_thread": False})

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def ensure_auth_schema(target_engine=None):
    """Safely add new authentication columns to existing databases without data loss."""
    eng = target_engine or engine
    Base.metadata.create_all(bind=eng)
    inspector = inspect(eng)
    if "users" not in inspector.get_table_names():
        return

    existing_cols = {col["name"] for col in inspector.get_columns("users")}
    dialect = eng.dialect.name
    bool_false = "0" if dialect == "sqlite" else "FALSE"

    migrations = [
        ("first_name", "VARCHAR(60)"),
        ("last_name", "VARCHAR(60)"),
        ("country_code", "VARCHAR(10)"),
        ("mobile_number", "VARCHAR(30)"),
        ("email_verified", f"BOOLEAN NOT NULL DEFAULT {bool_false}"),
        ("email_updates_opt_in", f"BOOLEAN NOT NULL DEFAULT {bool_false}"),
        ("terms_accepted", f"BOOLEAN NOT NULL DEFAULT {bool_false}"),
        ("terms_accepted_at", "DATETIME"),
        ("auth_provider", "VARCHAR(30) NOT NULL DEFAULT 'local'"),
        ("google_sub", "VARCHAR(128)"),
        ("avatar_url", "VARCHAR(500)"),
    ]

    with eng.begin() as conn:
        for col_name, col_def in migrations:
            if col_name not in existing_cols:
                conn.execute(text(f"ALTER TABLE users ADD COLUMN {col_name} {col_def}"))
        if dialect == "sqlite":
            conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS ix_users_google_sub ON users (google_sub)"))
