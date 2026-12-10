"""Local, bounded, versioned scientific result cache (standard library only)."""
import hashlib
import json
import sqlite3
from contextlib import closing
from pathlib import Path
from legacy_science import describe, regression, monte_carlo_pi, integrate_polynomial, spectrum

from newton import exact_evaluate, differentiate, antiderivative, bisect_root, minimize_unimodal

ENGINE = "0.16.0"
MAX_RECORDS = 256
MAX_JSON_BYTES = 131072
MAX_PAGES = 16384
OPERATIONS = {
    "describe": describe,
    "regression": regression,
    "monte_carlo_pi": monte_carlo_pi,
    "integrate_polynomial": integrate_polynomial,
    "spectrum": spectrum,
    "exact_evaluate": exact_evaluate,
    "differentiate": differentiate,
    "antiderivative": antiderivative,
    "bisect_root": bisect_root,
    "minimize_unimodal": minimize_unimodal,
}


class IntegrityError(RuntimeError):
    """A stored record no longer matches its checksum."""


def canonical(value):
    # Only JSON-compatible values are supported; reject NaN and infinity.
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"),
                         ensure_ascii=True, allow_nan=False)
    if len(encoded.encode("utf-8")) > MAX_JSON_BYTES:
        raise ValueError("record exceeds storage budget")
    return encoded


def digest(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def verify(row):
    if digest(row["request"]) != row["key"]:
        raise IntegrityError("request checksum mismatch")
    if digest(row["key"] + ":" + row["result"]) != row["checksum"]:
        raise IntegrityError("result checksum mismatch")
    request = json.loads(row["request"])
    if request.get("operation") != row["operation"]:
        raise IntegrityError("operation metadata mismatch")
    return json.loads(row["result"])


class ScientificMemory:
    def __init__(self, path):
        self.path = Path(path)
        with closing(self._connect()) as db, db:
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version not in (0, 1):
                raise RuntimeError("unsupported scientific memory schema")
            db.execute("""CREATE TABLE IF NOT EXISTS experiments (
                seq INTEGER PRIMARY KEY,
                key TEXT NOT NULL UNIQUE,
                operation TEXT NOT NULL,
                request TEXT NOT NULL,
                result TEXT NOT NULL,
                checksum TEXT NOT NULL,
                created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""")
            db.execute("PRAGMA user_version = 1")

    def _connect(self):
        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        try:
            db.execute(f"PRAGMA max_page_count = {MAX_PAGES}")
            return db
        except Exception:
            db.close()
            raise

    def run(self, operation, **parameters):
        if operation not in OPERATIONS:
            raise ValueError("unsupported scientific operation")
        request = canonical({"engine": ENGINE, "operation": operation,
                             "parameters": parameters})
        key = digest(request)
        with closing(self._connect()) as db:
            row = db.execute("SELECT * FROM experiments WHERE key = ?", (key,)).fetchone()
            if row is not None:
                return {"key": key, "cached": True, "result": verify(row)}
        # Compute outside the write transaction.
        result = OPERATIONS[operation](**json.loads(request)["parameters"])
        encoded = canonical(result)
        checksum = digest(key + ":" + encoded)
        with closing(self._connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT * FROM experiments WHERE key = ?", (key,)).fetchone()
            if row is not None:
                return {"key": key, "cached": True, "result": verify(row)}
            db.execute("""DELETE FROM experiments WHERE seq IN (
                SELECT seq FROM experiments ORDER BY seq DESC LIMIT -1 OFFSET ?
            )""", (MAX_RECORDS - 1,))
            db.execute("""INSERT INTO experiments(key, operation, request, result, checksum)
                          VALUES (?, ?, ?, ?, ?)""",
                       (key, operation, request, encoded, checksum))
        return {"key": key, "cached": False, "result": result}

    def history(self, limit=20, operation=None):
        if type(limit) is not int or not 1 <= limit <= MAX_RECORDS:
            raise ValueError("invalid history limit")
        if operation is not None and operation not in OPERATIONS:
            raise ValueError("unsupported scientific operation")
        with closing(self._connect()) as db:
            if operation is None:
                rows = db.execute("SELECT * FROM experiments ORDER BY seq DESC LIMIT ?", (limit,))
            else:
                rows = db.execute("""SELECT * FROM experiments WHERE operation = ?
                                     ORDER BY seq DESC LIMIT ?""", (operation, limit))
            return [{"key": row["key"], "operation": row["operation"],
                     "created": row["created"], "result": verify(row)} for row in rows]

    def restore(self, key):
        if not isinstance(key, str) or len(key) != 64:
            raise ValueError("invalid record key")
        with closing(self._connect()) as db:
            row = db.execute("SELECT * FROM experiments WHERE key = ?", (key,)).fetchone()
            if row is None:
                raise KeyError(key)
            return {"request": json.loads(row["request"]), "result": verify(row)}
