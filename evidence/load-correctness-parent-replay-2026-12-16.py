"""Replay fixed synthetic tests against pinned parent modules; expected exit 1, no model/network."""
import hashlib
import importlib.util
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
REVISION = '37c85ede9f2cddac53f7432bac7ffbfd2262a15c'
PARENT_SHA256 = {'compare_hosting': 'c1d522b3f4e1c44a82a362f054f4609a8c2dd0120d5566da6ca0f706cebcb78a', 'production_review': 'c0929da4b76d1c81e8f6c332559935a9b9504a98d7013770c04ad571e1f8d4f6'}
FIXTURE_LF_SHA256 = {'tests/test_load_correctness_evidence.py': 'ba2c84ee1fc7e044b98a0f2f82065ac789d92843f8d512aabad5b8323afbbba5', 'tests/test_hosting_comparison.py': '2e576ed28eee57e018603de1200eb76bc1414decbd60ff171de8a16daee3e2be', 'tests/test_production_readiness.py': 'aee7c7409be19020470e6ae0598df5003e61f5650b56ebacb816c223bb723568'}


def main():
    for name, expected in FIXTURE_LF_SHA256.items():
        raw = (ROOT / name).read_bytes().replace(b'\r\n', b'\n')
        if hashlib.sha256(raw).hexdigest() != expected:
            raise ValueError('Replay fixture source changed; use the recorded publication revision.')
    sys.path.insert(0, str(ROOT))
    sys.path.insert(0, str(ROOT / 'tests'))
    with tempfile.TemporaryDirectory(prefix='load-contract-parent-') as directory:
        for name, expected in PARENT_SHA256.items():
            raw = subprocess.run(['git', '-C', str(ROOT), 'show', REVISION + ':rehearsal/' + name + '.py'],
                                 capture_output=True, check=True, timeout=10).stdout
            if hashlib.sha256(raw).hexdigest() != expected:
                raise ValueError('Parent source digest mismatch.')
            path = Path(directory) / (name + '.py')
            path.write_bytes(raw)
            key = 'rehearsal.' + name
            spec = importlib.util.spec_from_file_location(key, path)
            module = importlib.util.module_from_spec(spec)
            sys.modules[key] = module
            spec.loader.exec_module(module)
        suite = unittest.defaultTestLoader.loadTestsFromName('test_load_correctness_evidence')
        result = unittest.TextTestRunner().run(suite)
        return int(not result.wasSuccessful())


if __name__ == '__main__':
    raise SystemExit(main())
