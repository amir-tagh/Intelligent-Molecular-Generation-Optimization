"""Persistent, release-aware ChEMBL API response cache."""

import hashlib
import json
import sqlite3

from datetime import datetime, timezone
from pathlib import Path


class ChEMBLCache:

    def __init__(self, database):

        self.database = Path(database).resolve()
        self.database.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        with self.connect() as conn:

            conn.execute("""
                CREATE TABLE IF NOT EXISTS chembl_cache (
                    cache_key TEXT PRIMARY KEY,
                    release TEXT NOT NULL,
                    endpoint TEXT NOT NULL,
                    parameters TEXT NOT NULL,
                    response TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
            """)

            conn.execute("""
                CREATE INDEX IF NOT EXISTS
                idx_chembl_release
                ON chembl_cache(release)
            """)

    def connect(self):

        conn = sqlite3.connect(
            self.database,
            timeout=60
        )

        conn.execute("PRAGMA busy_timeout=60000")
        conn.execute("PRAGMA synchronous=FULL")

        return conn

    @staticmethod
    def serialize(data):

        return json.dumps(
            data,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False
        )

    def key(self, release, endpoint, params=None):

        payload = self.serialize([
            release,
            endpoint,
            params or {}
        ])

        return hashlib.sha256(
            payload.encode("utf-8")
        ).hexdigest()

    def get(self, release, endpoint, params=None):

        cache_key = self.key(
            release,
            endpoint,
            params
        )

        with self.connect() as conn:

            row = conn.execute(
                """
                SELECT response
                FROM chembl_cache
                WHERE cache_key = ?
                """,
                (cache_key,)
            ).fetchone()

        if row is None:
            return None

        return json.loads(row[0])

    def put(self, release, endpoint, params, response):

        cache_key = self.key(
            release,
            endpoint,
            params
        )

        timestamp = datetime.now(
            timezone.utc
        ).isoformat()

        with self.connect() as conn:

            conn.execute(
                """
                INSERT INTO chembl_cache (
                    cache_key,
                    release,
                    endpoint,
                    parameters,
                    response,
                    created_at
                )
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(cache_key) DO NOTHING
                """,
                (
                    cache_key,
                    release,
                    endpoint,
                    self.serialize(params or {}),
                    self.serialize(response),
                    timestamp
                )
            )

    def count(self, release=None):

        with self.connect() as conn:

            if release is None:

                row = conn.execute(
                    "SELECT COUNT(*) FROM chembl_cache"
                ).fetchone()

            else:

                row = conn.execute(
                    """
                    SELECT COUNT(*)
                    FROM chembl_cache
                    WHERE release = ?
                    """,
                    (release,)
                ).fetchone()

        return row[0]
