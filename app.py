"""Local search API with explicit modes and a versioned catalog."""

import json
from typing import Literal
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from search import Search, ROOT

app = FastAPI(title="UzbekSearch", version="1.0")
engine = Search()


@app.get("/")
def home():
    return FileResponse(ROOT / "index.html")


@app.get("/metrics.json")
def metrics():
    return json.loads((ROOT / "metrics.json").read_text())


@app.get("/search")
def search(
    q: str = Query(min_length=1, max_length=200),
    mode: Literal["keyword", "semantic", "hybrid", "rerank"] = "rerank",
    k: int = Query(default=8, ge=1, le=50),
):
    try:
        return engine.rank(q, mode, k)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
