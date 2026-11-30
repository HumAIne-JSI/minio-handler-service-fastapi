import os
from pathlib import Path

from dotenv import load_dotenv

# Load .env from project root (parent of app/)
_env_path = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(_env_path)

class Config:
    KEYCLOAK_URL = os.getenv("KEYCLOAK_URL")
    CLIENT_ID = os.getenv("CLIENT_ID")
    CLIENT_SECRET = os.getenv("CLIENT_SECRET")
    MINIO_URL = os.getenv("MINIO_URL")
    STS_URL = os.getenv("STS_URL")
    NOTIFICATION_SECRET = os.getenv("NOTIFICATION_SECRET")
    
