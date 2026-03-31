from __future__ import annotations

from functools import lru_cache

from pymongo import MongoClient
from pymongo.collection import Collection
from pymongo.database import Database

from backend.core.config import settings


@lru_cache(maxsize=1)
def get_client() -> MongoClient:
    return MongoClient(settings.mongo_uri)


def get_database() -> Database:
    return get_client()[settings.mongo_db_name]


def get_users_collection() -> Collection:
    collection = get_database()["users"]
    collection.create_index("email", unique=True)
    return collection


def get_uploads_collection() -> Collection:
    collection = get_database()["uploads"]
    collection.create_index([("user_id", 1), ("uploaded_at", -1)])
    return collection


def get_cases_collection() -> Collection:
    collection = get_database()["cases"]
    collection.create_index([("user_id", 1), ("created_at", -1)])
    collection.create_index([("upload_id", 1), ("source_row_index", 1)], unique=True)
    return collection
