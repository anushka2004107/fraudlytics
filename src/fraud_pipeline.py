from __future__ import annotations

import os
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
MPL_CONFIG_DIR = PROJECT_ROOT / ".mplconfig"
MPL_CONFIG_DIR.mkdir(exist_ok=True)
os.environ.setdefault("MPLCONFIGDIR", str(MPL_CONFIG_DIR))
os.environ.setdefault("LOKY_MAX_CPU_COUNT", "1")

import joblib
import numpy as np
import pandas as pd
import shap
from imblearn.over_sampling import SMOTE
from imblearn.pipeline import Pipeline as ImbPipeline
from imblearn.ensemble import BalancedRandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

RANDOM_STATE = 42
DEFAULT_DATA_PATH = PROJECT_ROOT / "data" / "creditcard.csv"
DEFAULT_MODEL_PATH = PROJECT_ROOT / "models" / "fraud_detector.joblib"
TARGET_COLUMN = "Class"
ML_WEIGHT = 0.6
RULE_WEIGHT = 0.4


@dataclass
class DatasetSplit:
    X_train: pd.DataFrame
    X_test: pd.DataFrame
    y_train: pd.Series
    y_test: pd.Series


def load_data(data_path: str | Path = DEFAULT_DATA_PATH) -> pd.DataFrame:
    data_path = Path(data_path)
    if not data_path.exists():
        raise FileNotFoundError(f"Dataset not found at {data_path}")

    df = pd.read_csv(data_path)
    required_columns = {"Time", "Amount", TARGET_COLUMN}
    missing = required_columns.difference(df.columns)
    if missing:
        raise ValueError(f"Dataset is missing required columns: {sorted(missing)}")
    return df


def prepare_features(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series]:
    dataset = df.copy()
    dataset["Hour"] = (dataset["Time"] / 3600.0) % 24
    dataset["LogAmount"] = np.log1p(dataset["Amount"])

    X = dataset.drop(columns=[TARGET_COLUMN])
    y = dataset[TARGET_COLUMN].astype(int)
    return X, y


def prepare_inference_features(
    df: pd.DataFrame,
    feature_names: list[str] | None = None,
) -> tuple[pd.DataFrame, dict[str, list[str]]]:
    dataset = df.copy()
    notes = {
        "dropped_columns": [],
        "engineered_columns": [],
        "missing_model_columns": [],
        "extra_columns": [],
    }

    if TARGET_COLUMN in dataset.columns:
        dataset = dataset.drop(columns=[TARGET_COLUMN])
        notes["dropped_columns"].append(TARGET_COLUMN)

    if "Hour" not in dataset.columns and "Time" in dataset.columns:
        dataset["Hour"] = (dataset["Time"] / 3600.0) % 24
        notes["engineered_columns"].append("Hour")

    if "LogAmount" not in dataset.columns and "Amount" in dataset.columns:
        dataset["LogAmount"] = np.log1p(dataset["Amount"])
        notes["engineered_columns"].append("LogAmount")

    if feature_names is None:
        return dataset, notes

    notes["missing_model_columns"] = [col for col in feature_names if col not in dataset.columns]
    notes["extra_columns"] = [col for col in dataset.columns if col not in feature_names]
    prepared = dataset.reindex(columns=feature_names, fill_value=0.0)
    return prepared, notes


def split_dataset(
    X: pd.DataFrame,
    y: pd.Series,
    test_size: float = 0.2,
    random_state: int = RANDOM_STATE,
) -> DatasetSplit:
    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=test_size,
        stratify=y,
        random_state=random_state,
    )
    return DatasetSplit(X_train=X_train, X_test=X_test, y_train=y_train, y_test=y_test)


def build_models(class_ratio: float | None = None) -> dict[str, Any]:
    if class_ratio is None:
        class_ratio = 1.0

    models: dict[str, Any] = {
        "logistic_smote": ImbPipeline(
            steps=[
                ("scaler", StandardScaler()),
                ("smote", SMOTE(random_state=RANDOM_STATE)),
                (
                    "model",
                    LogisticRegression(
                        max_iter=2500,
                        class_weight="balanced",
                        solver="lbfgs",
                        random_state=RANDOM_STATE,
                    ),
                ),
            ]
        ),
        "balanced_random_forest": BalancedRandomForestClassifier(
            n_estimators=250,
            max_depth=10,
            sampling_strategy="all",
            replacement=True,
            random_state=RANDOM_STATE,
            n_jobs=1,
        ),
        "xgboost_cost_sensitive": XGBClassifier(
            n_estimators=220,
            max_depth=4,
            learning_rate=0.05,
            subsample=0.85,
            colsample_bytree=0.85,
            reg_alpha=0.1,
            reg_lambda=1.0,
            min_child_weight=1,
            objective="binary:logistic",
            eval_metric="logloss",
            scale_pos_weight=class_ratio,
            random_state=RANDOM_STATE,
            n_jobs=1,
        ),
    }
    return models


