import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx

from rehearsal.dashboard_app import create_app
from rehearsal.operations_demo import create_app as operations_demo


class DashboardDemoTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=create_app()), base_url="http://dashboard",
        )
        self.addAsyncCleanup(self.client.aclose)

    async def test_dashboard_and_assets(self):
        page = await self.client.get("/")
        self.assertEqual(page.status_code, 200)
        self.assertIn("Inference playground", page.text)
        self.assertIn("frame-ancestors 'none'", page.headers["Content-Security-Policy"])
        for asset in ("dashboard.css", "dashboard.js", "gpu-rack-aisle.webp", "accelerator-hardware.webp"):
            self.assertEqual((await self.client.get(f"/assets/{asset}")).status_code, 200)
        for image in ("gpu-rack-aisle.webp", "accelerator-hardware.webp"):
            response = await self.client.get(f"/assets/{image}")
            self.assertEqual(response.headers["content-type"], "image/webp")

    async def test_portfolio_link_assets_and_demo_boundaries(self):
        index = await self.client.get("/")
        self.assertIn('href="/portfolio/"', index.text)
        page = await self.client.get("/portfolio/")
        self.assertEqual(page.status_code, 200)
        self.assertIn("Guided release rehearsal", page.text)
        self.assertIn("GPU staging pending", page.text)
        self.assertEqual(page.headers["cache-control"], "no-store")
        self.assertIn("connect-src 'self'", page.headers["content-security-policy"])
        for asset in ("portfolio.css", "portfolio.js"):
            self.assertEqual((await self.client.get(f"/assets/{asset}")).status_code, 200)
        self.assertEqual((await self.client.post("/demo/release")).status_code, 403)
        self.assertEqual((await self.client.get("/ops/operations/")).status_code, 404)

    async def test_portfolio_directory_covers_operator_views_and_specialized_panels(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.dict("os.environ", {"PLATFORM_DEMO_OPERATIONS_DB": str(Path(directory) / "demo.sqlite3")}):
                app = operations_demo()
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://demo") as client:
                portfolio = (await client.get("/portfolio/")).text
                console = (await client.get("/ops/operations/")).text
                destinations = set(re.findall(r'data-console-hash="([^"]+)"', portfolio))
                workspaces = set(re.findall(r'data-workspace="([^"]+)"', console))
                panels = set(re.findall(r'id="(readiness-pane-[^"]+)"', console))
                self.assertEqual(len(workspaces), 12)
                self.assertEqual(destinations, workspaces | (panels - {"readiness-pane-evidence"}))
                self.assertEqual(console.count("data-capability-status="), 17)
                self.assertIn('href="../../portfolio/"', console)
                self.assertEqual((await client.get("/demo/status")).json()["operations_console"], "/ops/operations/")
                self.assertEqual((await client.get("/ops/internal/operations/overview")).status_code, 401)

    async def test_probe_counts_both_languages(self):
        self.assertEqual((await self.client.get("/healthz")).json(), {"status": "alive"})
        self.assertEqual((await self.client.get("/demo/status")).json()["completed"], 0)
        for language, expected in (("en", "approved"), ("ar", "موافق")):
            result = await self.client.post(f"/demo/inference/{language}", headers={"X-Demo-Request": "1"})
            self.assertEqual(result.status_code, 200)
            self.assertEqual(result.json()["output"], expected)
            self.assertTrue(result.json()["exact"])
        self.assertEqual((await self.client.get("/demo/status")).json()["completed"], 2)

    async def test_probe_requires_marker_and_known_language(self):
        self.assertEqual((await self.client.post("/demo/inference/en")).status_code, 403)
        invalid = await self.client.post("/demo/inference/other", headers={"X-Demo-Request": "1"})
        self.assertEqual(invalid.status_code, 422)
        self.assertEqual((await self.client.post("/v1/chat/completions")).status_code, 404)
