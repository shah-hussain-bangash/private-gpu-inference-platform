"""Optional browser sign-in using OAuth authorization code and S256 PKCE."""

import asyncio
from base64 import urlsafe_b64encode
from contextlib import closing
from dataclasses import dataclass
from hashlib import sha256
import hmac
import json
import os
import re
import secrets
import sqlite3
from urllib.parse import urlencode, urlsplit

import httpx
from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse

from platform_local.platform_auth import IdentityUnavailable, IntrospectionIdentity, valid_bearer
from platform_local.shared_state import SharedStateUnavailable
from platform_local.vllm_backend import validated_origin


FLOW_COOKIE = "__Host-gpu-authorization"
SESSION_COOKIE = "__Host-gpu-operator"
CALLBACK = "/operations/identity/callback"
OPERATIONS = "/operations/"
NO_CACHE = {"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"}
VIEWS = {"overview", "incidents", "diagnostics", "workloads", "catalog", "benchmarks",
         "production-readiness", "capabilities", "roadmap", "audit"}


def https_endpoint(value):
    url = urlsplit(value)
    if url.scheme != "https" or not url.hostname or url.username or url.password or url.fragment or url.query:
        raise ValueError("Configure an HTTPS identity endpoint with a fixed path.")
    return value


@dataclass(frozen=True)
class BrowserSSOSettings:
    origin: str
    authorization_endpoint: str
    token_endpoint: str
    client_id: str
    client_secret: str
    scopes: str
    encryption_key: str
    transport: httpx.AsyncBaseTransport | None = None

    @classmethod
    def from_env(cls):
        if os.environ.get("PLATFORM_BROWSER_SSO") != "1":
            return None
        names = ("ORIGIN", "AUTHORIZATION_ENDPOINT", "TOKEN_ENDPOINT", "CLIENT_ID", "CLIENT_SECRET",
                 "SCOPES", "ENCRYPTION_KEY")
        return cls(*(os.environ["PLATFORM_SSO_" + name] for name in names))


