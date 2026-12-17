"""Separate application and release identities for the durable gateway."""

import hmac
import json
from collections.abc import Awaitable, Callable

import httpx
from fastapi import Request


class IdentityUnavailable(Exception):
    pass


RoleChecker = Callable[[Request, str], Awaitable[str | None]]


def valid_bearer(token) -> bool:
    return isinstance(token, str) and 1 <= len(token) <= 4096 and token.isascii() and not any(c.isspace() for c in token)


def bearer(request: Request) -> str | None:
    header = request.headers.get("Authorization", "")
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not valid_bearer(token):
        return None
    return token


class LocalIdentity:
    def __init__(self, application: str, operator: str):
        if not application or not operator or application == operator:
            raise ValueError("Configure distinct application and operator tokens.")
        self.tokens = {"inference": application.encode(), "release": operator.encode()}

    async def __call__(self, request: Request, role: str) -> str | None:
        token = bearer(request)
        if token is not None and role in self.tokens and hmac.compare_digest(token.encode(), self.tokens[role]):
            return f"local-{role}"
        return None


class IntrospectionIdentity:
    def __init__(
        self, *, endpoint: str, issuer: str, audience: str, client_id: str, client_secret: str,
        scopes: dict[str, str], transport=None,
    ):
        self.endpoint = endpoint
        self.issuer = issuer
        self.audience = audience
        self.credentials = (client_id, client_secret)
        self.scopes = scopes
        self.transport = transport

    async def __call__(self, request: Request, role: str) -> str | None:
        token = bearer(request)
        if role in {"release", "operations", "validate", "promote"} and "authorization" not in request.headers:
            token = getattr(request.state, "browser_operator_token", None)
        return await self.check_token(token, role)

    async def check_token(self, token: str | None, role: str) -> str | None:
        required_scope = self.scopes.get(role)
        if not valid_bearer(token) or required_scope is None:
            return None
        try:
            async with httpx.AsyncClient(
                timeout=3, trust_env=False, follow_redirects=False, transport=self.transport,
            ) as client:
                async with client.stream(
                    "POST", self.endpoint, auth=self.credentials,
                    data={"token": token, "token_type_hint": "access_token"},
                ) as response:
                    response.raise_for_status()
                    payload = bytearray()
                    async for chunk in response.aiter_bytes():
                        if len(payload) + len(chunk) > 16_384:
                            raise ValueError("Introspection response too large")
                        payload.extend(chunk)
            claims = json.loads(payload)
        except (httpx.HTTPError, ValueError) as error:
            raise IdentityUnavailable from error
        if not isinstance(claims, dict) or claims.get("active") is not True:
            return None
        audience = claims.get("aud")
        if isinstance(audience, str):
            audience = [audience]
        scope = claims.get("scope")
        subject = claims.get("sub")
        if (
            claims.get("iss") != self.issuer or not isinstance(audience, list) or self.audience not in audience
            or not isinstance(scope, str) or required_scope not in scope.split()
            or not isinstance(subject, str) or not 1 <= len(subject) <= 200 or not subject.isprintable()
        ):
            return None
        return subject
