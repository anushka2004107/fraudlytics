from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException, status

from backend.core.security import create_access_token, generate_salt, hash_password, verify_password
from backend.db.mongo import get_users_collection
from backend.models.schemas import LoginRequest, RegisterRequest, TokenResponse

router = APIRouter()


@router.post("/register", response_model=TokenResponse)
def register(payload: RegisterRequest) -> TokenResponse:
    users = get_users_collection()
    if users.find_one({"email": payload.email.lower()}):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    salt = generate_salt()
    password_hash = hash_password(payload.password, salt)
    document = {
        "name": payload.name.strip(),
        "email": payload.email.lower(),
        "password_hash": password_hash,
        "salt": salt,
        "created_at": datetime.now(UTC),
    }
    result = users.insert_one(document)
    access_token = create_access_token(str(result.inserted_id))
    return TokenResponse(
        access_token=access_token,
        user={
            "id": str(result.inserted_id),
            "name": document["name"],
            "email": document["email"],
        },
    )


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest) -> TokenResponse:
    users = get_users_collection()
    user = users.find_one({"email": payload.email.lower()})
    if user is None or not verify_password(payload.password, user["salt"], user["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    access_token = create_access_token(str(user["_id"]))
    return TokenResponse(
        access_token=access_token,
        user={
            "id": str(user["_id"]),
            "name": user["name"],
            "email": user["email"],
        },
    )