def _extract_positive_scores(model: Any, X_test: pd.DataFrame) -> np.ndarray:
    if hasattr(model, "predict_proba"):
        return model.predict_proba(X_test)[:, 1]
    if hasattr(model, "decision_function"):
        scores = model.decision_function(X_test)
        return 1.0 / (1.0 + np.exp(-scores))
    raise AttributeError("Model must expose predict_proba or decision_function")


def apply_rules(row: pd.Series) -> tuple[float, list[str]]:
    risk = 0.0
    reasons: list[str] = []

    amount = float(row.get("Amount", 0.0))
    hour = float(row.get("Hour", 0.0))
    v1 = abs(float(row.get("V1", 0.0)))
    v4 = abs(float(row.get("V4", 0.0)))
    v10 = abs(float(row.get("V10", 0.0)))
    v12 = abs(float(row.get("V12", 0.0)))
    v14 = abs(float(row.get("V14", 0.0)))

    if amount > 2000:
        risk += 0.30
        reasons.append("Unusually large transaction amount")
    elif amount > 500:
        risk += 0.15
        reasons.append("Elevated transaction amount")

    if hour < 5:
        risk += 0.15
        reasons.append("Transaction occurred during unusual hours")

    if v1 > 3:
        risk += 0.15
        reasons.append("V1 anomaly is unusually strong")
    if v4 > 2.5:
        risk += 0.10
        reasons.append("V4 pattern is elevated")
    if v10 > 4:
        risk += 0.10
        reasons.append("V10 anomaly is elevated")
    if v12 > 4:
        risk += 0.10
        reasons.append("V12 anomaly is elevated")
    if v14 > 4:
        risk += 0.10
        reasons.append("V14 anomaly is elevated")

    return min(risk, 1.0), reasons


def classify_risk(final_score: float) -> tuple[str, int, str]:
    if final_score >= 0.7:
        return "High Risk", 1, "Fraud"
    if final_score >= 0.35:
        return "Medium Risk", 0, "Review"
    return "Low Risk", 0, "Normal"


def evaluate_predictions(
    y_true: pd.Series | np.ndarray,
    scores: pd.Series | np.ndarray,
    threshold: float = 0.5,
) -> dict[str, Any]:
    y_true = np.asarray(y_true)
    scores = np.asarray(scores)
    predictions = (scores >= threshold).astype(int)

    return {
        "roc_auc": roc_auc_score(y_true, scores),
        "pr_auc": average_precision_score(y_true, scores),
        "precision": precision_score(y_true, predictions, zero_division=0),
        "recall": recall_score(y_true, predictions, zero_division=0),
        "f1": f1_score(y_true, predictions, zero_division=0),
        "confusion_matrix": confusion_matrix(y_true, predictions),
        "classification_report": classification_report(
            y_true,
            predictions,
            target_names=["Normal", "Fraud"],
            zero_division=0,
        ),
        "threshold": threshold,
        "predictions": predictions,
    }


def train_and_compare(
    X_train: pd.DataFrame,
    X_test: pd.DataFrame,
    y_train: pd.Series,
    y_test: pd.Series,
) -> tuple[pd.DataFrame, dict[str, dict[str, Any]]]:
    class_ratio = float((y_train == 0).sum() / max((y_train == 1).sum(), 1))
    models = build_models(class_ratio=class_ratio)
    results: list[dict[str, Any]] = []
    details: dict[str, dict[str, Any]] = {}

    for model_name, model in models.items():
        model.fit(X_train, y_train)
        scores = _extract_positive_scores(model, X_test)
        metrics = evaluate_predictions(y_test, scores, threshold=0.5)

        result_row = {
            "model": model_name,
            "roc_auc": metrics["roc_auc"],
            "pr_auc": metrics["pr_auc"],
            "precision": metrics["precision"],
            "recall": metrics["recall"],
            "f1": metrics["f1"],
        }
        results.append(result_row)
        details[model_name] = {
            "model": model,
            "metrics": metrics,
            "scores": scores,
        }

    summary = pd.DataFrame(results).sort_values(
        by=["pr_auc", "recall", "f1"],
        ascending=False,
    ).reset_index(drop=True)
    return summary, details


