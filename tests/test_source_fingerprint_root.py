"""Real disposable Git inventory checks; no model or genuine label approval."""

from hashlib import sha256
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from rehearsal.local_acceptance import source_fingerprint


class SourceRootTests(unittest.TestCase):
    def test_explicit_checkout_inventory_and_bytes_ignore_launch_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            root, other = base/'source',base/'unrelated'
            root.mkdir()
            other.mkdir()
            subprocess.run(['git','init','-q',str(root)],check=True)
            (root/'tracked.txt').write_bytes(b'actual source')
            subprocess.run(['git','-C',str(root),'add','tracked.txt'],check=True)
            (root/'new.txt').write_bytes(b'new source')
            (other/'tracked.txt').write_bytes(b'wrong bytes')
            previous = Path.cwd()
            try:
                os.chdir(other)
                first = source_fingerprint(root)
                expected = sha256()
                for name,content in ((b'new.txt',b'new source'),(b'tracked.txt',b'actual source')):
                    expected.update(name+b'\0'+sha256(content).digest())
                self.assertEqual(first,expected.hexdigest())
                (other/'tracked.txt').write_bytes(b'unrelated change')
                self.assertEqual(first,source_fingerprint(root))
                (root/'tracked.txt').write_bytes(b'changed actual source')
                self.assertNotEqual(first,source_fingerprint(root))
                os.chdir(root)
                self.assertEqual(source_fingerprint(),source_fingerprint(root))
            finally:
                os.chdir(previous)

    def test_missing_explicit_checkout_does_not_fall_back_to_caller(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(FileNotFoundError):
                source_fingerprint(Path(directory)/'missing')
