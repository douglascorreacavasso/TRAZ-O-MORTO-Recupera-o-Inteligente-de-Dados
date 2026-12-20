import tempfile,unittest,io
from pathlib import Path
from PIL import Image
from programa.core import Source,scan,recover,BLOCK
def image(kind):
    b=io.BytesIO();Image.new("RGB",(12,12),"blue").save(b,format=kind);return b.getvalue()
class Core(unittest.TestCase):
    def test_scan_boundary_restore_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"fixture.img";png=image("PNG");jpg=image("JPEG")
            original=b"\0"*(BLOCK-3)+png+b"\0"*43+jpg
            p.write_bytes(original);found=[]
            with Source(p) as s:
                self.assertEqual(scan(s,found.append),"complete")
                self.assertEqual(len(found),2)
                for c in found:
                    out=recover(s,c,d);self.assertEqual(out.read_bytes(),png if c.kind=="PNG" else jpg)
                    with self.assertRaises(FileExistsError):recover(s,c,d)
            self.assertEqual(p.read_bytes(),original)
    def test_corrupt_and_cancel(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"x.img";b=bytearray(image("PNG"));b[30]^=1;p.write_bytes(b)
            with Source(p) as s:
                found=[];self.assertEqual(scan(s,found.append),"complete");self.assertEqual(found,[])
                self.assertEqual(scan(s,found.append,cancel=lambda:True),"cancelled")
    def test_changed_source_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"x.img";p.write_bytes(image("PNG"));found=[]
            with Source(p) as s:scan(s,found.append)
            p.write_bytes(b"X"*p.stat().st_size)
            with Source(p) as s:
                with self.assertRaises(ValueError):recover(s,found[0],d)
if __name__=="__main__":unittest.main()
