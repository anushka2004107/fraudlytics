from __future__ import annotations

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, status

from backend.db.mongo import get_cases_collection, get_uploads_collection
from backend.models.schemas import CaseItem, CaseUpdateRequest, HistoryItem
from backend.routes.deps import get_current_user

router = APIRouter()


@router.get("", response_model=list[HistoryItem])
def list_history(current_user=Depends(get_current_user)):
    records = get_uploads_collection().find(
        {"user_id": str(current_user["_id"])},
        sort=[("uploaded_at", -1)],
    )
    return [
        HistoryItem(
            id=str(item["_id"]),
            file_name=item["file_name"],
            rows_count=item["rows_count"],
            predicted_fraud_rate=item["predicted_fraud_rate"],
            actual_fraud_rate=item.get("actual_fraud_rate"),
            avg_probability=item["avg_probability"],
            high_risk_count=item["high_risk_count"],
            watchlist_count=item["watchlist_count"],
            low_risk_count=item["low_risk_count"],
            uploaded_at=item["uploaded_at"],
        )
        for item in records
    ]


@router.get("/cases", response_model=list[CaseItem])
def list_cases(current_user=Depends(get_current_user)):
    records = get_cases_collection().find(
        {"user_id": str(current_user["_id"])},
        sort=[("created_at", -1)],
    )
    return [
        CaseItem(
            id=str(item["_id"]),
            upload_id=item["upload_id"],
            file_name=item["file_name"],
            source_row_index=item["source_row_index"],
            risk_band=item["risk_band"],
            predicted_label=item["predicted_label"],
            final_score=item["final_score"],
            ml_probability=item["ml_probability"],
            rule_score=item["rule_score"],
            status=item.get("status", "New"),
            analyst_note=item.get("analyst_note", ""),
            created_at=item["created_at"],
        )
        for item in records
    ]


@router.patch("/cases/{case_id}", response_model=CaseItem)
def update_case(case_id: str, payload: CaseUpdateRequest, current_user=Depends(get_current_user)):
    try:
        object_id = ObjectId(case_id)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid case id.",
        ) from exc

    result = get_cases_collection().find_one_and_update(
        {"_id": object_id, "user_id": str(current_user["_id"])},
        {
            "$set": {
                "status": payload.status,
                "analyst_note": payload.analyst_note or "",
            }
        },
        return_document=True,
    )
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Case not found for this user.",
        )

    return CaseItem(
        id=str(result["_id"]),
        upload_id=result["upload_id"],
        file_name=result["file_name"],
        source_row_index=result["source_row_index"],
        risk_band=result["risk_band"],
        predicted_label=result["predicted_label"],
        final_score=result["final_score"],
        ml_probability=result["ml_probability"],
        rule_score=result["rule_score"],
        status=result.get("status", "New"),
        analyst_note=result.get("analyst_note", ""),
        created_at=result["created_at"],
    )
