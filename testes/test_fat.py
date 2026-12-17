import unittest,tempfile,struct
from pathlib import Path
from programa.core import Source,recover
from programa.fat import quick_scan

def fixture(bits=16,allocated=False,second=False):
    # Valid geometry with 1 sector/cluster; no actual user disk touched.
    clusters=4100 if bits==16 else 65530
    fatsz=((clusters+2)*(bits//8)+511)//512
    roots=32 if bits==16 else 0
    rootsecs=roots*32//512
    first=1+2*fatsz+rootsecs
    total=first+clusters
    b=bytearray(total*512)
    b[:3]=b"\xeb\x3c\x90";b[510:512]=b"\x55\xaa"
    struct.pack_into("<HBHBH",b,11,512,1,1,2,roots)
    struct.pack_into("<I",b,32,total)
    if bits==16:struct.pack_into("<H",b,22,fatsz)
    else:struct.pack_into("<I",b,36,fatsz);struct.pack_into("<I",b,44,2)
    fmt="<H" if bits==16 else "<I"
    for i in range(2):
        fat=(1+i*fatsz)*512
        if bits==32:struct.pack_into(fmt,b,fat+2*4,0x0fffffff)
        if allocated and (not second or i==1):struct.pack_into(fmt,b,fat+3*(bits//8),0xffff if bits==16 else 0x0fffffff)
    root=(1+2*fatsz)*512 if bits==16 else first*512
    b[root:root+11]=b"\xe5EST    TXT"
    b[root+11]=0x20
    struct.pack_into("<H",b,root+26,3)
    payload=b"conteudo conhecido\n"*30
    struct.pack_into("<I",b,root+28,len(payload))
    off=(first+1)*512;b[off:off+len(payload)]=payload
    return b,payload

class FATTests(unittest.TestCase):
    def run_case(self,bits,allocated=False,second=False):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"fixture.img";b,payload=fixture(bits,allocated,second);p.write_bytes(b)
            with Source(p) as s:
                found=[];result,n=quick_scan(s,found.append)
                self.assertEqual(result,"complete")
                self.assertEqual(n,0 if allocated else 1)
                if found:
                    c=found[0];self.assertEqual(c.name,"_EST.TXT".replace("TXT","txt"))
                    self.assertEqual(c.engine,"FAT"+str(bits))
                    self.assertEqual(recover(s,c,d).read_bytes(),payload)
                self.assertEqual(quick_scan(s,lambda x:None,cancel=lambda:True),("cancelled",0))
            self.assertEqual(p.read_bytes(),b)
    def test_fat16(self):self.run_case(16)
    def test_fat32(self):self.run_case(32)
    def test_allocated_rejected(self):self.run_case(16,True)
    def test_second_fat_conflict(self):self.run_case(32,True,True)
    def test_unknown(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"x";p.write_bytes(b"\0"*512)
            with Source(p) as s:self.assertEqual(quick_scan(s,lambda c:None),("unsupported",0))
