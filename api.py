from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from src.fraud_pipeline import (
    DEFAULT_MODEL_PATH,
    artifact_summary,
    load_model_artifact,
    score_transaction,
    score_transactions_batch,
)

app = FastAPI(
    title="Credit Card Fraud Detection API",
    version="1.0.0",
    description="API for real-time and batch fraud scoring with an imbalanced-learning model.",
)


def get_artifact() -> dict[str, Any]:
    model_path = Path(DEFAULT_MODEL_PATH)
    if not model_path.exists():
        raise HTTPException(
            status_code=503,
            detail=f"Model artifact missing at {model_path}. Run train_model.py first.",
        )
    return load_model_artifact(model_path)


class TransactionPayload(BaseModel):
    features: dict[str, float] = Field(
        ...,
        description="Transaction feature dictionary keyed by model feature names.",
    )


class BatchTransactionPayload(BaseModel):
    transactions: list[dict[str, float]] = Field(
        ...,
        description="List of transaction feature dictionaries.",
    )
    include_explanations: bool = Field(
        default=False,
        description="Whether to include top reason features for each row.",
    )


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/model-summary")
def model_summary() -> dict[str, Any]:
    artifact = get_artifact()
    return artifact_summary(artifact)


@app.post("/predict")
def predict(payload: TransactionPayload) -> dict[str, Any]:
    artifact = get_artifact()
    return score_transaction(payload.features, artifact)


@app.post("/predict-batch")
def predict_batch(payload: BatchTransactionPayload) -> dict[str, Any]:
    artifact = get_artifact()
    if not payload.transactions:
        raise HTTPException(status_code=400, detail="No transactions provided.")

    frame = pd.DataFrame(payload.transactions)
    predictions = score_transactions_batch(
        frame,
        artifact,
        include_explanations=payload.include_explanations,
    )
    return {
        "rows": len(predictions),
        "results": predictions.to_dict(orient="records"),
    }

