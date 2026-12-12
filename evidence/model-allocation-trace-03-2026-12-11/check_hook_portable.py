"""Load exact archived controls even when Python already has another sitecustomize."""
import importlib.util
import os
from pathlib import Path
import sys
import unittest


def load(name,path):
    spec = importlib.util.spec_from_file_location(name,path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    if os.environ.get('OWNED_ALLOCATION_TRACE_DIR'):
        raise ValueError('CPU reproduction requires tracing activation to be unset.')
    root = Path(__file__).resolve().parent
    probe = load('_archived_allocation_hook',root/'sitecustomize.py')
    previous = sys.modules.get('sitecustomize')
    try:
        sys.modules['sitecustomize'] = probe
        controls = load('_archived_allocation_controls',root/'check_hook.py')
    finally:
        if previous is None:
            sys.modules.pop('sitecustomize',None)
        else:
            sys.modules['sitecustomize'] = previous
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromModule(controls))
    return 0 if result.wasSuccessful() else 1


if __name__ == '__main__':
    raise SystemExit(main())
