"""Deterministic vLLM protocol fixture for synthetic loopback testing."""

import json
import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse

from platform_local.benchmark import FIXTURES


app = FastAPI()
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


@app.post("/v1/chat/completions")
async def complete(request: Request):
    payload = await request.json()
    prompt = payload["messages"][0]["content"]
    answer = ANSWERS.get(prompt, "fixture")

    async def stream():
        for delta, reason in (({"content": answer}, None), ({}, "stop")):
            frame = {"choices": [{"index": 0, "delta": delta, "finish_reason": reason}]}
            yield f"data: {json.dumps(frame, ensure_ascii=False)}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(stream(), media_type="text/event-stream")
