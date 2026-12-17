"""Inspect a retained startup log and current vLLM sources without importing the runtime."""

import argparse
import ast
from hashlib import sha256
import json
from pathlib import Path
import re


FILES = ('utils/extensible_tensor.py', 'utils/vmm_driver.py',
         'v1/worker/extensible_kv_cache.py', 'v1/worker/gpu_worker.py')


def _read(path, limit):
    with Path(path).open('rb') as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError('Input exceeds inspection bound.')
    return raw


def _call(statement, name):
    value = statement.value if isinstance(statement, (ast.Assign, ast.Expr)) else None
    return isinstance(value, ast.Call) and ast.unparse(value.func) == name


def _retry_layout(raw):
    """Recognise only the inspected direct try/create, empty-cache, retry layout."""
    tree = ast.parse(raw)
    for cls in tree.body:
        if not isinstance(cls, ast.ClassDef) or cls.name != '_VirtualBuffer':
            continue
        for method in cls.body:
            if not isinstance(method, ast.FunctionDef) or method.name != '_map_chunk_at':
                continue
            for node in method.body:
                if not isinstance(node, ast.Try) or len(node.body) != 1 or len(node.handlers) != 1:
                    continue
                handler = node.handlers[0]
                if (not isinstance(handler.type, ast.Name) or handler.type.id != 'RuntimeError'
                        or len(handler.body) != 2 or node.orelse or node.finalbody):
                    continue
                if (_call(node.body[0], 'driver.create')
                        and _call(handler.body[0], 'torch.accelerator.empty_cache')
                        and _call(handler.body[1], 'driver.create')):
                    return {'status':'recognised', 'first_create_line':node.body[0].lineno,
                            'empty_cache_line':handler.body[0].lineno,
                            'retry_create_line':handler.body[1].lineno}
    return {'status':'unrecognised'}


def inspect(log, runtime_root):
    """Read fixed source paths and bounded logs; emit no paths, raw messages or device IDs."""
    raw = _read(log, 8 * 1024 * 1024)
    text = raw.decode('utf-8', errors='replace')
    sources = {name:_read(Path(runtime_root)/name, 2 * 1024 * 1024) for name in FILES}
    layout = _retry_layout(sources[FILES[0]])
    # Only the fixed allocator basename/function and integer line are retained.
    frames = sorted({int(line) for line in re.findall(
        r'File "[^"\r\n]*[/\\]extensible_tensor\.py", line (\d{1,7}), in _map_chunk_at\b', text)})
    oom_count = text.count('RuntimeError: GPU driver error 2: out of memory')
    retry_frame = layout['status'] == 'recognised' and layout['retry_create_line'] in frames
    return {
        'schema_version':1, 'scope':'offline log/source inspection; no GPU/runtime imports or model requests',
        'inspection_status':'completed', 'release_decision':'not evaluated',
        'log_sha256':sha256(raw).hexdigest(),
        'current_runtime_source_sha256':{name:sha256(value).hexdigest() for name,value in sources.items()},
        'current_source_retry_layout':layout,
        'retained_log_observations':{'driver_oom_marker_count':oom_count,
                                     'allocator_frame_lines':frames},
        'comparison':{'current_retry_line_present_in_retained_frames':retry_frame,
                      'oom_marker_and_retry_frame_both_present':bool(oom_count and retry_frame)},
        'ultimate_allocation_cause':'unresolved',
        'limits':[
            'Current source hashes are captured after the event; historical byte identity is not established.',
            'Marker/frame co-occurrence is not causal correlation, execution tracing or log authenticity proof.',
            'Repeated traceback markers are not allocation-attempt or independent-failure counts.',
            'No allocation size, granularity, allocator state, reserved capacity or exclusivity is measured.',
            'A recognised retry layout and matching line do not demonstrate that a new retry would succeed.',
            'Exit 0 means readable inspection only; this command cannot approve a release.'
        ]
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--log', type=Path, required=True)
    parser.add_argument('--runtime-root', type=Path, required=True,
                        help='Existing site-packages/vllm directory; read only, never imported.')
    args = parser.parse_args(argv)
    try:
        report = inspect(args.log, args.runtime_root)
    except (OSError, ValueError, SyntaxError):
        print(json.dumps({'schema_version':1, 'inspection_status':'invalid',
                          'release_decision':'not evaluated',
                          'detail':'Startup inputs could not be inspected.'}))
        return 2
    print(json.dumps(report, indent=2, allow_nan=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
