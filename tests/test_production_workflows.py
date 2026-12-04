from argparse import Namespace
from base64 import urlsafe_b64encode
from hashlib import sha256
from importlib.util import find_spec
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import httpx

from deploy.apply_enterprise import deploy
from deploy.enterprise_stage import gpu_objects
from platform_local.browser_sso import BrowserSSOSettings
from platform_local.managed_gateway import build_managed_gateway
from platform_local.platform_auth import IntrospectionIdentity
from rehearsal.audit_ship import archive_batch, archive_cursor
from rehearsal.operations_demo import FixtureRevision
from test_operations_platform import configuration


@unittest.skipUnless(find_spec("cryptography"), "Requires enterprise encryption dependencies.")
class BrowserSignInTests(unittest.IsolatedAsyncioTestCase):
    async def test_callback_grants_release_cookie_and_enforces_origin(self):
        from cryptography.fernet import Fernet

        with tempfile.TemporaryDirectory() as temp:
            forms = []
            provider = "https://login.fixture"
            access = "browser-fixture-access"

            def authority(request):
                form = parse_qs(request.content.decode())
                if request.url.path == "/token":
                    forms.append(form)
                    return httpx.Response(200, json={"access_token": access, "token_type": "Bearer", "expires_in": 300})
                active = form.get("token") == [access]
                return httpx.Response(200, json={"active": active, "iss": provider, "aud": "gpuops",
                                                 "scope": "release", "sub": "browser-operator"})

            transport = httpx.MockTransport(authority)
            identity = IntrospectionIdentity(endpoint=provider + "/introspect", issuer=provider, audience="gpuops",
                                            client_id="fixture-introspection", client_secret="fixture-secret",
                                            scopes={"release": "release", "inference": "inference"}, transport=transport)
            origin = "https://gateway.fixture"
            settings = BrowserSSOSettings(origin, provider + "/authorize", provider + "/token", "fixture-browser",
                                          "fixture-client-secret", "release", Fernet.generate_key().decode(), transport)
            app = build_managed_gateway(
                configuration(), Path(temp) / "state.sqlite3", identity, browser_sso=settings,
                backend_factory=lambda spec: FixtureRevision(spec.name),
            )
            async with httpx.AsyncClient(base_url=origin, transport=httpx.ASGITransport(app=app)) as client:
                self.assertTrue((await client.get("/operations/config")).json()["browser_sso"])
                start = await client.get("/operations/identity/sign-in?view=audit")
                self.assertEqual(start.status_code, 303)
                issued = parse_qs(urlsplit(start.headers["location"]).query)
                self.assertEqual(issued["code_challenge_method"], ["S256"])
                rejected = await client.get("/operations/identity/callback", params={"state": "wrong", "code": "fixture"})
                self.assertIn("sso-error", rejected.headers["location"])
                self.assertEqual(forms, [])
                start = await client.get("/operations/identity/sign-in?view=audit")
                issued = parse_qs(urlsplit(start.headers["location"]).query)
                callback = await client.get("/operations/identity/callback",
                                            params={"state": issued["state"][0], "code": "fixture"})
                self.assertEqual(callback.headers["location"], "/operations/#audit")
                self.assertIn("HttpOnly", callback.headers["set-cookie"])
                self.assertNotIn(access, callback.headers["set-cookie"])
                verifier = forms[0]["code_verifier"][0]
                challenge = urlsafe_b64encode(sha256(verifier.encode()).digest()).rstrip(b"=").decode()
                self.assertEqual(issued["code_challenge"], [challenge])
                session = (await client.get("/internal/operations/session")).raise_for_status()
                self.assertTrue(session.json()["browser_session"])
                cross_origin = await client.patch("/internal/operations/production-review",
                                                  headers={"Origin": "https://other.fixture", "X-Operations-Console": "1"})
                self.assertEqual(cross_origin.status_code, 403)
                self.assertEqual((await client.post("/v1/chat/completions", json={})).status_code, 401)
                await self.assert_logout(client, origin)

    async def assert_logout(self, client, origin):
        logout = await client.post("/operations/identity/sign-out",
                                   headers={"Origin": origin, "X-Operations-Console": "1"})
        self.assertEqual(logout.status_code, 200)
        self.assertEqual((await client.get("/internal/operations/session")).status_code, 401)


