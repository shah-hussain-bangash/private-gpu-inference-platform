"""Serve an interactive dashboard for the isolated CPU rehearsal."""

import asyncio
from http import HTTPStatus
from pathlib import Path
from secrets import token_urlsafe
from time import perf_counter
from typing import Annotated, Literal

import httpx
from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from platform_local.benchmark import FIXTURES
from platform_local.development_plan import development_plan
from platform_local.gateway import create_app as inference_app
from rehearsal.managed_loopback import rehearse


ASSETS = Path(__file__).with_name("dashboard")
PROMPTS = {language: (prompt, answer) for language, prompt, answer in FIXTURES}


def demo_request(marker: Annotated[str | None, Header(alias="X-Demo-Request")] = None):
    if marker != "1":
        raise HTTPException(HTTPStatus.FORBIDDEN, "Use the dashboard to run the CPU demonstration.")


def create_app(*, operations_console: str | None = None):

    async def fixture(request):
        for prompt, answer in PROMPTS.values():
            if request.messages[0].content == prompt:
                yield answer
                return

    token = token_urlsafe(32)
    gateway = inference_app(token=token, backend=fixture, release_token="")
    release_lock = asyncio.Lock()
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.mount("/assets", StaticFiles(directory=ASSETS), name="dashboard-assets")

    def client():
        return httpx.AsyncClient(
            transport=httpx.ASGITransport(app=gateway), base_url="http://demo-gateway",
            headers={"Authorization": f"Bearer {token}"},
        )

    def page(filename: str):
        return FileResponse(ASSETS / filename, headers={
            "Cache-Control": "no-store",
            "Content-Security-Policy": (
                "default-src 'self'; connect-src 'self'; form-action 'none'; "
                "frame-ancestors 'none'; base-uri 'none'; object-src 'none'"
            ),
            "X-Content-Type-Options": "nosniff",
        })

    @app.get("/", include_in_schema=False)
    async def index():
        return page("index.html")

    @app.get("/portfolio/", include_in_schema=False)
    async def portfolio():
        return page("portfolio.html")

    @app.get("/development-plan.js", include_in_schema=False)
    async def development_plan_script():
        return FileResponse(ASSETS.parents[1] / 'platform_local/operations_ui/development-plan.js',
                            media_type='text/javascript', headers={'Cache-Control': 'no-store'})

    @app.get("/demo/development-plan")
    async def project_development_plan():
        data = await asyncio.to_thread(development_plan)
        return JSONResponse({**data, 'operations_console': operations_console}, headers={'Cache-Control': 'no-store'})

    @app.get("/healthz")
    async def health():
        async with client() as api:
            return (await api.get("/healthz")).raise_for_status().json()

    @app.get("/demo/status")
    async def status():
        async with client() as api:
            checks, metrics = await asyncio.gather(api.get("/readyz"), api.get("/metrics"))
        return {
            "ready": checks.is_success,
            "completed": metrics.raise_for_status().json()["outcomes"].get("completed", 0),
            "release_running": release_lock.locked(),
            "operations_console": operations_console,
        }

    @app.post("/demo/inference/{language}", dependencies=[Depends(demo_request)])
    async def inference(language: Literal["en", "ar"]):
        prompt, expected = PROMPTS[language]
        start = perf_counter()
        async with client() as api:
            response = await api.post("/v1/chat/completions", json={
                "model": "local-test", "messages": [{"role": "user", "content": prompt}],
                "max_tokens": 16, "stream": False,
            })
        if not response.is_success:
            raise HTTPException(response.status_code, "The inference gateway could not complete the probe.")
        result = response.json()
        return {
            "language": language, "output": result["result"], "exact": result["result"] == expected,
            "request_id": result["request_id"], "revision": response.headers["x-model-revision"],
            "elapsed_ms": round((perf_counter() - start) * 1000, 1),
        }

    @app.post("/demo/release", dependencies=[Depends(demo_request)])
    async def release():
        if release_lock.locked():
            raise HTTPException(HTTPStatus.CONFLICT, "A release rehearsal is already running.")
        async with release_lock:
            try:
                async with asyncio.timeout(75):
                    return await rehearse()
            except (OSError, RuntimeError, ValueError, TimeoutError) as error:
                raise HTTPException(HTTPStatus.SERVICE_UNAVAILABLE, "The release rehearsal could not finish.") from error

    return app
