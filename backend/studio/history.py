import sqlite3
from contextlib import closing, nullcontext
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Literal, Self
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Request, Response
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from .storage import Store

Count = Annotated[int, Field(ge=0, le=10_000_000)]
Time = Annotated[float, Field(ge=0, le=7200)]


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Part(Model):
    mode: Literal["guided", "falling", "wait"]
    hand: Literal["both", "left", "right"]
    track: int = Field(ge=-1, le=255)
    split: int = Field(ge=21, le=108)
    accompaniment: bool
    reference: bool


class Counts(Model):
    total: Count
    perfect: Count
    good: Count
    fair: Count
    miss: Count
    wrong: Count
    combo: Count
    maxCombo: Count
    early: Count
    late: Count
    absMs: float = Field(ge=0)


class Wait(Model):
    groups: Count
    completed: Count
    skipped: Count
    wrong: Count
    retries: Count
    pitches: Count
    responseMs: float = Field(ge=0)


class Bin(Model):
    a: Time
    b: Time
    judged: Count
    points: Count
    hits: Count
    signedMs: float


class Session(Model):
    id: UUID
    fingerprint: str = Field(pattern="^[a-f0-9]{64}$")
    name: str = Field(min_length=1, max_length=512)
    started: datetime
    algorithm: Literal["timing-1"]
    activity: Literal["practice", "game"]
    config: Part
    preset: Literal["beginner", "normal", "expert"]
    speed: float = Field(ge=0.1, le=2)
    transpose: int = Field(ge=-24, le=24)
    range: tuple[Time, Time] | None
    iteration: int = Field(ge=1)
    status: Literal["completed", "aborted"]
    duration: Time
    elapsed: float = Field(ge=0)
    counts: Counts
    score: Count
    accuracy: float | None = Field(ge=0, le=100)
    rank: Literal["S", "A", "B", "C", "D"] | None
    meanAbsMs: float | None = Field(ge=0, le=240)
    wait: Wait | None
    bins: list[Bin] = Field(max_length=8)
    weak: list[tuple[Annotated[int, Field(ge=21, le=108)], Count]] = Field(max_length=88)

    @model_validator(mode="after")
    def check_result(self) -> Self:
        if self.started.tzinfo is None:
            raise ValueError("Timezone required")
        if self.range and not self.range[0] < self.range[1] <= self.duration:
            raise ValueError("Invalid interval")
        if (self.wait is not None) != (self.config.mode == "wait"):
            raise ValueError("Invalid wait report")
        if self.rank and (self.wait or self.status != "completed" or self.activity != "game" or self.range):
            raise ValueError("Ineligible rank")
        c = self.counts
        if self.score != c.perfect*100+c.good*75+c.fair*40 or c.perfect+c.good+c.fair+c.miss > c.total:
            raise ValueError("Inconsistent counts")
        hits = c.perfect + c.good + c.fair
        if self.wait:
            if self.accuracy is not None or self.score or self.meanAbsMs is not None:
                raise ValueError("Wait has no timing grade")
            if self.wait.completed + self.wait.skipped > self.wait.groups:
                raise ValueError("Invalid group counts")
        elif self.status == "completed" and hits + c.miss != c.total:
            raise ValueError("Incomplete target count")
        return self


def router(path: Path, store: Store | None = None) -> APIRouter:
    api = APIRouter(prefix="/api/sessions")

    def connect() -> sqlite3.Connection:
        return sqlite3.connect(path.as_uri() + "?mode=rw", uri=True, timeout=3)

    @api.post("")
    async def save(request: Request) -> dict[str, str]:
        body = bytearray()
        async for chunk in request.stream():
            if len(body) + len(chunk) > 65536:
                raise HTTPException(413, "Session exceeds 64 KiB")
            body.extend(chunk)
        try:
            session = Session.model_validate_json(bytes(body))
        except ValidationError as exc:
            raise HTTPException(422, "Invalid practice session") from exc
        return await run_in_threadpool(insert, session)

    def insert(session: Session) -> dict[str, str]:
        payload = session.model_dump_json()
        key = str(session.id)
        claim = store.claim(len(payload.encode("utf-8")) + 4096) if store is not None else nullcontext()
        with claim, closing(connect()) as db, db:
            db.execute("INSERT INTO practice_sessions(id,started,fingerprint,payload) VALUES(?,?,?,?) "
                       "ON CONFLICT(id) DO NOTHING", (key,session.started.astimezone(UTC).isoformat(),session.fingerprint,payload))
            if db.execute("SELECT payload FROM practice_sessions WHERE id=?", (key,)).fetchone()[0] != payload:
                raise HTTPException(409, "Session ID already in use")
        return {"id": key}

    @api.get("")
    def sessions(limit: Annotated[int, Query(ge=1, le=100)] = 50,
                 offset: Annotated[int, Query(ge=0)] = 0, fingerprint: str | None = None) -> list[Session]:
        where = " WHERE fingerprint=?" if fingerprint else ""
        args: list[str | int] = [fingerprint] if fingerprint else []
        with closing(connect()) as db:
            rows = db.execute("SELECT payload FROM practice_sessions"+where+" ORDER BY started DESC,id DESC LIMIT ? OFFSET ?",
                              [*args,limit,offset])
            return [Session.model_validate_json(row[0]) for row in rows]

    @api.get("/{key}")
    def read(key: UUID) -> Session:
        with closing(connect()) as db:
            row = db.execute("SELECT payload FROM practice_sessions WHERE id=?", (str(key),)).fetchone()
        if row is None:
            raise HTTPException(404, "Unknown session")
        return Session.model_validate_json(row[0])

    @api.delete("/{key}", status_code=204)
    def delete(key: UUID) -> Response:
        with closing(connect()) as db, db:
            if not db.execute("DELETE FROM practice_sessions WHERE id=?", (str(key),)).rowcount:
                raise HTTPException(404, "Unknown session")
        return Response(status_code=204)

    return api
