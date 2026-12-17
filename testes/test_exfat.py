import tempfile,unittest
from pathlib import Path
from programa.core import Source,recover
from programa.exfat import quick_scan,checksum
def put(b,p,n,v):b[p:p+n]=v.to_bytes(n,"little")
def fixture(occupied=False,bad=False,active=False):
    b=bytearray(96*512);b[:3]=b"\xeb\x76\x90";b[3:11]=b"EXFAT   ";b[510:512]=b"\x55\xaa"
    for p,n,v in [(72,8,96),(80,4,24),(84,4,1),(88,4,25),(92,4,64),(96,4,2),(104,2,256)]:put(b,p,n,v)
    b[108:111]=bytes([9,0,1])
    ck=0
    for i,v in enumerate(b[:5632]):
        if i not in (106,107,112):ck=(((ck>>1)|((ck&1)<<31))+v)&0xffffffff
    b[5632:6144]=ck.to_bytes(4,"little")*128
    for c in (2,3):put(b,24*512+4*c,4,0xffffffff)
    root=25*512;b[root]=0x81;put(b,root+20,4,3);put(b,root+24,8,8)
    b[26*512]=7 if occupied else 3
    data=b"memoria exfat original"
    e=bytearray(96);e[0]=0x85;e[1]=2;e[32]=0xc0;e[33]=3
    name="memoria.txt".encode("utf-16-le");e[35]=len(name)//2;put(e,40,8,len(data));put(e,52,4,4);put(e,56,8,len(data));e[64]=0xc1;e[66:66+len(name)]=name
    put(e,2,2,checksum(e))
    if not active:
        for p in (0,32,64):e[p]&=127
    if bad:e[2]^=1
    b[root+32:root+128]=e;b[27*512:27*512+len(data)]=data
    return b,data
class ExfatTests(unittest.TestCase):
    def check(self,**kw):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"disk.img";b,data=fixture(**kw);p.write_bytes(b)
            with Source(p) as s:
                found=[];self.assertEqual(quick_scan(s,found.append),("partial",0 if kw else 1))
                if found:
                    self.assertEqual(found[0].name,"memoria.txt")
                    self.assertEqual(recover(s,found[0],d).read_bytes(),data)
                self.assertEqual(quick_scan(s,lambda c:None,cancel=lambda:True),("cancelled",0))
            self.assertEqual(p.read_bytes(),b)
    def test_deleted(self):self.check()
    def test_allocated(self):self.check(occupied=True)
    def test_bad_checksum(self):self.check(bad=True)
    def test_active(self):self.check(active=True)
