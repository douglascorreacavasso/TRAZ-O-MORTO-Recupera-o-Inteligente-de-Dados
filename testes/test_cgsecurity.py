import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image
from programa import cgsecurity as cg
from programa.tsk import Cancelled


class CGTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.image = self.root / "img with spaces.img"
        self.image.write_bytes(b"original authorized image")
        self.dest = self.root / "dest"
        self.dest.mkdir()
        buf = io.BytesIO()
        Image.new("RGB", (32, 20), "purple").save(buf, format="PNG")
        self.payload = buf.getvalue()

    def mock_photo(self, engine, work, copy, cancel):
        self.assertEqual(engine, "photorec")
        self.assertEqual(copy.parent, work)
        self.assertNotEqual(copy, self.image)
        self.assertEqual(copy.read_bytes(), self.image.read_bytes())
        d = work/"recovered.1";d.mkdir()
        (d/"f0001.png").write_bytes(self.payload)
        (d/"f0002.png").write_bytes(self.payload)  # duplicate
        (d/"broken.png").write_bytes(b"invalid")
        (d/"danger.exe").write_bytes(b"not recognized")
        return b"PhotoRec mock"

    def test_photorec_export_validation_dedup_and_cleanup(self):
        with patch.object(cg, "available", return_value=True), patch.object(cg, "run_engine", side_effect=self.mock_photo):
            res = cg.execute("photorec", self.image, self.dest)
            second = cg.execute("photorec", self.image, self.dest)
        self.assertEqual(res["count"], 1)
        self.assertNotEqual(res["path"], second["path"])
        directory = Path(res["path"])
        self.assertEqual(len(list(directory.iterdir())), 2)
        record = res["files"][0]
        self.assertEqual((directory/record["file"]).read_bytes(), self.payload)
        self.assertEqual(record["sha256"], hashlib.sha256(self.payload).hexdigest())
        self.assertEqual((directory/record["file"]).suffix, ".bin")
        report = json.loads((directory/"relatorio.json").read_text(encoding="utf-8"))
        self.assertTrue(report["source_preserved"])
        self.assertFalse(list(self.dest.glob(".tom-cg-*")))
        self.assertEqual(self.image.read_bytes(), b"original authorized image")

    def test_testdisk_report(self):
        with patch.object(cg, "available", return_value=True), patch.object(cg, "run_engine", return_value=b"Disk image.img - FAT16"):
            result = cg.execute("testdisk", self.image, self.dest)
        self.assertEqual(result["count"],0)
        report = json.loads((Path(result["path"])/"relatorio.json").read_text(encoding="utf-8"))
        self.assertIn("FAT16", report["console"])
        self.assertEqual(report["files"], [])

    def test_copy_changed_rejects_export(self):
        def change(engine, work, copy, cancel):
            copy.chmod(0o600);copy.write_bytes(b"changed")
            return b"changed"
        with patch.object(cg, "available", return_value=True), patch.object(cg, "run_engine", side_effect=change):
            with self.assertRaisesRegex(ValueError, "modificou a cópia"):
                cg.execute("testdisk", self.image, self.dest)
        self.assertEqual(list(self.dest.iterdir()), [])
        self.assertEqual(self.image.read_bytes(), b"original authorized image")

    def test_source_changed_rejects_export(self):
        def change(*args):
            self.image.write_bytes(b"changed")
            return b"changed"
        with patch.object(cg, "available", return_value=True), patch.object(cg, "run_engine", side_effect=change):
            with self.assertRaisesRegex(ValueError, "original mudou"):
                cg.execute("testdisk", self.image, self.dest)
        self.assertEqual(list(self.dest.iterdir()), [])

    def test_limits_cancel_missing_and_no_device(self):
        with patch.object(cg, "available", return_value=False):
            with self.assertRaises(RuntimeError):cg.execute("photorec", self.image, self.dest)
        with patch.object(cg, "available", return_value=True):
            with patch.object(cg, "MAX_IMAGE", 2):
                with self.assertRaises(ValueError):cg.execute("photorec", self.image, self.dest)
            with self.assertRaises(Cancelled):cg.execute("testdisk", self.image, self.dest, cancel=lambda:True)
            with self.assertRaises(ValueError):cg.execute("testdisk", self.root, self.dest)
        self.assertEqual(list(self.dest.iterdir()), [])

    def test_segmented_rejected(self):
        segment = self.root/"image.001";segment.write_bytes(b"a")
        with patch.object(cg,"available",return_value=True):
            with self.assertRaisesRegex(ValueError,"segmentada"):
                cg.execute("testdisk", segment, self.dest)

    def test_output_bounds(self):
        copy = self.root/"copy.img";copy.write_bytes(b"ignored")
        (self.root/"output").write_bytes(b"large")
        with patch.object(cg,"MAX_OUTPUT",1):
            with self.assertRaises(RuntimeError):cg.tree_usage(self.root,copy)
