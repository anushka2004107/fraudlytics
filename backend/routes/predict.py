from __future__ import annotations

from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path

import pandas as pd
from bson import ObjectId
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import FileResponse

from backend.db.mongo import get_cases_collection, get_uploads_collection
from backend.models.schemas import BatchPredictionResponse, SinglePredictionRequest
from backend.routes.deps import get_current_user
from backend.services.inference import explain_row_from_frame, predict_batch, predict_single, summarize_batch

router = APIRouter()
UPLOAD_RESULTS_DIR = Path("data") / "scored_uploads"


@router.post("/single")
def predict_one(
    payload: SinglePredictionRequest,
    current_user=Depends(get_current_user),
):
    result = predict_single(payload.features)
    return {
        "user_id": str(current_user["_id"]),
        "prediction": result,
    }


@router.post("/upload", response_model=BatchPredictionResponse)
async def predict_uploaded_csv(
    file: UploadFile = File(...),
    current_user=Depends(get_current_user),
):
    if not file.filename.lower().endswith(".csv"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only CSV files are supported.",
        )

    content = await file.read()
    dataframe = pd.read_csv(BytesIO(content))
    if dataframe.empty:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded CSV is empty.",
        )
    if "source_row_index" not in dataframe.columns:
        dataframe.insert(0, "source_row_index", range(len(dataframe)))

    # Batch uploads should return quickly; row-level explanations can be requested later
    # for selected transactions instead of being generated for every row in the file.
    scored_df = predict_batch(dataframe, include_explanations=False)
    summary = summarize_batch(file.filename, scored_df)
    timestamp = datetime.now(UTC)
    safe_file_name = Path(file.filename).stem.replace(" ", "_")
    user_directory = UPLOAD_RESULTS_DIR / str(current_user["_id"])
    user_directory.mkdir(parents=True, exist_ok=True)
    scored_file_path = user_directory / f"{timestamp.strftime('%Y%m%d_%H%M%S')}_{safe_file_name}_scored.csv"
    scored_df.to_csv(scored_file_path, index=False)

    insert_result = get_uploads_collection().insert_one(
        {
            "user_id": str(current_user["_id"]),
            "file_name": file.filename,
            "uploaded_at": timestamp,
            "rows_count": summary["rows_count"],
            "predicted_fraud_rate": summary["predicted_fraud_rate"],
            "actual_fraud_rate": summary["actual_fraud_rate"],
            "avg_probability": summary["avg_probability"],
            "high_risk_count": summary["high_risk_count"],
            "watchlist_count": summary["watchlist_count"],
            "low_risk_count": summary["low_risk_count"],
            "scored_file_path": str(scored_file_path.resolve()),
        }
    )
    upload_id = str(insert_result.inserted_id)

    cases_collection = get_cases_collection()
    case_rows = scored_df[scored_df["risk_band"].isin(["High Risk", "Medium Risk"])].copy()
    for _, case_row in case_rows.iterrows():
        cases_collection.update_one(
            {
                "upload_id": upload_id,
                "source_row_index": int(case_row["source_row_index"]),
            },
            {
                "$set": {
                    "user_id": str(current_user["_id"]),
                    "upload_id": upload_id,
                    "file_name": file.filename,
                    "source_row_index": int(case_row["source_row_index"]),
                    "risk_band": str(case_row["risk_band"]),
                    "predicted_label": str(case_row["predicted_label"]),
                    "final_score": float(case_row["final_score"]),
                    "ml_probability": float(case_row["ml_probability"]),
                    "rule_score": float(case_row["rule_score"]),
                    "status": "New",
                    "analyst_note": "",
                    "created_at": timestamp,
                }
            },
            upsert=True,
        )

    return BatchPredictionResponse(
        upload_id=upload_id,
        download_url=f"/api/predict/download/{upload_id}",
        **summary,
    )


@router.get("/download/{upload_id}")
def download_scored_csv(
    upload_id: str,
    current_user=Depends(get_current_user),
):
    try:
        object_id = ObjectId(upload_id)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid upload id.",
        ) from exc

    record = get_uploads_collection().find_one(
        {"_id": object_id, "user_id": str(current_user["_id"])}
    )
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Scored upload not found for this user.",
        )

    file_path = Path(record["scored_file_path"])
    if not file_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Scored CSV file is no longer available.",
        )

    return FileResponse(
        path=file_path,
        media_type="text/csv",
        filename=file_path.name,
    )


@router.get("/explain/{upload_id}/{row_index}")
def explain_uploaded_row(
    upload_id: str,
    row_index: int,
    current_user=Depends(get_current_user),
):
    try:
        object_id = ObjectId(upload_id)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid upload id.",
        ) from exc

    record = get_uploads_collection().find_one(
        {"_id": object_id, "user_id": str(current_user["_id"])}
    )
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Upload not found for this user.",
        )

    file_path = Path(record["scored_file_path"])
    if not file_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Scored upload file is not available.",
        )

    scored_df = pd.read_csv(file_path)
    matching_rows = scored_df[scored_df["source_row_index"] == row_index]
    if matching_rows.empty:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Requested row index is not available in this upload.",
        )

    return explain_row_from_frame(matching_rows.iloc[[0]])
