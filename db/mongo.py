"""
db/mongo.py — single place that knows how to reach Atlas.

Set MONGODB_URI (Atlas SRV string) and optionally MONGODB_DB (default 'successor').
"""

from __future__ import annotations

import os

from pymongo import MongoClient
from pymongo.database import Database


def _load_dotenv() -> None:
    """Load repo-root .env so the app runs the same from cmd, PowerShell, or bash.

    Accepts both `set KEY=VALUE` (cmd style) and `KEY=VALUE`. Real shell env
    always wins (setdefault); lines starting with REM / # are ignored.
    """
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    path = os.path.join(root, ".env")
    if not os.path.isfile(path):
        return
    with open(path, "r", encoding="utf-8-sig") as fh:
        for raw in fh:
            line = raw.strip()
            if not line or line.startswith(("REM", "rem", "#")):
                continue
            if line[:4].lower() == "set ":
                line = line[4:]
            if "=" not in line:
                continue
            key, val = line.split("=", 1)
            key, val = key.strip(), val.strip().strip('"').strip("'")
            if key:
                os.environ.setdefault(key, val)


_load_dotenv()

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