def find_best_threshold(
    y_true: pd.Series | np.ndarray,
    scores: pd.Series | np.ndarray,
    metric: str = "f1",
    min_recall: float = 0.0,
) -> tuple[float, pd.DataFrame]:
    y_true = np.asarray(y_true)
    scores = np.asarray(scores)

    precision, recall, thresholds = precision_recall_curve(y_true, scores)
    if thresholds.size == 0:
        return 0.5, pd.DataFrame([{"threshold": 0.5, "precision": 0.0, "recall": 0.0, "f1": 0.0}])

    threshold_frame = pd.DataFrame(
        {
            "threshold": thresholds,
            "precision": precision[1:],
            "recall": recall[1:],
        }
    )
    threshold_frame["f1"] = (
        2
        * threshold_frame["precision"]
        * threshold_frame["recall"]
        / (threshold_frame["precision"] + threshold_frame["recall"]).replace(0, np.nan)
    ).fillna(0.0)
    threshold_frame = threshold_frame[threshold_frame["recall"] >= min_recall].copy()
    if threshold_frame.empty:
        threshold_frame = pd.DataFrame(
            [{"threshold": 0.5, "precision": 0.0, "recall": 0.0, "f1": 0.0}]
        )

    best_row = threshold_frame.sort_values(by=metric, ascending=False).iloc[0]
    return float(best_row["threshold"]), threshold_frame.sort_values(by=metric, ascending=False).reset_index(drop=True)


def train_best_model(
    data_path: str | Path = DEFAULT_DATA_PATH,
    model_path: str | Path = DEFAULT_MODEL_PATH,
) -> dict[str, Any]:
    df = load_data(data_path)
    X, y = prepare_features(df)
    split_data = split_dataset(X, y)
    summary, details = train_and_compare(
        split_data.X_train,
        split_data.X_test,
        split_data.y_train,
        split_data.y_test,
    )

    best_model_name = str(summary.iloc[0]["model"])
    best_details = details[best_model_name]
    best_threshold, threshold_table = find_best_threshold(split_data.y_test, best_details["scores"])
    tuned_metrics = evaluate_predictions(split_data.y_test, best_details["scores"], threshold=best_threshold)

    artifact = {
        "model_name": best_model_name,
        "model": best_details["model"],
        "threshold": best_threshold,
        "feature_names": list(X.columns),
        "summary": summary,
        "threshold_table": threshold_table,
        "test_metrics_default": best_details["metrics"],
        "test_metrics_tuned": tuned_metrics,
        "metadata": {
            "random_state": RANDOM_STATE,
            "train_shape": split_data.X_train.shape,
            "test_shape": split_data.X_test.shape,
            "class_balance": y.value_counts().to_dict(),
        },
        "reference_sample": split_data.X_train.sample(
            n=min(1000, len(split_data.X_train)),
            random_state=RANDOM_STATE,
        ),
    }

    model_path = Path(model_path)
    model_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(artifact, model_path)
    return artifact


def load_model_artifact(model_path: str | Path = DEFAULT_MODEL_PATH) -> dict[str, Any]:
    model_path = Path(model_path)
    if not model_path.exists():
        raise FileNotFoundError(
            f"Model artifact not found at {model_path}. Run train_best_model() first."
        )
    return joblib.load(model_path)


def score_transaction(transaction: dict[str, Any] | pd.Series | pd.DataFrame, artifact: dict[str, Any]) -> dict[str, Any]:
    feature_names = artifact["feature_names"]
    model = artifact["model"]
    threshold = float(artifact["threshold"])

    if isinstance(transaction, pd.DataFrame):
        input_frame = transaction.copy()
    else:
        input_frame = pd.DataFrame([dict(transaction)])

    input_frame, notes = prepare_inference_features(input_frame, feature_names)
    ml_probability = float(_extract_positive_scores(model, input_frame)[0])
    rule_score, rule_reasons = apply_rules(input_frame.iloc[0])
    final_score = (ML_WEIGHT * ml_probability) + (RULE_WEIGHT * rule_score)
    risk_level, prediction, label = classify_risk(final_score)
    explanation = explain_prediction(artifact, input_frame.iloc[[0]])

    return {
        "probability": ml_probability,
        "ml_probability": ml_probability,
        "rule_score": rule_score,
        "final_score": final_score,
        "risk_level": risk_level,
        "rule_reasons": rule_reasons,
        "threshold": threshold,
        "prediction": prediction,
        "label": label,
        "explanation": explanation,
        "input_notes": notes,
    }