class ProductionWorkflowTests(unittest.TestCase):
    def test_per_pod_scaler_owns_replicas_and_deployment_is_zone_aware(self):
        revision = configuration().revisions[0]
        target = {"image": "example.test/worker@" + revision.runtime_digest,
                  "model_pvc": "weights", "tls_secret": "worker-tls", "auth_secret": "worker-token",
                  "manifest_configmap": "worker-manifest", "autoscaling":
                      {"min_replicas": 2, "max_replicas": 4, "target_waiting_requests": 2}}
        by_kind = {obj["kind"]: obj for obj in gpu_objects("staging", "example.test/gateway", revision, target)}
        self.assertNotIn("replicas", by_kind["Deployment"]["spec"])
        self.assertEqual(by_kind["HorizontalPodAutoscaler"]["spec"]["metrics"][0]["type"], "Pods")
        self.assertEqual(by_kind["PodDisruptionBudget"]["spec"]["maxUnavailable"], 1)
        self.assertIn("topologySpreadConstraints", by_kind["Deployment"]["spec"]["template"]["spec"])
        with self.assertRaises(ValueError):
            list(gpu_objects("staging", "example.test/gateway", revision, {**target, "replicas": 2}))

    def test_independent_audit_archive_detects_gaps(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            first = {"cursor": 2, "events": [{"generation": 1}, {"generation": 2}]}
            receipt = archive_batch(directory, 0, first)
            self.assertEqual((receipt["first"], receipt["last"]), (1, 2))
            self.assertEqual(archive_cursor(directory), 2)
            with self.assertRaises(FileExistsError):
                archive_batch(directory, 0, first)
            with self.assertRaises(ValueError):
                archive_batch(directory, 2, {"cursor": 4, "events": [{"generation": 4}]})
            self.assertEqual(archive_cursor(directory), 2)

    def test_deploy_requires_exact_revision_and_approved_context(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            args = Namespace(config=path / "platform.json", signature=path / "sig", public_key=path / "key",
                             gpu_targets=path / "targets.json", namespace="staging", image="image",
                             origin="https://gateway.fixture", budget=None, billing_pvc=None,
                             evidence_deployment=None, audit_pvc=None, context="approved",
                             expected_revision="a" * 40, apply=False, offline_check=False)
            args.config.write_text(configuration().model_dump_json())
            args.signature.write_text("fixture")
            args.gpu_targets.write_text(json.dumps({"stable": {}}))
            with patch("deploy.apply_enterprise.render", return_value="signed-manifest") as renderer, patch(
                "deploy.apply_enterprise.subprocess.run"
            ) as run:
                args.context = None
                args.offline_check = True
                self.assertEqual(deploy(args), {
                    "mode": "offline-check", "revision": "a" * 40, "namespace": "staging",
                    "workers": ["stable"], "manifest_sha256": sha256(b"signed-manifest").hexdigest(),
                })
                renderer.assert_called_once()
                args.expected_revision = "b" * 40
                with self.assertRaisesRegex(ValueError, "approved Git revision"):
                    deploy(args)
                run.assert_not_called()
                args.expected_revision = "a" * 40
                args.offline_check = False
                with self.assertRaisesRegex(ValueError, "Kubernetes context"):
                    deploy(args)
                run.assert_not_called()
                args.context = "approved"
            with patch("deploy.apply_enterprise.render", return_value="signed-manifest"), patch(
                "deploy.apply_enterprise.subprocess.run"
            ) as run, patch.dict("os.environ", {"PLATFORM_APPROVED_KUBE_CONTEXT": "different"}):
                self.assertEqual(deploy(args)["mode"], "server-dry-run")
                self.assertIn("--dry-run=server", run.call_args.args[0])
                args.apply = True
                with self.assertRaises(ValueError):
                    deploy(args)
                self.assertTrue(all("--dry-run=server" in call.args[0] for call in run.call_args_list))
            with patch("deploy.apply_enterprise.render", return_value="signed-manifest"), patch(
                "deploy.apply_enterprise.subprocess.run"
            ) as run, patch.dict("os.environ", {"PLATFORM_APPROVED_KUBE_CONTEXT": "approved"}):
                self.assertEqual(deploy(args)["mode"], "applied-and-ready")
                self.assertEqual(run.call_count, 4)
                self.assertIn("deployment/model-stable", run.call_args_list[2].args[0])