class BrowserSSO:
    def __init__(self, store, identity, settings):
        from cryptography.fernet import Fernet, InvalidToken

        if not isinstance(identity, IntrospectionIdentity):
            raise ValueError("Browser sign-in requires the configured introspection identity.")
        self.settings = settings
        self.origin = validated_origin(settings.origin)
        if not self.origin.startswith("https://"):
            raise ValueError("Browser sign-in needs a canonical HTTPS gateway origin.")
        self.identity = identity
        self.authorization = https_endpoint(settings.authorization_endpoint)
        self.token_endpoint = https_endpoint(settings.token_endpoint)
        if not settings.client_id or not settings.client_secret or identity.scopes["release"] not in settings.scopes.split():
            raise ValueError("Configure a confidential OAuth client and its release scope.")
        self.cipher = Fernet(settings.encryption_key.encode("ascii"))
        self.invalid_token = InvalidToken
        self.store = store
        with store.write() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS browser_operator_sessions (
                digest TEXT PRIMARY KEY, encrypted_token TEXT NOT NULL, expires_at BIGINT NOT NULL
            )""")

    @staticmethod
    def session_digest(identifier):
        if isinstance(identifier, str) and re.fullmatch(r"[A-Za-z0-9_-]{43}", identifier):
            return sha256(identifier.encode()).hexdigest()
        return None

    def save_session(self, token, ttl):
        identifier = secrets.token_urlsafe(32)
        encoded = self.cipher.encrypt(token.encode()).decode()
        with self.store.write() as db:
            now = int(self.store.clock(db))
            db.execute("DELETE FROM browser_operator_sessions WHERE expires_at <= ?", (now,))
            db.execute("INSERT INTO browser_operator_sessions VALUES (?, ?, ?)",
                       (self.session_digest(identifier), encoded, now + ttl))
        return identifier

    def get_token(self, identifier):
        digest = self.session_digest(identifier)
        if digest is None:
            return None
        with closing(self.store.connect()) as db:
            row = db.execute("SELECT encrypted_token FROM browser_operator_sessions WHERE digest = ? AND expires_at > ?",
                             (digest, int(self.store.clock(db)))).fetchone()
        if row:
            try:
                return self.cipher.decrypt(row["encrypted_token"].encode()).decode()
            except self.invalid_token:
                return None
        return None

    def revoke(self, identifier):
        digest = self.session_digest(identifier)
        if digest:
            with self.store.write() as db:
                db.execute("DELETE FROM browser_operator_sessions WHERE digest = ?", (digest,))

    @staticmethod
    def set_cookie(response, name, value, age, samesite="lax"):
        response.set_cookie(name, value, max_age=age, path="/", secure=True, httponly=True, samesite=samesite)

    @staticmethod
    def clear_cookie(response, name):
        response.delete_cookie(name, path="/", secure=True, httponly=True)

    def same_origin(self, request):
        return request.headers.get("Origin") == self.origin and request.headers.get("X-Operations-Console") == "1"

    def start(self, view):
        view = view if view in VIEWS else "overview"
        state = secrets.token_urlsafe(32)
        verifier = secrets.token_urlsafe(64)
        challenge = urlsafe_b64encode(sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        flow = self.cipher.encrypt(json.dumps({"state": state, "verifier": verifier, "view": view}).encode()).decode()
        params = urlencode({"client_id": self.settings.client_id, "response_type": "code", "state": state,
                            "scope": self.settings.scopes, "redirect_uri": self.origin + CALLBACK,
                            "code_challenge": challenge, "code_challenge_method": "S256"})
        response = RedirectResponse(self.authorization + "?" + params, status_code=303, headers=NO_CACHE)
        self.set_cookie(response, FLOW_COOKIE, flow, 300)
        return response

    async def exchange(self, request):
        if request.query_params.get("error"):
            raise ValueError("Authorization was declined.")
        issuer = request.query_params.get("iss")
        if issuer and issuer != self.identity.issuer:
            raise ValueError("Unexpected issuer.")
        state = request.query_params.get("state", "")
        cookie = request.cookies.get(FLOW_COOKIE, "")
        code = request.query_params.get("code", "")
        if not 1 <= len(code) <= 2048 or len(cookie) > 1500 or len(state) > 100 or not state.isascii():
            raise ValueError("Invalid authorization response.")
        flow = json.loads(self.cipher.decrypt(cookie.encode(), ttl=300))
        if not hmac.compare_digest(state, flow["state"]):
            raise ValueError("Invalid authorization state.")
        async with httpx.AsyncClient(timeout=6, trust_env=False, follow_redirects=False,
                                     transport=self.settings.transport) as client:
            async with client.stream("POST", self.token_endpoint,
                                     auth=(self.settings.client_id, self.settings.client_secret),
                                     data={"grant_type": "authorization_code", "code": code,
                                           "redirect_uri": self.origin + CALLBACK,
                                           "code_verifier": flow["verifier"]}) as response:
                response.raise_for_status()
                raw = bytearray()
                async for chunk in response.aiter_bytes():
                    if len(raw) + len(chunk) > 32_768:
                        raise ValueError("Token response too large.")
                    raw.extend(chunk)
        grant = json.loads(raw)
        token = grant.get("access_token")
        ttl = grant.get("expires_in")
        if not valid_bearer(token) or grant.get("token_type", "").lower() != "bearer" or type(ttl) is not int or ttl <= 0:
            raise ValueError("Invalid access token response.")
        if not await asyncio.wait_for(self.identity.check_token(token, "release"), 5):
            raise ValueError("The account has no release role.")
        return token, min(ttl, 3600), flow["view"]

    def mount(self, app):
        @app.middleware("http")
        async def browser_identity(request, call_next):
            path = request.url.path
            operator_path = path.startswith(("/internal/operations/", "/internal/releases/")) or path == "/internal/releases"
            if operator_path and SESSION_COOKIE in request.cookies and "authorization" not in request.headers:
                if request.method not in {"GET", "HEAD"} and not self.same_origin(request):
                    return JSONResponse({"detail": "browser_origin_required"}, status_code=403, headers=NO_CACHE)
                try:
                    request.state.browser_operator_token = await asyncio.to_thread(self.get_token, request.cookies[SESSION_COOKIE])
                except (sqlite3.Error, SharedStateUnavailable):
                    return JSONResponse({"detail": "browser_session_unavailable"}, status_code=503, headers=NO_CACHE)
            return await call_next(request)

        @app.get("/operations/identity/sign-in")
        async def sign_in(view: str = "overview"):
            return self.start(view)

        @app.get(CALLBACK)
        async def callback(request: Request):
            try:
                token, ttl, view = await self.exchange(request)
                await asyncio.to_thread(self.revoke, request.cookies.get(SESSION_COOKIE))
                identifier = await asyncio.to_thread(self.save_session, token, ttl)
            except (ValueError, TypeError, AttributeError, KeyError, self.invalid_token, httpx.HTTPError,
                    IdentityUnavailable, TimeoutError, sqlite3.Error, SharedStateUnavailable):
                response = RedirectResponse(OPERATIONS + "?access=sso-error#sign-in", status_code=303, headers=NO_CACHE)
            else:
                response = RedirectResponse(OPERATIONS + "#" + view, status_code=303, headers=NO_CACHE)
                self.set_cookie(response, SESSION_COOKIE, identifier, ttl, "strict")
            self.clear_cookie(response, FLOW_COOKIE)
            return response

        @app.post("/operations/identity/sign-out")
        async def sign_out(request: Request):
            if not self.same_origin(request):
                raise HTTPException(403, "browser_origin_required")
            await asyncio.to_thread(self.revoke, request.cookies.get(SESSION_COOKIE))
            response = JSONResponse({"signed_out": True}, headers=NO_CACHE)
            self.clear_cookie(response, SESSION_COOKIE)
            return response
