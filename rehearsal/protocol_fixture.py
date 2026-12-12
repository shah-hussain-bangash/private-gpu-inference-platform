"""Deterministic vLLM protocol fixture for synthetic loopback testing."""

import asyncio
import json
import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse

from platform_local.benchmark import FIXTURES


app = FastAPI()
if os.environ.get('REHEARSAL_CORRELATION') == '1':
    from rehearsal.trace_gateway import CorrelationMiddleware
    app.add_middleware(CorrelationMiddleware, component='upstream')
HOLD_PROMPT = "Fixture: hold stream until release"
HOLD_MARKER = Path(os.environ.get("FIXTURE_HOLD_MARKER", "/tmp/kind-resume-stream"))
HOLD_ORIGIN = os.environ.get("FIXTURE_HOLD_ORIGIN")
ANSWERS = {prompt: expected for _, prompt, expected in FIXTURES}
if dataset := os.environ.get("FIXTURE_DATASET"):
    cases = json.loads(Path(dataset).read_text())["cases"]
    ANSWERS.update({case["prompt"]: case["expected"] for case in cases})
    if os.environ.get("FIXTURE_FAULT") == "arabic-citation":
        case, = (case for case in cases if case["id"] == "holdout-source-01-ar")
        ANSWERS[case["prompt"]] = "S14"


@app.get("/health")
async def health():
    return {"status": "fixture-ready"}


@app.get("/v1/models")
async def models():
    # These aliases identify deterministic test services, never a real loaded model.
    aliases = os.environ.get("FIXTURE_MODELS", "fixture,synthetic-fixture,private-rehearsal").split(",")
    return {"object": "list", "data": [{"id": alias, "object": "model", "owned_by": "synthetic-fixture"}
                                       for alias in aliases]}


def frame(delta, reason=None):
    event = {"choices": [{"index": 0, "delta": delta, "finish_reason": reason}]}
    return f"data: {json.dumps(event, ensure_ascii=False)}\n\n"


async def held_stream():
    yield frame({"content": f"begin:{HOLD_ORIGIN}"})
    async with asyncio.timeout(18):
        while not HOLD_MARKER.exists():
            await asyncio.sleep(0.5)
            if not HOLD_MARKER.exists():
                yield frame({})
    yield frame({"content": f"end:{HOLD_ORIGIN}"})
    yield frame({}, "stop")
    yield "data: [DONE]\n\n"


@app.post("/v1/chat/completions")
async def complete(request: Request):
    payload = await request.json()
    prompt = payload["messages"][0]["content"]
    if HOLD_ORIGIN in {"original", "candidate"} and prompt == HOLD_PROMPT:
        return StreamingResponse(held_stream(), media_type="text/event-stream")
    answer = ANSWERS.get(prompt, "fixture")

    async def stream():
        for delta, reason in (({"content": answer}, None), ({}, "stop")):
            yield frame(delta, reason)
        yield "data: [DONE]\n\n"

    return StreamingResponse(stream(), media_type="text/event-stream")
