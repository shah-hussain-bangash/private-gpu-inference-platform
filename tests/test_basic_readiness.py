"""Strict basic-gateway readiness using controlled callbacks; no worker or socket."""
import asyncio
import unittest
from unittest.mock import AsyncMock

from platform_local.gateway import create_app
from test_gateway import TOKEN, client_for


class BasicReadinessTests(unittest.IsolatedAsyncioTestCase):
    async def test_truthy_nonboolean_results_never_report_healthy(self):
        values = ({"ready": True, "detail": "PRIVATE-probe-data"}, "PRIVATE-ready",
                  1, 1.0, ["PRIVATE-ready"])
        for value in values:
            with self.subTest(kind=type(value).__name__):
                probe = AsyncMock(return_value=value)
                async with client_for(create_app(TOKEN, readiness_check=probe)) as client:
                    with self.assertLogs("platform_local.gateway", level="WARNING") as logs:
                        response = await client.get("/readyz")
                        self.assertEqual(response.status_code, 503)
                    self.assertEqual(response.json(), {"status": "upstream-unavailable"})
                    self.assertNotIn("PRIVATE", response.text + "\n".join(logs.output))
                    self.assertIn("non-boolean", "\n".join(logs.output))
                    probe.assert_awaited_once()

    async def test_boolean_contract_and_liveness_remain_separate(self):
        probe = AsyncMock(return_value=False)
        async with client_for(create_app(TOKEN, readiness_check=probe)) as client:
            with self.assertNoLogs("platform_local.gateway", level="WARNING"):
                self.assertEqual((await client.get("/readyz")).status_code, 503)
                self.assertEqual((await client.get("/healthz")).json(), {"status": "alive"})
                probe.return_value = True
                response = await client.get("/readyz")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json(), {"status": "upstream-healthy"})
            self.assertEqual(probe.await_count, 2)

    async def test_falsey_nonboolean_result_is_unready_without_payload_logging(self):
        for value in (None, {}, [], "", 0):
            with self.subTest(kind=type(value).__name__):
                async with client_for(create_app(
                        TOKEN, readiness_check=AsyncMock(return_value=value))) as client:
                    with self.assertLogs("platform_local.gateway", level="WARNING") as logs:
                        response = await client.get("/readyz")
                    self.assertEqual(response.status_code, 503)
                    self.assertEqual(len(logs.output), 1)
                    self.assertIn("non-boolean", logs.output[0])

    async def test_callback_fault_is_sanitized_and_a_later_true_result_can_be_ready(self):
        probe = AsyncMock(side_effect=RuntimeError("PRIVATE-exception-detail"))
        async with client_for(create_app(TOKEN, readiness_check=probe)) as client:
            with self.assertLogs("platform_local.gateway", level="WARNING") as logs:
                response = await client.get("/readyz")
            self.assertEqual(response.status_code, 503)
            self.assertNotIn("PRIVATE", response.text + "\n".join(logs.output))
            probe.side_effect = None
            probe.return_value = True
            self.assertEqual((await client.get("/readyz")).status_code, 200)

    async def test_timeout_and_external_cancellation_finalize_the_owned_probe(self):
        for cancel in (False, True):
            with self.subTest(cancel=cancel):
                entered, closed = asyncio.Event(), asyncio.Event()

                async def probe():
                    try:
                        entered.set()
                        await asyncio.Future()
                    finally:
                        closed.set()

                async with client_for(create_app(
                        TOKEN, readiness_check=probe, timeout_seconds=1 if cancel else 0.03)) as client:
                    if cancel:
                        with self.assertNoLogs("platform_local.gateway", level="WARNING"):
                            task = asyncio.create_task(client.get("/readyz"))
                            try:
                                await asyncio.wait_for(entered.wait(), 1)
                                task.cancel()
                                with self.assertRaises(asyncio.CancelledError):
                                    await task
                            finally:
                                if not task.done():
                                    task.cancel()
                                await asyncio.gather(task, return_exceptions=True)
                    else:
                        with self.assertLogs("platform_local.gateway", level="WARNING"):
                            response = await client.get("/readyz")
                        self.assertEqual(response.status_code, 503)
                    self.assertTrue(closed.is_set())

    async def test_missing_callback_reports_local_fixture_status_only(self):
        async with client_for(create_app(TOKEN)) as client:
            response = await client.get("/readyz")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "local-test-backend"})


if __name__ == "__main__":
    unittest.main()
