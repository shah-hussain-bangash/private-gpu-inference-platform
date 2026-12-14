"""Expose independent managed deployments through one bounded model-dispatch API.

Each model owns its release database, policies, credentials and management prefix.
"""

import asyncio
import json
import os
from contextlib import AsyncExitStack, asynccontextmanager
from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from platform_local.gateway import BODY_LIMIT, GenerationRequest
from platform_local.task_contract import TaskCompletionRequest
from platform_local.managed_gateway import Name, create_managed_app


class ModelDeployment(BaseModel):
    model_config = ConfigDict(extra="forbid")
    model: Name
    config: str
    state_db: str
    postgres_dsn_env: str | None = None
    signature_env: str | None = None


class ModelCatalog(BaseModel):
    model_config = ConfigDict(extra="forbid")
    models: list[ModelDeployment] = Field(min_length=1, max_length=16)


class MultiModelGateway:
    def __init__(self, deployments: dict[str, FastAPI]):
        if not deployments:
            raise ValueError("At least one managed deployment is required.")
        self.deployments = deployments
        for current, child in deployments.items():
            async def catalog(request, current=current):
                result = []
                for alias, deployment in deployments.items():
                    try:
                        await deployment.state.dashboard_reader(request)
                    except HTTPException as error:
                        if error.status_code in (401, 403):
                            continue
                        raise
                    result.append({"id": alias, "console_path": f"/models/{alias}/operations/", "current": alias == current})
                return result
            child.state.dashboard_model_catalog = catalog

        @asynccontextmanager
        async def lifespan(_app):
            async with AsyncExitStack() as stack:
                for child in deployments.values():
                    await stack.enter_async_context(child.router.lifespan_context(child))
                yield

        self.root = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)

        @self.root.get("/healthz")
        async def health():
            return {"status": "alive"}

        @self.root.get("/readyz")
        async def ready():
            for child in deployments.values():
                async with httpx.AsyncClient(transport=httpx.ASGITransport(app=child), base_url="http://model") as client:
                    if (await client.get("/readyz")).status_code != 200:
                        return JSONResponse({"status": "model_unavailable"}, status_code=503)
            return {"status": "ready"}

        @self.root.get("/v1/models")
        async def models(request: Request):
            data = []
            authorized = False
            for child in deployments.values():
                async with httpx.AsyncClient(transport=httpx.ASGITransport(app=child), base_url="http://model") as client:
                    response = await client.get("/v1/models", headers={
                        "Authorization": request.headers.get("Authorization", ""),
                    })
                if response.status_code >= 500:
                    return JSONResponse({"error": {"code": "model_catalog_unavailable"}}, status_code=503)
                if response.status_code == 200:
                    authorized = True
                    data.extend(response.json()["data"])
            if not authorized:
                return JSONResponse({"error": {"code": "unauthorized"}}, status_code=401)
            return {"object": "list", "data": data}

        @self.root.get("/v1/models/{model_id}")
        async def model(request: Request, model_id: str):
            catalog = await models(request)
            if isinstance(catalog, JSONResponse):
                return catalog
            for item in catalog["data"]:
                if item["id"] == model_id:
                    return item
            return JSONResponse({"error": {"code": "model_not_found"}}, status_code=404)

        for alias, child in deployments.items():
            self.root.mount(f"/models/{alias}", child)

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["path"] not in ("/v1/chat/completions","/v1/tasks/completions") or scope["method"] != "POST":
            return await self.root(scope, receive, send)
        body = bytearray()
        try:
            async with asyncio.timeout(5):
                while True:
                    message = await receive()
                    if message["type"] == "http.disconnect":
                        return
                    body.extend(message.get("body", b""))
                    if len(body) > BODY_LIMIT:
                        return await JSONResponse({"error": {"code": "body_too_large"}}, status_code=413)(scope, receive, send)
                    if not message.get("more_body"):
                        break
            request_model = TaskCompletionRequest if scope['path']=='/v1/tasks/completions' else GenerationRequest
            generation = (TaskCompletionRequest.from_wire(body) if request_model is TaskCompletionRequest
                          else request_model.model_validate_json(body))
        except (ValidationError, ValueError, TimeoutError):
            return await JSONResponse({"error": {"code": "invalid_request"}}, status_code=400)(scope, receive, send)
        child = self.deployments.get(generation.model)
        if child is None:
            return await JSONResponse({"error": {"code": "model_not_found"}}, status_code=404)(scope, receive, send)
        delivered = False

        async def replay():
            nonlocal delivered
            if not delivered:
                delivered = True
                return {"type": "http.request", "body": bytes(body), "more_body": False}
            return await receive()

        await child(scope, replay, send)


def create_multimodel_app():
    """Load signed per-model catalogs, with distinct durable stores, at startup."""
    catalog_path = Path(os.environ["PLATFORM_MODEL_CATALOG"]).resolve()
    catalog = ModelCatalog.model_validate_json(catalog_path.read_bytes())
    aliases = [item.model for item in catalog.models]
    if len(aliases) != len(set(aliases)):
        raise ValueError("Model aliases must be unique.")
    deployments = {}
    stores = set()
    original = dict(os.environ)
    try:
        for item in catalog.models:
            os.environ.clear()
            os.environ.update(original)
            os.environ["PLATFORM_CONFIG"] = str((catalog_path.parent / item.config).resolve())
            os.environ["PLATFORM_STATE_DB"] = str((catalog_path.parent / item.state_db).resolve())
            if item.postgres_dsn_env:
                os.environ["PLATFORM_POSTGRES_DSN"] = original[item.postgres_dsn_env]
            else:
                os.environ.pop("PLATFORM_POSTGRES_DSN", None)
            if item.signature_env:
                os.environ["PLATFORM_CATALOG_SIGNATURE"] = original[item.signature_env]
            # A separate database is mandatory: revisions and quota keys are deployment-scoped.
            store = os.environ.get("PLATFORM_POSTGRES_DSN", os.environ["PLATFORM_STATE_DB"])
            if store in stores:
                raise ValueError("Every model deployment requires a distinct state database.")
            stores.add(store)
            raw = json.loads(Path(os.environ["PLATFORM_CONFIG"]).read_bytes())
            if raw.get("public_model", "local-test") != item.model:
                raise ValueError("The model alias must match its signed platform configuration.")
            deployments[item.model] = create_managed_app()
    finally:
        os.environ.clear()
        os.environ.update(original)
    return MultiModelGateway(deployments)
