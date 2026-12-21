"""Staging role probes require coherent protocol responses, separate from answer quality."""
from contextlib import redirect_stderr, redirect_stdout
import io
import json
import os
from pathlib import Path
import unittest
from unittest.mock import patch

import httpx
from rehearsal import staging_checks as staging
import test_restore_copy_budget as budget_fixtures

APP, OPS = "synthetic-application", "synthetic-operator"
BASE_BODY = {"result": "synthetic text", "model": "public-model-alias", "request_id": "fixture-request"}
BASE_HEADERS = {"X-Request-ID": "fixture-request", "X-Model-Revision": "stable"}
TARGET_PATHS = {"upstream_ready": "/readyz", "application_identity_served": "/v1/chat/completions",
                "operator_identity_can_read_release": "/internal/releases"}


def valid_response(request):
    credential = request.headers.get("Authorization")
    if request.url.path == "/readyz":
        return httpx.Response(200, json={"status": "upstream-healthy"})
    if request.url.path == "/internal/releases":
        return (httpx.Response(200, json={"active": "stable", "generation": 0})
                if credential == "Bearer " + OPS else httpx.Response(403, json={}))
    return (httpx.Response(200, json=BASE_BODY, headers=BASE_HEADERS)
            if credential == "Bearer " + APP else httpx.Response(401, json={}))


def handler_for(flag, replacement, calls):
    def handler(request):
        calls.append((request.method, request.url.path, request.headers.get("Authorization")))
        target = (request.url.path == TARGET_PATHS[flag] and
                  (flag == "upstream_ready" or request.headers.get("Authorization") ==
                   "Bearer " + (APP if flag == "application_identity_served" else OPS)))
        return replacement() if target else valid_response(request)
    return handler


class StagingResponseContractTests(unittest.IsolatedAsyncioTestCase):
    async def probe(self, flag, replacement):
        calls = []
        async with httpx.AsyncClient(base_url="https://fixture.example",
                                     transport=httpx.MockTransport(handler_for(flag, replacement, calls))) as client:
            report = await staging.check_identity(client, APP, OPS)
        self.assertEqual(len(calls), 7)
        self.assertEqual(len(report), 7)
        self.assertTrue(all(type(value) is bool for value in report.values()))
        self.assertTrue(all(value for name, value in report.items() if name != flag))
        return report, calls

    async def test_positive_alias_and_nonmatching_answer_do_not_become_quality_scoring(self):
        response = lambda: httpx.Response(200, json={**BASE_BODY, "result": "not the expected benchmark answer"},
                                          headers=BASE_HEADERS)
        report, calls = await self.probe("application_identity_served", response)
        self.assertTrue(all(report.values()))
        self.assertEqual(sum(credential == "Bearer " + APP for _, _, credential in calls), 2)
        self.assertEqual(sum(credential == "Bearer " + OPS for _, _, credential in calls), 2)
        self.assertEqual(sum(credential is None for _, _, credential in calls), 2)

    async def test_truthy_application_fields_require_nonblank_utf8_text(self):
        changes = [
            {"result": value} for value in (["synthetic"], {"text": "synthetic"}, True, 7, "", "   ", None, "\ud800")
        ] + [{"model": value} for value in (True, ["model"], "", "\ud800")] + [
            {"request_id": value} for value in (True, ["fixture-request"], "", "\ud800")
        ]
        for change in changes:
            with self.subTest(change=repr(change)):
                report, _ = await self.probe("application_identity_served",
                    lambda: httpx.Response(200, content=json.dumps({**BASE_BODY, **change}).encode("utf-8"),
                                           headers={"Content-Type": "application/json", **BASE_HEADERS}))
                self.assertFalse(report["application_identity_served"])

    async def test_request_correlation_and_unique_protocol_headers_are_required(self):
        variants = [
            [("Content-Type", "application/json"), ("X-Model-Revision", "stable")],
            [("Content-Type", "application/json"), ("X-Request-ID", "wrong"), ("X-Model-Revision", "stable")],
            [("Content-Type", "application/json"), ("X-Request-ID", "fixture-request"),
             ("X-Request-ID", "fixture-request"), ("X-Model-Revision", "stable")],
            [("Content-Type", "application/json"), ("X-Request-ID", "fixture-request")],
            [("Content-Type", "application/json"), ("X-Request-ID", "fixture-request"), ("X-Model-Revision", " ")],
            [("Content-Type", "application/json"), ("X-Request-ID", "fixture-request"),
             ("X-Model-Revision", "stable"), ("X-Model-Revision", "stable")],
            [("X-Request-ID", "fixture-request"), ("X-Model-Revision", "stable")],
            [("Content-Type", "text/html"), *BASE_HEADERS.items()],
            [("Content-Type", "application/json"), ("Content-Type", "application/json"), *BASE_HEADERS.items()],
        ]
        for headers in variants:
            with self.subTest(headers=headers):
                report, _ = await self.probe("application_identity_served",
                    lambda: httpx.Response(200, content=json.dumps(BASE_BODY).encode(), headers=headers))
                self.assertFalse(report["application_identity_served"])

    async def test_release_active_and_generation_types_are_strict(self):
        changes = [{"active": value} for value in (["stable"], {"name": "stable"}, True, 7, "", " ", None, "\ud800")]
        changes += [{"generation": value} for value in (True, False, -1, 1.0, "0", None)]
        changes += [{"missing": "generation"}, {"missing": "active"}]
        for change in changes:
            body = {"active": "stable", "generation": 0, **change}
            if "missing" in body:
                body.pop(body.pop("missing"))
            with self.subTest(change=repr(change)):
                report, _ = await self.probe("operator_identity_can_read_release",
                                             lambda: httpx.Response(200, content=json.dumps(body).encode("utf-8"),
                                                                   headers={"Content-Type": "application/json"}))
                self.assertFalse(report["operator_identity_can_read_release"])

    async def test_ambiguous_nonobject_and_invalid_json_are_failed_flags_without_crashes(self):
        valid = {"upstream_ready": {"status": "upstream-healthy"},
                 "application_identity_served": BASE_BODY,
                 "operator_identity_can_read_release": {"active": "stable", "generation": 0}}
        keys = {"upstream_ready": "status", "application_identity_served": "result",
                "operator_identity_can_read_release": "active"}
        for flag, body in valid.items():
            key = keys[flag]
            raw = json.dumps(body)
            duplicate = '{"' + key + '":null,' + raw[1:]
            raws = [b"not-json", b"{", b"\xff", b"[]", b"null", b'"text"', b"7",
                    duplicate.encode(), raw[:-1].encode() + b',"extra":NaN}',
                    raw[:-1].encode() + b',"extra":Infinity}', raw[:-1].encode() + b',"extra":1e999}']
            for content in raws:
                with self.subTest(flag=flag, content=repr(content)):
                    report, _ = await self.probe(flag, lambda: httpx.Response(
                        200, content=content, headers={"Content-Type": "application/json", **BASE_HEADERS}))
                    self.assertFalse(report[flag])

    async def test_non200_and_mixed_error_success_objects_never_pass(self):
        valid = {"upstream_ready": {"status": "upstream-healthy"},
                 "application_identity_served": BASE_BODY,
                 "operator_identity_can_read_release": {"active": "stable", "generation": 0}}
        for flag, body in valid.items():
            for status in (201, 202, 206, 304, 500):
                with self.subTest(flag=flag, status=status):
                    report, _ = await self.probe(flag, lambda: httpx.Response(
                        status, json=body, headers=BASE_HEADERS))
                    self.assertFalse(report[flag])
            for error in (None, {}, {"message": "PRIVATE-synthetic"}):
                with self.subTest(flag=flag, error=error):
                    report, _ = await self.probe(flag, lambda: httpx.Response(
                        200, json={**body, "error": error}, headers=BASE_HEADERS))
                    self.assertFalse(report[flag])
                    self.assertNotIn("PRIVATE", json.dumps(report))


