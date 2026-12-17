import unittest,tempfile
from pathlib import Path
from unittest.mock import patch
from programa.tsk import list_deleted,extract
class TSKTests(unittest.TestCase):
    def test_list(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"disk.img";p.write_bytes(b"fixture")
            with patch("programa.tsk.run",return_value=b"r/r * 42: test.txt\nr/r 43: active.txt\n"):
                self.assertEqual([r["inode"] for r in list_deleted(p)],["42"])
    def test_extract(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"disk.img";p.write_bytes(b"fixture")
            with patch("programa.tsk.run",return_value=b"data"):
                r=extract(p,"42",d)
                self.assertEqual(Path(r["path"]).read_bytes(),b"data")
                with self.assertRaises(FileExistsError):extract(p,"42",d)
                with self.assertRaises(ValueError):extract(p,"../42",d)
            self.assertEqual(p.read_bytes(),b"fixture")
