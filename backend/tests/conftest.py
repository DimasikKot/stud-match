import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

# Дефолты нужны только чтобы модули приложения создавали клиенты
# (SQLAlchemy engine, boto3 s3) без реального подключения к инфраструктуре.
os.environ.setdefault("RUSTFS_URL", "http://localhost:9000")
os.environ.setdefault("POSTGRES_HOST", "localhost")
os.environ.setdefault("POSTGRES_PORT", "5400")
os.environ.setdefault("POSTGRES_USER", "postgres")
os.environ.setdefault("POSTGRES_PASSWORD", "postgres")
os.environ.setdefault("POSTGRES_DB", "studmatch")
os.environ.setdefault("REDIS_HOST", "localhost")
os.environ.setdefault("REDIS_PORT", "6300")
os.environ.setdefault("REDIS_PASSWORD", "password")
os.environ.setdefault("KAFKA_HOST", "localhost")
os.environ.setdefault("KAFKA_PORT", "9900")
