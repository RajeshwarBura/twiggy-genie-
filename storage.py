"""Portable transactions. Queries are static SQL and all data uses bound parameters."""

import os
import sqlite3
from contextlib import contextmanager
import re


class Postgres:
    def __init__(self, connection):
        self.conn = connection

    def execute(self, sql, params=()):
        # The existing SQLite column "user" is reserved in PostgreSQL.
        sql = re.sub(r"\buser\b", '"user"', sql).replace("?", "%s")
        return self.conn.execute(sql, params)

    def executescript(self, ddl):
        ddl = ddl.replace(
            "users(id INTEGER PRIMARY KEY", "users(id SERIAL PRIMARY KEY"
        ).replace(" REAL", " DOUBLE PRECISION")
        for query in ddl.split(";"):
            if query.strip():
                self.execute(query)


@contextmanager
def db():
    url = os.getenv("DATABASE_URL")
    if url:
        import psycopg
        from psycopg.rows import dict_row

        with psycopg.connect(
            url, row_factory=dict_row, connect_timeout=10, prepare_threshold=None
        ) as conn:
            # Match SQLite's serialized transaction semantics across processes.
            conn.execute("SELECT pg_advisory_xact_lock(8723901)")
            yield Postgres(conn)
        return
    c = sqlite3.connect(os.getenv("DB", "twiggy.db"), timeout=10)
    c.row_factory = sqlite3.Row
    try:
        with c:
            c.execute("BEGIN IMMEDIATE")
            yield c
    finally:
        c.close()
