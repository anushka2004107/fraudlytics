from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def _parse_cors_origins(value: str | None) -> list[str]:
    if not value:
        return [
            "http://localhost:3000",
            "http://127.0.0.1:3000",
        ]
    return [item.strip() for item in value.split(",") if item.strip()]


@dataclass(frozen=True)
class Settings:
    app_name: str = os.getenv("APP_NAME", "Fraud Detection SaaS")
    mongo_uri: str = os.getenv("MONGO_URI", "mongodb://localhost:27017")
    mongo_db_name: str = os.getenv("MONGO_DB_NAME", "fraud_saas")
    jwt_secret: str = os.getenv(
        "JWT_SECRET",
        "replace-this-with-a-long-dev-secret-key-1234567890",
    )
    jwt_algorithm: str = os.getenv("JWT_ALGORITHM", "HS256")
    access_token_expiry_minutes: int = int(os.getenv("ACCESS_TOKEN_EXPIRY_MINUTES", "120"))
    model_path: Path = Path(os.getenv("MODEL_PATH", "models/fraud_detector.joblib"))
    cors_origins: list[str] = tuple(_parse_cors_origins(os.getenv("CORS_ORIGINS")))


settings = Settings()