def score_transactions_batch(
    transactions: pd.DataFrame,
    artifact: dict[str, Any],
    include_explanations: bool = False,
) -> pd.DataFrame:
    feature_names = artifact["feature_names"]
    model = artifact["model"]
    threshold = float(artifact["threshold"])

    original = transactions.copy()
    batch, notes = prepare_inference_features(original, feature_names)
    ml_probabilities = _extract_positive_scores(model, batch)

    results = original.copy()
    results["ml_probability"] = ml_probabilities
    results["decision_threshold"] = threshold
    rule_scores: list[float] = []
    rule_reasons_list: list[str] = []
    final_scores: list[float] = []
    predictions: list[int] = []
    predicted_labels: list[str] = []
    risk_bands: list[str] = []

    for row_index in range(len(batch)):
        rule_score, rule_reasons = apply_rules(batch.iloc[row_index])
        final_score = (ML_WEIGHT * float(ml_probabilities[row_index])) + (RULE_WEIGHT * rule_score)
        risk_band, prediction, predicted_label = classify_risk(final_score)
        rule_scores.append(rule_score)
        rule_reasons_list.append(", ".join(rule_reasons) if rule_reasons else "No strong rule triggers")
        final_scores.append(final_score)
        predictions.append(prediction)
        predicted_labels.append(predicted_label)
        risk_bands.append(risk_band)

    results["rule_score"] = rule_scores
    results["final_score"] = final_scores
    results["prediction"] = predictions
    results["predicted_label"] = predicted_labels
    results["risk_band"] = risk_bands
    results["fraud_probability"] = results["final_score"]
    results["rule_reasons"] = rule_reasons_list
    results["engineered_columns"] = ", ".join(notes["engineered_columns"]) if notes["engineered_columns"] else "None"
    results["missing_model_columns"] = ", ".join(notes["missing_model_columns"]) if notes["missing_model_columns"] else "None"

    if include_explanations:
        top_reasons: list[str] = []
        for row_index in range(len(batch)):
            explanation = explain_prediction(artifact, batch.iloc[[row_index]])
            features = [item["feature"] for item in explanation["top_features"][:3]]
            top_reasons.append(", ".join(features))
        results["top_reason_features"] = top_reasons

    return results


def explain_prediction(artifact: dict[str, Any], input_frame: pd.DataFrame) -> dict[str, Any]:
    model = artifact["model"]
    feature_names = artifact["feature_names"]
    row = input_frame.reindex(columns=feature_names, fill_value=0.0)

    model_for_shap = model.named_steps["model"] if hasattr(model, "named_steps") and "model" in model.named_steps else model
    background = artifact.get("reference_sample", row).reindex(columns=feature_names, fill_value=0.0)
    background = background.iloc[: min(200, len(background))]

    try:
        explainer = shap.Explainer(model_for_shap, background)
        shap_values = explainer(row)
        values = np.asarray(shap_values.values)[0]
    except Exception:
        if hasattr(model_for_shap, "feature_importances_"):
            base = row.iloc[0].to_numpy(dtype=float)
            values = base * np.asarray(model_for_shap.feature_importances_)
        elif hasattr(model_for_shap, "coef_"):
            values = row.iloc[0].to_numpy(dtype=float) * np.asarray(model_for_shap.coef_)[0]
        else:
            values = np.zeros(len(feature_names))

    contributions = pd.DataFrame(
        {
            "feature": feature_names,
            "value": row.iloc[0].values,
            "contribution": values,
            "abs_contribution": np.abs(values),
        }
    ).sort_values("abs_contribution", ascending=False)

    top_positive = contributions.sort_values("contribution", ascending=False).head(5)
    top_negative = contributions.sort_values("contribution", ascending=True).head(5)

    return {
        "top_features": contributions.head(10).to_dict(orient="records"),
        "top_positive": top_positive.to_dict(orient="records"),
        "top_negative": top_negative.to_dict(orient="records"),
    }


def artifact_summary(artifact: dict[str, Any]) -> dict[str, Any]:
    metrics = artifact["test_metrics_tuned"].copy()
    metrics["confusion_matrix"] = np.asarray(metrics["confusion_matrix"]).tolist()
    metrics.pop("predictions", None)
    metrics.pop("classification_report", None)
    return {
        "model_name": artifact["model_name"],
        "threshold": float(artifact["threshold"]),
        "metadata": artifact["metadata"],
        "test_metrics_tuned": metrics,
        "summary_rows": artifact["summary"].to_dict(orient="records"),
    }


__all__ = [
    "DEFAULT_DATA_PATH",
    "DEFAULT_MODEL_PATH",
    "RANDOM_STATE",
    "DatasetSplit",
    "artifact_summary",
    "build_models",
    "evaluate_predictions",
    "explain_prediction",
    "find_best_threshold",
    "load_data",
    "load_model_artifact",
    "apply_rules",
    "prepare_features",
    "prepare_inference_features",
    "score_transaction",
    "score_transactions_batch",
    "split_dataset",
    "train_and_compare",
    "train_best_model",
]
