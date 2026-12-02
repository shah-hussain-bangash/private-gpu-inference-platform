import asyncio
import unittest

from platform_local.gateway import create_app
from test_gateway import HEADERS, PAYLOAD, TOKEN, client_for


OPERATOR_TOKEN = "local-operator-test-key"
OPERATOR = {"Authorization": f"Bearer {OPERATOR_TOKEN}"}


async def change(client, action, generation, identity=OPERATOR):
    return await client.post(
        f"/internal/releases/{action}",
        headers={**identity, "X-Release-Generation": str(generation)},
    )


class ReleaseTests(unittest.IsolatedAsyncioTestCase):
    async def test_operator_credentials_are_explicit_and_separate(self):
        with self.assertRaises(ValueError):
            create_app(TOKEN, release_token=TOKEN)
        async with client_for(create_app(TOKEN, release_token="")) as client:
            self.assertEqual((await client.get("/internal/releases", headers=OPERATOR)).status_code, 404)
        async with client_for(create_app(TOKEN, release_token=OPERATOR_TOKEN)) as client:
            self.assertEqual((await change(client, "validate", 0, HEADERS)).status_code, 401)
            result = await client.post("/v1/chat/completions", headers=OPERATOR, json=PAYLOAD)
            self.assertEqual(result.status_code, 401)
            self.assertEqual((await client.get("/internal/releases", headers=OPERATOR)).json()["generation"], 0)

    async def test_validate_promote_and_roll_back(self):
        async with client_for(create_app(TOKEN, release_token=OPERATOR_TOKEN)) as client:
            self.assertEqual((await change(client, "promote", 0)).status_code, 409)
            self.assertEqual((await change(client, "validate", 0)).json()["candidate_check"], "passed")
            self.assertEqual((await change(client, "promote", 0)).status_code, 409)
            self.assertEqual((await change(client, "promote", 1)).json()["active_revision"], "local-candidate")
            response = await client.post("/v1/chat/completions", headers=HEADERS, json=PAYLOAD)
            self.assertEqual(response.headers["X-Model-Revision"], "local-candidate")
            self.assertEqual(response.json()["result"], "candidate test response")
            rolled_back = await change(client, "rollback", 2)
            self.assertEqual(rolled_back.json(), {
                "active_revision": "local-stable", "candidate_check": "pending", "generation": 3,
            })
            response = await client.post("/v1/chat/completions", headers=HEADERS, json=PAYLOAD)
            self.assertEqual(response.headers["X-Model-Revision"], "local-stable")
            self.assertEqual(response.json()["result"], "local test response")
            self.assertEqual((await change(client, "promote", 3)).status_code, 409)

    async def test_candidate_that_fails_arabic_smoke_is_never_promoted(self):
        async def failed_candidate(request):
            yield "expected" if request.messages[0].content.isascii() else " "

        app = create_app(TOKEN, release_token=OPERATOR_TOKEN, candidate_backend=failed_candidate)
        async with client_for(app) as client:
            self.assertEqual((await change(client, "validate", 0)).json()["candidate_check"], "failed")
            self.assertEqual((await change(client, "promote", 1)).status_code, 409)
            response = await client.post("/v1/chat/completions", headers=HEADERS, json=PAYLOAD)
            self.assertEqual(response.headers["X-Model-Revision"], "local-stable")

    async def test_stream_pins_revision_across_rollback(self):
        entered = asyncio.Event()
        proceed = asyncio.Event()

        async def candidate(request):
            if request.stream:
                entered.set()
                await proceed.wait()
            yield "candidate"

        app = create_app(TOKEN, release_token=OPERATOR_TOKEN, candidate_backend=candidate)
        async with client_for(app) as client:
            self.assertEqual((await change(client, "validate", 0)).status_code, 200)
            self.assertEqual((await change(client, "promote", 1)).status_code, 200)
            pending = asyncio.create_task(client.post(
                "/v1/chat/completions", headers=HEADERS, json={**PAYLOAD, "stream": True},
            ))
            try:
                await asyncio.wait_for(entered.wait(), 2)
                self.assertEqual((await change(client, "rollback", 2)).status_code, 200)
                other = await client.post("/v1/chat/completions", headers=HEADERS, json=PAYLOAD)
                self.assertEqual(other.headers["X-Model-Revision"], "local-stable")
            finally:
                proceed.set()
                original = await pending
            self.assertEqual(original.headers["X-Model-Revision"], "local-candidate")
            self.assertIn('"delta": "candidate"', original.text)
            self.assertIn('"type": "completed"', original.text)
