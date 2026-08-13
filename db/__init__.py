"""db package. Loads the repo-root .env on import so env config is available
regardless of which submodule (mongo, embeddings, schema) is imported first."""

from __future__ import annotations

import os


def _load_dotenv() -> None:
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
