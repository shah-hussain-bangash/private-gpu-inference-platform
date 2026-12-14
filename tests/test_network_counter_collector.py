"""Owned executable stubs prove collector refusal/ownership without cluster access."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from test_network_counters import raw


@unittest.skipUnless(os.name == "posix" and shutil.which("bash") and shutil.which("timeout"),
                     "Requires POSIX shell and timeout tools.")
class CollectorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.log = self.root / "calls.jsonl"
        program = r"""#!/usr/bin/env python3
import json,os,sys
from pathlib import Path
args=sys.argv[1:]
with Path(os.environ['COUNTER_TEST_LOG']).open('a') as stream:
    stream.write(json.dumps([Path(sys.argv[0]).name,*args])+'\n')
if Path(sys.argv[0]).name=='kubectl':
    if 'current-context' in args: print(os.environ['COUNTER_TEST_CONTEXT'])
    elif 'view' in args: print(os.environ['COUNTER_TEST_SERVER'])
    elif 'get' in args:
        if os.environ.get('COUNTER_TEST_INVENTORY_FAIL')=='1': raise SystemExit(1)
        print('pod/owned-gateway')
    elif 'exec' in args: sys.stdout.write(os.environ['COUNTER_TEST_RAW'])
    else: raise SystemExit(2)
else:
    if 'inspect' in args: print(os.environ['COUNTER_TEST_OWNER'])
    elif 'exec' in args: sys.stdout.write(os.environ['COUNTER_TEST_RAW'])
    else: raise SystemExit(2)
"""
        for name in ("kubectl", "docker"):
            path = self.root / name; path.write_text(program); path.chmod(0o700)
        self.env = {**os.environ, "PATH": str(self.root) + os.pathsep + str(Path(sys.executable).parent)
                    + os.pathsep + os.environ.get("PATH", ""), "COUNTER_TEST_LOG": str(self.log),
                    "COUNTER_TEST_CONTEXT": "kind-inference-cpu-admission", "COUNTER_TEST_SERVER": "https://127.0.0.1:12345",
                    "COUNTER_TEST_OWNER": "inference-cpu-admission", "COUNTER_TEST_RAW": raw().decode()}

    def run_collector(self):
        return subprocess.run(["bash", "rehearsal/collect_network_counters.sh"], env=self.env,
                              capture_output=True, text=True, timeout=15)

    def calls(self):
        return [json.loads(line) for line in self.log.read_text().splitlines()]

    def test_wrong_context_or_nonloopback_refuses_before_exec_or_docker(self):
        for field, value in (("COUNTER_TEST_CONTEXT", "unrelated-project"),
                             ("COUNTER_TEST_SERVER", "https://remote.example")):
            with self.subTest(field=field):
                old = self.env[field]; self.env[field] = value
                self.log.unlink(missing_ok=True)
                result = self.run_collector()
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                self.assertFalse(any("exec" in call or call[0] == "docker" for call in self.calls()))
                self.env[field] = old

    def test_node_with_wrong_owner_is_never_executed_and_is_unavailable(self):
        self.env["COUNTER_TEST_OWNER"] = "other-project"
        result = self.run_collector()
        self.assertEqual(result.returncode, 0, result.stderr)
        rows = {row["source"]: row for row in map(json.loads, result.stdout.splitlines())}
        self.assertTrue(rows["caller"]["available"])
        self.assertTrue(rows["gateway-owned-gateway"]["available"])
        self.assertFalse(rows["node"]["available"])
        self.assertFalse(any(call[0] == "docker" and "exec" in call for call in self.calls()))

    def test_approved_fixture_collects_only_fixed_proc_commands(self):
        result = self.run_collector()
        self.assertEqual(result.returncode, 0, result.stderr)
        rows = list(map(json.loads, result.stdout.splitlines()))
        self.assertEqual({row["source"] for row in rows}, {"caller", "node", "gateway-owned-gateway"})
        self.assertTrue(all(row["available"] for row in rows))
        for call in self.calls():
            if "exec" in call:
                self.assertEqual(call[-1], "cat /proc/sys/kernel/random/boot_id; readlink /proc/self/ns/net; cat /proc/net/netstat")
        self.assertNotIn("11111111-2222-3333-4444-555555555555", result.stdout)

    def test_gateway_inventory_failure_is_explicit_and_never_executes_gateway(self):
        self.env["COUNTER_TEST_INVENTORY_FAIL"] = "1"
        result = self.run_collector()
        self.assertEqual(result.returncode, 0, result.stderr)
        rows = {row["source"]: row for row in map(json.loads, result.stdout.splitlines())}
        self.assertFalse(rows["gateway-inventory"]["available"])
        self.assertFalse(any("exec" in call and "gpu-rehearsal" in call for call in self.calls()))

    def test_unreadable_counter_data_is_retained_as_unavailable(self):
        self.env["COUNTER_TEST_RAW"] = ""
        result = self.run_collector()
        self.assertEqual(result.returncode, 0, result.stderr)
        rows = list(map(json.loads, result.stdout.splitlines()))
        self.assertEqual(len(rows), 3)
        self.assertTrue(all(row["available"] is False for row in rows))


if __name__ == "__main__":
    unittest.main()
