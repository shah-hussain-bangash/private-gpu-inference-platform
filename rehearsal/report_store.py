"""Shared atomic JSON report persistence; not a power-loss durability guarantee."""

import json
import os
from pathlib import Path
import tempfile


def checked_output(output, source_root):
    path = Path(output).absolute()
    root = Path(source_root).resolve()
    # os.replace replaces a leaf symlink itself; its parent is the write location.
    if path.parent.resolve().is_relative_to(root) or path.resolve().is_relative_to(root):
        raise ValueError('Keep reports outside the source checkout to preserve pinned inputs.')
    return path


def write_report(output, report):
    """Replace only a complete flushed report; failed writes preserve the old file."""
    output = Path(output)
    payload = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=output.parent,
                prefix=f'.{output.name}.',suffix='.tmp',delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary,output)
    finally:
        if temporary is not None:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                pass  # Best effort; never hide the persistence failure.
