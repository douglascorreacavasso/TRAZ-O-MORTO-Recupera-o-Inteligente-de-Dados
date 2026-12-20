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

class TSKIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.p=Path(self.tmp.name)/"fixture.img"
        self.p.write_bytes(b"fixture")
        self.dest=Path(self.tmp.name)/"output"
        self.dest.mkdir()

    def candidates(self):
        from programa.tsk import scan
        hits=[]
        with patch("programa.tsk.run",side_effect=[b"r/r * 42: ../../evil.exe\nr/r * 42: duplicate\nr/r * 43(realloc): old.txt\nr/r 44: active.txt\nr/r * 0: unknown\n",b"known bytes"]):
            stats=scan(self.p,hits.append)
        self.assertEqual(stats["count"],1)
        self.assertEqual(hits[0].inode,"42")
        return hits[0]

    def test_scan_recover_hash_and_safe_name(self):
        from programa.tsk import recover
        c=self.candidates()
        with patch("programa.tsk.run",return_value=b"known bytes"):
            result=recover(self.p,c,self.dest)
            out=Path(result["path"])
            self.assertTrue(out.parent.samefile(self.dest))
            self.assertEqual(out.suffix,".bin")
            self.assertEqual(out.read_bytes(),b"known bytes")
            self.assertEqual(result["sha256"],c.sha256)
            with self.assertRaises(FileExistsError):recover(self.p,c,self.dest)
        self.assertEqual(self.p.read_bytes(),b"fixture")

    def test_changed_source_rejected(self):
        from programa.tsk import recover
        c=self.candidates()
        self.p.write_bytes(b"changed source")
        with patch("programa.tsk.run") as run:
            with self.assertRaises(ValueError):recover(self.p,c,self.dest)
            run.assert_not_called()
        self.assertEqual(list(self.dest.iterdir()),[])

    def test_changed_extraction_rejected(self):
        from programa.tsk import recover
        c=self.candidates()
        with patch("programa.tsk.run",return_value=b"other bytes"):
            with self.assertRaises(ValueError):recover(self.p,c,self.dest)
        self.assertEqual(list(self.dest.iterdir()),[])

    def test_probe_limits_and_failed_probes(self):
        from programa.tsk import scan
        listing=b"r/r * 42: a.txt\nr/r * 43: b.txt\nr/r * 44: c.txt\n"
        with patch("programa.tsk.MAX_PROBES",2), patch("programa.tsk.run",side_effect=[listing,RuntimeError("bad"),b"good"]):
            results=[]
            stats=scan(self.p,results.append)
        self.assertEqual((stats["count"],stats["errors"],stats["limited"]),(1,1,True))

    def test_cancellation_before_first_probe(self):
        from programa.tsk import scan,Cancelled
        with patch("programa.tsk.run",return_value=b"r/r * 42: data.txt\n"):
            with self.assertRaises(Cancelled):scan(self.p,lambda x:None,cancel=lambda:True)

    def test_subprocess_timeout_and_output_limit(self):
        import sys
        from programa.tsk import run
        with patch("programa.tsk.shutil.which",return_value=sys.executable):
            with self.assertRaises(RuntimeError):
                run("fls",["-c","import time; time.sleep(10)"],timeout=.05)
            with self.assertRaises(RuntimeError):
                run("fls",["-c","print('x'*1000)"],limit=32)
            self.assertEqual(run("fls",["-c","print('ok')"]).strip(),b"ok")
