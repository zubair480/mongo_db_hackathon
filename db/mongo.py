"""
db/mongo.py — single place that knows how to reach Atlas.

Set MONGODB_URI (Atlas SRV string) and optionally MONGODB_DB (default 'successor').
"""

from __future__ import annotations

import os

from pymongo import MongoClient
from pymongo.database import Database

DB_NAME = os.getenv("MONGODB_DB", "successor")

# Names are referenced from schema.py / seed.py / hybrid.py — keep in one list.
COLLECTIONS = [
    "stations",
    "fault_classes",
    "procedures",
    "fix_attempts",
    "knowledge_gaps",
    "consent",
    "interview_sessions",
    "checkpoints",
]

_client: MongoClient | None = None


def get_client() -> MongoClient:
    global _client
    if _client is None:
        uri = os.getenv("MONGODB_URI")
        if not uri:
            raise RuntimeError(
                "MONGODB_URI not set. Example (cmd.exe):\n"
                '  set MONGODB_URI=mongodb+srv://user:pass@cluster.xxxx.mongodb.net/'
            )
        _client = MongoClient(uri, appname="successor")
    return _client


def get_db() -> Database:
    return get_client()[DB_NAME]
