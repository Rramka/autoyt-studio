import os
import logging
from logging.handlers import RotatingFileHandler

class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-change-me")

    # DB: Defaults to local SQLite for fast dev; override with Postgres in .env
    DATABASE_URL = os.environ.get("DATABASE_URL")
    if DATABASE_URL:
        SQLALCHEMY_DATABASE_URI = DATABASE_URL
    else:
        SQLALCHEMY_DATABASE_URI = "sqlite:///autoyt.db"

    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    # Logging configuration
    LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO").upper()
    LOG_FILE = os.environ.get("LOG_FILE", "autoyt.log")
    LOG_MAX_SIZE = int(os.environ.get("LOG_MAX_SIZE", "10485760"))  # 10MB
    LOG_BACKUP_COUNT = int(os.environ.get("LOG_BACKUP_COUNT", "5"))
    
    # Worker configuration
    WORKER_POLL_SEC = float(os.environ.get("WORKER_POLL_SEC", "3.0"))
    
    # Research configuration
    MAX_SOURCES = int(os.environ.get("MAX_SOURCES", "5"))
    SEARCH_TIMEOUT = int(os.environ.get("SEARCH_TIMEOUT", "20"))
    HARD_DEADLINE_S = int(os.environ.get("HARD_DEADLINE_S", "60"))
