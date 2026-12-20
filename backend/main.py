import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from backend import domain
from backend.agent import run_agent
from backend.store import connect, decode

load_dotenv()
app = FastAPI(title=domain.CONFIG["title"])


class RunInput(BaseModel):
    payload: dict
    live: bool = False


class Decision(BaseModel):
    report: str = Field(min_length=1, max_length=30000)


@app.get("/api/workspace")
def workspace():
    with connect() as db:
        domain.initialize(db)
        return {**domain.CONFIG,
                "runs": [decode(row) for row in db.execute(
                    "SELECT * FROM runs ORDER BY created_at DESC LIMIT 30")],
                "actions": [dict(row) for row in db.execute(
                    "SELECT * FROM actions ORDER BY created_at DESC LIMIT 30")],
                **domain.extra(db)}


@app.post("/api/runs")
async def create_run(body: RunInput):
    if len(json.dumps(body.payload)) > 100000:
        raise HTTPException(413, "Input is too large (maximum 100 KB JSON).")
    with connect() as db:
        domain.initialize(db)
    try:
        result = await run_agent(body.payload, body.live)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(502, "Agent failed; check input, provider access and backend logs.") from exc
    run_id = str(uuid.uuid4())
    created = datetime.now(timezone.utc).isoformat()
    with connect() as db:
        db.execute("INSERT INTO runs VALUES (?,?,?,?,?,?,?,?,?)", (
            run_id, created, "pending_review", json.dumps(body.payload), result["report"],
            json.dumps(result["evidence"]), json.dumps(result["trace"]),
            "live AI" if body.live else "offline demo", result["duration"]))
        return decode(db.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone())


@app.post("/api/runs/{run_id}/{decision}")
def decide(run_id: str, decision: str, body: Decision):
    if decision not in {"approve", "reject"}:
        raise HTTPException(404, "Unknown decision.")
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone()
        if row is None:
            raise HTTPException(404, "Run not found.")
        if row["status"] != "pending_review":
            raise HTTPException(409, "This run has already been reviewed.")
        if not body.report.strip():
            raise HTTPException(422, "Report must not be blank.")
        run = decode(row)
        if decision == "approve":
            domain.approve(db, run, body.report)
        status = "approved" if decision == "approve" else "rejected"
        db.execute("UPDATE runs SET status=?,report=? WHERE id=?", (status, body.report, run_id))
        return {"id": run_id, "status": status}


@app.post("/api/documents")
def add_document(body: dict):
    try:
        with connect() as db:
            return domain.add_document(db, body)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.get("/api/health")
def health():
    return {"status": "ok"}


# Production: build frontend, then serve it and API from a single localhost origin.
dist = Path(__file__).resolve().parents[1] / "frontend" / "dist"
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True), name="frontend")
