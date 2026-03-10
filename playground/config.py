"""Configuration module - loads from .env and config.ini"""

import configparser
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

_config = configparser.ConfigParser()
_config.read(Path(__file__).resolve().parent / "config.ini")


def _env(key: str, default: str = "") -> str:
    return os.environ.get(key, default)


# OCI
OCI_CONFIG_PATH = _env("OCI_CONFIG_PATH", "~/.oci/config")
OCI_CONFIG_PROFILE = _env("OCI_CONFIG_PROFILE", "DEFAULT")
OCI_COMPARTMENT_ID = _env("OCI_CONFIG_COMPARTMENT")
OCI_SERVICE_ENDPOINT = _env("OCI_SERVICE_ENDPOINT")
OCI_REGION = _env("OCI_REGION", "ap-osaka-1")

# Embedding
EMBEDDING_MODEL_ID = _env("EMBEDDING_MODEL_ID", "cohere.embed-v4.0")
EMBEDDING_DIMENSION = int(_env("EMBEDDING_DIMENSION", "1536"))

# Service
LOG_LEVEL = _env("LOG_LEVEL", "INFO")
WEBAPP_PORT = int(_env("WEBAPP_PORT", "5001"))

# Cache
ENABLE_CACHE = _env("ENABLE_CACHE", "true").lower() == "true"
CACHE_SIZE = int(_env("CACHE_SIZE", "10000"))
BATCH_SIZE = int(_env("BATCH_SIZE", "96"))

# App
SECRET_KEY = _env("SECRET_KEY") or os.urandom(32).hex()
