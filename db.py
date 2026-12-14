
import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, URL
from sqlalchemy.orm import sessionmaker, declarative_base


# Project directory
BASE_DIR = Path(__file__).resolve().parent

# Load environment variables
load_dotenv(BASE_DIR / ".env")


# Read database configuration
DB_USER = os.getenv("DB_USER")
DB_PASSWORD = os.getenv("DB_PASSWORD")
DB_HOST = os.getenv("DB_HOST")
DB_PORT = int(os.getenv("DB_PORT", "4000"))
DB_NAME = os.getenv("DB_NAME", "test")

# SSL certificate
ssl_ca_path = Path(
    os.getenv(
        "DB_SSL_CA",
        str(BASE_DIR / "certs" / "isrgrootx1.pem")
    )
)

if not all([DB_USER, DB_PASSWORD, DB_HOST, DB_NAME]):
    raise RuntimeError(
        "Database configuration missing. Check your .env file."
    )

if not ssl_ca_path.is_absolute():
    ssl_ca_path = BASE_DIR / ssl_ca_path

if not ssl_ca_path.exists():
    raise FileNotFoundError(
        f"Database SSL certificate not found: {ssl_ca_path}"
    )


# Build database URL safely
DATABASE_URL = URL.create(
    drivername="mysql+pymysql",
    username=DB_USER,
    password=DB_PASSWORD,
    host=DB_HOST,
    port=DB_PORT,
    database=DB_NAME
)


# Database engine
engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    connect_args={
        "ssl_ca": str(ssl_ca_path)
    }
)


# SQLAlchemy session
SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False
)


# Base model
Base = declarative_base()


print("Database configuration loaded successfully.")
