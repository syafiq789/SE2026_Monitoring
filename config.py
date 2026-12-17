"""
Konfigurasi Sistem SE2026 Monitoring BPS Banyuwangi

File ini mengatur seluruh variabel konfigurasi aplikasi:
1. Membaca variabel lingkungan dari file .env (database, secret key, port).
2. Menentukan URI koneksi database (MySQL / MariaDB / SQLite).
3. Menggunakan database persisten dan direktori file sementara pada Vercel.
"""

import importlib.util
import os
from datetime import timedelta
from pathlib import Path
from urllib.parse import quote_plus

from dotenv import load_dotenv


# =========================================================
# Folder utama project
# =========================================================
BASE_DIR = Path(__file__).resolve().parent
ENV_FILE = BASE_DIR / ".env"
# Deployment environment takes precedence over optional local .env values.
load_dotenv(ENV_FILE, override=False)


def env_bool(name: str, default: bool = False) -> bool:
    """
    Membaca nilai boolean dari file .env.

    Contoh nilai yang dianggap True:
    true, 1, yes, on
    """
    value = os.getenv(name)

    if value is None:
        return default

    return value.strip().lower() in {
        "true",
        "1",
        "yes",
        "on",
    }


DATABASE_ENV_KEYS = (
    "DATABASE_URL",
    "POSTGRES_URL",
    "POSTGRES_URL_NON_POOLING",
    "POSTGRES_PRISMA_URL",
    "MYSQL_URL",
)


def clean_env_value(value: str | None) -> str:
    """
    Membersihkan spasi dan tanda kutip pembungkus yang kadang terbawa saat menyalin env var.
    """
    if not value:
        return ""
    cleaned = value.strip()
    if len(cleaned) >= 2 and cleaned[0] == cleaned[-1] and cleaned[0] in {'"', "'"}:
        cleaned = cleaned[1:-1].strip()
    return cleaned


def get_external_database_url() -> str:
    """
    Membaca URL database eksternal dari variabel lingkungan standar maupun integrasi Vercel.
    """
    for key in DATABASE_ENV_KEYS:
        value = clean_env_value(os.getenv(key))
        if value:
            return value
    return ""


def normalize_database_url(database_url: str) -> str:
    """
    Menyesuaikan format DATABASE_URL agar cocok dengan SQLAlchemy.
    """

    database_url = clean_env_value(database_url)

    # Beberapa layanan memakai mysql://
    if database_url.startswith("mysql://"):
        database_url = database_url.replace(
            "mysql://",
            "mysql+pymysql://",
            1,
        )

    # PostgreSQL: pilih psycopg v3 (mendukung penuh Neon channel_binding/SSL) bila tersedia
    pg_scheme = "postgresql+psycopg://" if importlib.util.find_spec("psycopg") else "postgresql://"
    for prefix in (
        "postgresql+psycopg://",
        "postgres+psycopg://",
        "postgresql+psycopg2://",
        "postgresql://",
        "postgres://",
    ):
        if database_url.startswith(prefix):
            database_url = pg_scheme + database_url[len(prefix):]
            break

    return database_url


class Config:
    # =====================================================
    # Konfigurasi utama Flask
    # =====================================================
    SECRET_KEY = clean_env_value(os.getenv("SECRET_KEY", ""))

    DEBUG = env_bool("DEBUG", False)
    IS_VERCEL = bool(os.getenv("VERCEL"))

    # =====================================================
    # Konfigurasi database MySQL lokal / Cloud Vercel
    # =====================================================
    DB_HOST = os.getenv(
        "DB_HOST",
        "127.0.0.1",
    ).strip()

    DB_PORT = os.getenv(
        "DB_PORT",
        "3306",
    ).strip()

    DB_NAME = os.getenv(
        "DB_NAME",
        "se2026_monitoring",
    ).strip()

    DB_USER = os.getenv(
        "DB_USER",
        "root",
    ).strip()

    DB_PASSWORD = os.getenv(
        "DB_PASSWORD",
        "",
    )

    encoded_user = quote_plus(DB_USER)
    encoded_password = quote_plus(DB_PASSWORD)

    DEFAULT_DATABASE_URL = (
        f"mysql+pymysql://{encoded_user}:{encoded_password}"
        f"@{DB_HOST}:{DB_PORT}/{DB_NAME}?charset=utf8mb4"
    )

    DATABASE_URL = normalize_database_url(
        get_external_database_url() or DEFAULT_DATABASE_URL
    )

    SQLALCHEMY_DATABASE_URI = DATABASE_URL
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # =====================================================
    # Pengaturan koneksi database
    # =====================================================
    if DATABASE_URL.startswith("sqlite"):
        SQLALCHEMY_ENGINE_OPTIONS = {}
    elif DATABASE_URL.startswith(
        (
            "mysql://",
            "mysql+pymysql://",
        )
    ):
        SQLALCHEMY_ENGINE_OPTIONS = {
            "pool_pre_ping": True,
            "pool_recycle": 280,
            "pool_timeout": 30,
            "connect_args": {
                "connect_timeout": 10,
            },
        }
    else:
        SQLALCHEMY_ENGINE_OPTIONS = {
            "pool_pre_ping": True,
            "pool_recycle": 280,
            "pool_timeout": 30,
        }
        if "connect_timeout=" not in DATABASE_URL:
            SQLALCHEMY_ENGINE_OPTIONS["connect_args"] = {
                "connect_timeout": 10,
            }

    DATABASE_ENGINE_OPTIONS = SQLALCHEMY_ENGINE_OPTIONS

    # =====================================================
    # Folder upload dan export (Gunakan /tmp di Vercel)
    # =====================================================
    _STORAGE_ROOT = Path("/tmp") if IS_VERCEL else BASE_DIR

    UPLOAD_FOLDER = str(
        _STORAGE_ROOT / os.getenv(
            "UPLOAD_FOLDER",
            "uploads",
        )
    )

    EXPORT_FOLDER = str(
        _STORAGE_ROOT / os.getenv(
            "EXPORT_FOLDER",
            "exports",
        )
    )

    MAX_CONTENT_LENGTH = int(
        os.getenv(
            "MAX_CONTENT_LENGTH",
            str(32 * 1024 * 1024),
        )
    )

    # =====================================================
    # Konfigurasi session login Flask
    # =====================================================
    SESSION_COOKIE_NAME = os.getenv(
        "SESSION_COOKIE_NAME",
        "se2026_session",
    ).strip()

    SESSION_COOKIE_HTTPONLY = True

    SESSION_COOKIE_SECURE = env_bool(
        "SESSION_COOKIE_SECURE",
        False,
    )

    SESSION_COOKIE_SAMESITE = os.getenv(
        "SESSION_COOKIE_SAMESITE",
        "Lax",
    ).strip()

    SESSION_COOKIE_DOMAIN = None
    SESSION_COOKIE_PATH = "/"

    PERMANENT_SESSION_LIFETIME = timedelta(
        hours=int(
            os.getenv(
                "SESSION_LIFETIME_HOURS",
                "8",
            )
        )
    )

    SESSION_REFRESH_EACH_REQUEST = True
    ALLOW_PUBLIC_REGISTER = env_bool("ALLOW_PUBLIC_REGISTER", True)
