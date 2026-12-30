"""PostgreSQL is the deployed engine. SQLite is an isolated test adapter."""
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

SCHEMA = Path(__file__).resolve().parents[1] / "db/schema.sql"

class Database:
    def __init__(self, url):
        self.url = url
        self.sqlite = url.startswith("sqlite:///")

    @contextmanager
    def transaction(self, write=False):
        if self.sqlite:
            conn = sqlite3.connect(self.url[len("sqlite:///"):], timeout=10)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys=ON")
            conn.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        else:
            import psycopg
            from psycopg.rows import dict_row
            conn = psycopg.connect(self.url, row_factory=dict_row)
        try:
            tx = Transaction(conn, self.sqlite)
            if write:
                # Deliberately simple serialization for this small classroom lab.
                tx.execute("UPDATE mutex SET value=value WHERE id=1")
            yield tx
            conn.commit()
        except BaseException:
            conn.rollback()
            raise
        finally:
            conn.close()

    def initialize(self):
        with self.transaction() as tx:
            for statement in SCHEMA.read_text().split(";"):
                if statement.strip():
                    tx.execute(statement)
            tx.execute("INSERT INTO mutex VALUES (1,0) ON CONFLICT DO NOTHING")

class Transaction:
    def __init__(self, conn, sqlite):
        self.conn, self.sqlite = conn, sqlite
    def execute(self, query, args=()):
        return self.conn.execute(query if self.sqlite else query.replace("?", "%s"), args)
    def one(self, query, args=()):
        return self.execute(query, args).fetchone()
    def all(self, query, args=()):
        return self.execute(query, args).fetchall()
