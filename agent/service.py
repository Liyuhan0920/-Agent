"""Isolated, synthetic-only internal graph endpoint; not a production service."""
import asyncio
import hmac
import json
import os
import re

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from consultation_graph import evaluate_synthetic, valid_records

_TOKEN = os.environ.get("MEDICARE_GRAPH_TEST_TOKEN", "")
if os.environ.get("MEDICARE_GRAPH_TEST_ONLY") != "1" or not re.fullmatch(r"[a-f0-9]{64}", _TOKEN):
    raise RuntimeError("Isolated synthetic graph configuration required")

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


def reply(body: dict, status: int = 200) -> JSONResponse:
    return JSONResponse(body, status_code=status, headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})


@app.post("/internal/synthetic-consultation")
async def synthetic_consultation(request: Request):
    if not request.client or request.client.host not in {"127.0.0.1", "::1"}:
        return reply({"error": "Forbidden"}, 403)
    supplied = request.headers.get("authorization", "")
    if not hmac.compare_digest(supplied, "Bearer " + _TOKEN):
        return reply({"error": "Unauthorized"}, 401)
    if request.headers.get("content-type", "").split(";", 1)[0].strip().lower() != "application/json":
        return reply({"error": "Invalid input"}, 400)
    chunks = []
    size = 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > 20000:
            return reply({"error": "Invalid input"}, 413)
        chunks.append(chunk)
    try:
        body = json.loads(b"".join(chunks))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return reply({"error": "Invalid input"}, 400)
    if not isinstance(body, dict) or set(body) != {"text", "synthetic_confirmed", "records", "records_confirmed"} or not isinstance(body["text"], str) or body["synthetic_confirmed"] is not True or not valid_records(body["records"],body["records_confirmed"]):
        return reply({"error": "Invalid input"}, 400)
    try:
        # The only provider is an in-process engineering fixture, never a model.
        result = await asyncio.to_thread(evaluate_synthetic, body["text"], True, lambda _text, _records: "synthetic graph fixture", body["records"], body["records_confirmed"])
        if result != {"status": "REVIEW_REQUIRED", "record_count": len(body["records"])}:
            return reply({"error": "Graph unavailable"}, 503)
        return reply({"status": "REVIEW_REQUIRED", "mode": "synthetic-graph", "record_count": result["record_count"]})
    except Exception:
        return reply({"error": "Graph unavailable"}, 503)