class StagingResponseCollectorTests(unittest.TestCase):
    def test_cli_keeps_valid_restore_but_fails_malformed_application_observation(self):
        fixture = budget_fixtures.RestoreCopyBudgetTests(
            "test_real_exclusive_lock_times_out_cleans_owned_restore_and_allows_explicit_retry")
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        before = fixture.store.status(), fixture.store.history(0, 100)
        output, errors, calls = io.StringIO(), io.StringIO(), []
        real_client = httpx.AsyncClient
        handler = handler_for("application_identity_served",
                              lambda: httpx.Response(200, json={**BASE_BODY, "result": ["PRIVATE-synthetic"]},
                                                     headers=BASE_HEADERS), calls)
        with patch.object(staging.httpx, "AsyncClient",
                          side_effect=lambda **kwargs: real_client(transport=httpx.MockTransport(handler), **kwargs)), \
                patch.dict(os.environ, {"LOCAL_GATEWAY_TOKEN": APP, "LOCAL_RELEASE_TOKEN": OPS}), \
                patch("sys.argv", ["staging", "--origin", "https://fixture.example", "--deployment", "fixture",
                                   "--revision", "a"*40, "--state-db", str(fixture.source), "--fixture"]), \
                redirect_stdout(output), redirect_stderr(errors):
            code = staging.main()
        report = json.loads(output.getvalue())
        self.assertEqual(code, 1)
        self.assertFalse(report["identity"]["application_identity_served"])
        self.assertTrue(all(value for key, value in report["identity"].items() if key != "application_identity_served"))
        self.assertTrue(report["restore"]["release_state_preserved"])
        self.assertEqual(len(calls), 7)
        self.assertEqual((fixture.store.status(), fixture.store.history(0, 100)), before)
        self.assertNotIn("PRIVATE", output.getvalue())
        self.assertEqual(errors.getvalue(), "")


if __name__ == "__main__":
    unittest.main()
