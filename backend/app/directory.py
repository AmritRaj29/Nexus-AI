"""Local operator directory. Never route account records through the model."""

import sqlite3
from contextlib import contextmanager
from threading import Lock
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field, field_validator
from typing import Literal
from app.database import connect
from app.config import settings


def local(request: Request):
    origin = request.headers.get("origin")
    if request.url.hostname not in ("127.0.0.1", "localhost", "testserver") or (
        origin
        and origin not in {f"http://{request.headers['host']}", "http://localhost:5173"}
    ):
        raise HTTPException(403, "Local workspace only")


router = APIRouter(prefix="/api/directory", dependencies=[Depends(local)])
lock = Lock()
pool = None


def get_pool():
    global pool
    with lock:
        if pool is None:
            from psycopg.rows import dict_row
            from psycopg_pool import ConnectionPool

            pool = ConnectionPool(
                settings.nexus_database_url.get_secret_value(),
                min_size=1,
                max_size=8,
                timeout=5,
                kwargs=dict(
                    row_factory=dict_row,
                    connect_timeout=4,
                    options="-c statement_timeout=10000",
                ),
            )
        return pool


def initialize(db, pg):
    ident = (
        "BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY"
        if pg
        else "INTEGER PRIMARY KEY AUTOINCREMENT"
    )
    db.execute(
        f"""CREATE TABLE IF NOT EXISTS nexus_people (
    id {ident}, name TEXT NOT NULL, email TEXT UNIQUE NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('active','suspended')),
    revision INTEGER NOT NULL DEFAULT 1,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL)"""
    )
    db.execute("CREATE INDEX IF NOT EXISTS people_status_id ON nexus_people(status,id)")


ready = set()


@contextmanager
def store():
    pg = bool(settings.nexus_database_url)
    try:
        with get_pool().connection() if pg else connect() as db:
            key = "postgres" if pg else settings.database_path
            with lock:
                if key not in ready:
                    initialize(db, pg)
                    db.commit()
                    ready.add(key)

            def run(sql, args=()):
                return db.execute(
                    sql.replace("?", "%s") if pg else sql, args or None if pg else args
                )

            yield run
    except HTTPException:
        raise
    except Exception as exc:
        if (
            isinstance(exc, sqlite3.IntegrityError)
            or getattr(exc, "sqlstate", None) == "23505"
        ):
            raise HTTPException(409, "Email already registered") from None
        raise HTTPException(
            503, "Directory unavailable. Check database setup and connection."
        ) from None


class Person(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: str = Field(max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    status: Literal["active", "suspended"] = "active"

    @field_validator("name", "email", mode="before")
    @classmethod
    def trim(cls, v):
        return v.strip() if isinstance(v, str) else v

    @field_validator("email")
    @classmethod
    def normalize(cls, v):
        return v.lower()


class Search(BaseModel):
    email: str = Field("", max_length=254)


@router.get("")
@router.post("/search")
def people(
    search: Search | None = None,
    before: int = Query(9223372036854775807, gt=0, le=9223372036854775807),
    status: Literal["active", "suspended", "all"] = "all",
):
    sql = "SELECT * FROM nexus_people WHERE id < ?"
    args = [before]
    email = search.email if search else ""
    if email.strip():
        sql += " AND email=?"
        args.append(email.strip().lower())
    if status != "all":
        sql += " AND status=?"
        args.append(status)
    with store() as run:
        rows = [dict(r) for r in run(sql + " ORDER BY id DESC LIMIT 31", args)]
    return dict(
        engine="PostgreSQL" if settings.nexus_database_url else "SQLite",
        items=rows[:30],
        more=len(rows) > 30,
    )


@router.get("/counts")
def counts():
    with store() as run:
        return {
            r["status"]: r["n"]
            for r in run(
                "SELECT status,count(*) AS n FROM nexus_people GROUP BY status"
            )
        }


@router.post("", status_code=201)
def create(person: Person):
    with store() as run:
        return dict(
            run(
                "INSERT INTO nexus_people(name,email,status) VALUES(?,?,?) RETURNING *",
                (person.name, person.email, person.status),
            ).fetchone()
        )


@router.put("/{uid}")
def update(uid: int, revision: int, person: Person):
    with store() as run:
        row = run(
            "UPDATE nexus_people SET name=?,email=?,status=?,revision=revision+1 WHERE id=? AND revision=? RETURNING *",
            (person.name, person.email, person.status, uid, revision),
        ).fetchone()
        if not row:
            raise HTTPException(409, "Record changed or removed. Refresh first.")
        return dict(row)


@router.delete("/{uid}")
def remove(uid: int, revision: int):
    with store() as run:
        if not run(
            "DELETE FROM nexus_people WHERE id=? AND revision=? RETURNING id",
            (uid, revision),
        ).fetchone():
            raise HTTPException(409, "Record changed or removed. Refresh first.")
        return {"removed": True}
