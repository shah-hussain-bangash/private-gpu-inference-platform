"""Deterministic vLLM protocol fixture for synthetic loopback testing."""

import json
import os

from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse

from platform_local.benchmark import FIXTURES


app = FastAPI()
ANSWERS = {prompt: expected for _, prompt, expected in FIXTURES}


@app.get("/health")
async def health():
    return {"status": "fixture-ready"}


@app.post("/v1/chat/completions")
async def complete(request: Request):
    payload = await request.json()
    prompt = payload["messages"][0]["content"]
    answer = ANSWERS.get(prompt, "fixture")
    if os.environ.get("FIXTURE_FAULT") == "arabic" and not prompt.isascii():
        answer = "fixture regression"

    async def stream():
        for delta, reason in (({"content": answer}, None), ({}, "stop")):
            frame = {"choices": [{"index": 0, "delta": delta, "finish_reason": reason}]}
            yield f"data: {json.dumps(frame, ensure_ascii=False)}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(stream(), media_type="text/event-stream")
