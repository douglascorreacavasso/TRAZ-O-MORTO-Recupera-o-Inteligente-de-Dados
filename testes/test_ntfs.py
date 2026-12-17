import tempfile,unittest
from pathlib import Path
from programa.core import Source,recover
from programa.ntfs import quick_scan
def put(b,o,n,v):b[o:o+n]=int(v).to_bytes(n,"little")
def attr(t,v):
    n=(24+len(v)+7)//8*8;b=bytearray(n)
    put(b,0,4,t);put(b,4,4,n);put(b,16,4,len(v));put(b,20,2,24);b[24:24+len(v)]=v
    return b
def record(aa,flags):
    b=bytearray(1024);b[:4]=b"FILE";put(b,4,2,48);put(b,6,2,3);put(b,20,2,56);put(b,22,2,flags)
    p=56
    for a in aa:b[p:p+len(a)]=a;p+=len(a)
    put(b,p,4,0xffffffff);put(b,24,4,p+8);put(b,28,4,1024);b[48:50]=b"ZZ"
    for i in (1,2):
        e=i*512-2;b[48+i*2:50+i*2]=b[e:e+2];b[e:e+2]=b"ZZ"
    return b
def fixture(flags=0,bad=False):
    b=bytearray(128*512);b[:3]=b"\xeb\x52\x90";b[3:11]=b"NTFS    ";b[510:512]=b"\x55\xaa"
    put(b,11,2,512);b[13]=1;put(b,40,8,128);put(b,48,8,8);b[64]=246
    a=bytearray(72);put(a,0,4,0x80);put(a,4,4,72);a[8]=1;put(a,24,8,39);put(a,32,2,64)
    for p in (40,48,56):put(a,p,8,40*512)
    a[64:68]=b"\x11\x28\x08\x00";base=8*512;b[base:base+1024]=record([a],1)
    name="memoria.txt".encode("utf-16-le");v=bytearray(66+len(name));v[64]=len(name)//2;v[65]=1;v[66:]=name
    data=b"dados residentes recuperaveis";r=record([attr(0x30,v),attr(0x80,data)],flags)
    if bad:r[510]=0
    p=base+16*1024;b[p:p+1024]=r
    return b,data
class NTFS(unittest.TestCase):
    def check(self,flags=0,bad=False):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"ntfs.img";b,data=fixture(flags,bad);p.write_bytes(b)
            with Source(p) as s:
                found=[];self.assertEqual(quick_scan(s,found.append),("partial",0 if flags or bad else 1))
                if found:
                    self.assertEqual(found[0].name,"memoria.txt")
                    self.assertEqual(recover(s,found[0],d).read_bytes(),data)
                self.assertEqual(quick_scan(s,lambda c:None,cancel=lambda:True),("cancelled",0))
            self.assertEqual(p.read_bytes(),b)
    def test_resident(self):self.check()
    def test_allocated(self):self.check(1)
    def test_corrupt_usa(self):self.check(bad=True)
