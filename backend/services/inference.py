from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import pandas as pd

from backend.core.config import settings
from src.fraud_pipeline import load_model_artifact, score_transaction, score_transactions_batch


@lru_cache(maxsize=1)
def get_model_artifact() -> dict[str, Any]:
    model_path = Path(settings.model_path)
    return load_model_artifact(model_path)


def predict_single(features: dict[str, float]) -> dict[str, Any]:
    artifact = get_model_artifact()
    return score_transaction(features, artifact)


def predict_batch(dataframe: pd.DataFrame, include_explanations: bool = True) -> pd.DataFrame:
    artifact = get_model_artifact()
    return score_transactions_batch(
        dataframe,
        artifact,
        include_explanations=include_explanations,
    )


def explain_row_from_frame(dataframe: pd.DataFrame) -> dict[str, Any]:
    artifact = get_model_artifact()
    transaction = dataframe.iloc[0].to_dict()
    scored = score_transaction(transaction, artifact)
    return {
        "source_row_index": int(dataframe.iloc[0]["source_row_index"]) if "source_row_index" in dataframe.columns else None,
        "prediction": scored["label"],
        "probability": scored["final_score"],
        "ml_probability": scored["ml_probability"],
        "rule_score": scored["rule_score"],
        "threshold": scored["threshold"],
        "risk_level": scored["risk_level"],
        "rule_reasons": scored["rule_reasons"],
        "top_features": scored["explanation"]["top_features"],
        "top_positive": scored["explanation"]["top_positive"],
        "top_negative": scored["explanation"]["top_negative"],
    }


def summarize_batch(file_name: str, scored_df: pd.DataFrame) -> dict[str, Any]:
    predicted_fraud_rate = float((scored_df["predicted_label"] == "Fraud").mean() * 100)
    actual_fraud_rate = None
    if "Class" in scored_df.columns:
        actual_fraud_rate = float(
            (pd.to_numeric(scored_df["Class"], errors="coerce").fillna(0) == 1).mean() * 100
        )

    preview_columns = [
        col
        for col in [
            "source_row_index",
            "fraud_probability",
            "ml_probability",
            "rule_score",
            "final_score",
            "predicted_label",
            "risk_band",
            "rule_reasons",
            "Time",
            "Amount",
            "Class",
        ]
        if col in scored_df.columns
    ]
    preview_rows = (
        scored_df.sort_values("fraud_probability", ascending=False)
        .loc[:, preview_columns]
        .head(25)
        .to_dict(orient="records")
    )

    return {
        "file_name": file_name,
        "rows_count": int(len(scored_df)),
        "predicted_fraud_rate": predicted_fraud_rate,
        "actual_fraud_rate": actual_fraud_rate,
        "avg_probability": float(scored_df["fraud_probability"].mean()),
        "high_risk_count": int((scored_df["risk_band"] == "High Risk").sum()),
        "watchlist_count": int((scored_df["risk_band"] == "Medium Risk").sum()),
        "low_risk_count": int((scored_df["risk_band"] == "Low Risk").sum()),
        "preview_rows": preview_rows,
    }
