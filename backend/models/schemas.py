from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: dict[str, Any]


class UserResponse(BaseModel):
    id: str
    name: str
    email: EmailStr
    created_at: datetime


class SinglePredictionRequest(BaseModel):
    features: dict[str, float]


class HistoryItem(BaseModel):
    id: str
    file_name: str
    rows_count: int
    predicted_fraud_rate: float
    actual_fraud_rate: float | None = None
    avg_probability: float
    high_risk_count: int
    watchlist_count: int
    low_risk_count: int
    uploaded_at: datetime


class BatchPredictionResponse(BaseModel):
    upload_id: str
    file_name: str
    rows_count: int
    predicted_fraud_rate: float
    actual_fraud_rate: float | None = None
    avg_probability: float
    high_risk_count: int
    watchlist_count: int
    low_risk_count: int
    download_ready: bool = True
    download_url: str
    preview_rows: list[dict[str, Any]]


class CaseItem(BaseModel):
    id: str
    upload_id: str
    file_name: str
    source_row_index: int
    risk_band: str
    predicted_label: str
    final_score: float
    ml_probability: float
    rule_score: float
    status: str
    analyst_note: str | None = None
    created_at: datetime


class CaseUpdateRequest(BaseModel):
    status: str = Field(min_length=2, max_length=40)
    analyst_note: str | None = Field(default=None, max_length=1000)
