"""Conservative FAT16/FAT32 root-directory undelete; no writes, no guessed fragmented chains."""
import struct, hashlib, re
from .core import Candidate, MAX_FILE, MAX_RESULTS

def u16(b,o): return struct.unpack_from("<H",b,o)[0]
def u32(b,o): return struct.unpack_from("<I",b,o)[0]
class FAT:
    def __init__(self,src):
        self.src=src
        b=src.read(0,512)
        if len(b)!=512 or b[510:]!=b"\x55\xaa" or b[0] not in (0xeb,0xe9):
            raise ValueError("Sem BPB FAT")
        self.bps=u16(b,11); self.spc=b[13]; self.res=u16(b,14);self.nfat=b[16]
        self.roots=u16(b,17); total=u16(b,19) or u32(b,32)
        self.fatsz=u16(b,22) or u32(b,36)
        if self.bps not in (512,1024,2048,4096) or self.spc not in (1,2,4,8,16,32,64,128) or not self.res or self.nfat not in (1,2) or not self.fatsz or total*self.bps>src.size:
            raise ValueError("BPB inválido")
        rootsecs=(self.roots*32+self.bps-1)//self.bps
        self.rootsector=self.res+self.nfat*self.fatsz
        self.data=self.rootsector+rootsecs
        if total<=self.data: raise ValueError("Geometria FAT inválida")
        self.clusters=(total-self.data)//self.spc
        self.bits=16 if 4085<=self.clusters<65525 else 32 if 65525<=self.clusters<0x0ffffff5 else 0
        if not self.bits: raise ValueError("FAT12 não suportado")
        if (self.bits==16 and (not self.roots or not u16(b,22))) or (self.bits==32 and (self.roots or u16(b,22) or u16(b,42))):
            raise ValueError("BPB inconsistente")
        self.width=self.bits//8
        if (self.clusters+2)*self.width>self.fatsz*self.bps: raise ValueError("FAT pequena")
        self.rootcluster=u32(b,44)&0x0fffffff if self.bits==32 else 0
        self.cluster_bytes=self.spc*self.bps
        self.total=total*self.bps
    def offset(self,c):
        if not 2<=c<self.clusters+2: raise ValueError("Cluster fora do volume")
        return (self.data+(c-2)*self.spc)*self.bps
    def entry(self,c,copy):
        self.offset(c)
        x=self.src.read((self.res+copy*self.fatsz)*self.bps+c*self.width,self.width)
        return int.from_bytes(x,"little") & (0xffff if self.bits==16 else 0x0fffffff)
    def entries(self):
        if self.bits==16:
            data=self.src.read(self.rootsector*self.bps,self.roots*32)
            yield from (data[i:i+32] for i in range(0,len(data),32))
            return
        c=self.rootcluster; seen=set()
        while c not in seen and len(seen)<4096:
            seen.add(c)
            data=self.src.read(self.offset(c),self.cluster_bytes)
            for i in range(0,len(data),32):
                yield data[i:i+32]
            values={self.entry(c,j) for j in range(self.nfat)}
            if len(values)!=1: return
            c=values.pop()
            if c>=0x0ffffff8 or not 2<=c<self.clusters+2:return
    def free_run(self,first,count,cancel):
        if first<2 or first+count>self.clusters+2:return False
        # Contiguous FAT entries can be checked in bounded bulk reads.
        for start in range(first,first+count,8192):
            if cancel():return False
            n=min(8192,first+count-start)
            for copy in range(self.nfat):
                raw=self.src.read((self.res+copy*self.fatsz)*self.bps+start*self.width,n*self.width)
                mask=0xffff if self.bits==16 else 0x0fffffff
                fmt="<H" if self.bits==16 else "<I"
                if any(x[0]&mask for x in struct.iter_unpack(fmt,raw)):return False
        return True

def quick_scan(src,emit,progress=lambda a,b:None,cancel=lambda:False):
    try: fs=FAT(src)
    except ValueError:return "unsupported",0
    count=0
    for idx,e in enumerate(fs.entries()):
        if cancel():return "cancelled",count
        if e[0]==0:break
        if e[0]!=0xe5 or e[11]&0x18 or e[11]==0x0f:continue
        size=u32(e,28)
        c=u16(e,26) | ((u16(e,20)&0x0fff)<<16 if fs.bits==32 else 0)
        if not 0<size<=MAX_FILE:continue
        n=(size+fs.cluster_bytes-1)//fs.cluster_bytes
        if not fs.free_run(c,n,cancel):continue
        offset=fs.offset(c)
        if offset+size>fs.total:continue
        ext=e[8:11].decode("ascii","replace").strip().lower()
        ext=ext if re.fullmatch("[a-z0-9]{1,3}",ext) else "bin"
        name=("_"+e[1:8].decode("cp437").rstrip()+"."+ext)
        name=re.sub(r"[^A-Za-z0-9_.-]","_",name)
        data=src.read(offset,size)
        emit(Candidate(offset,size,ext.upper(),hashlib.sha256(data).hexdigest(),
            "Hipótese contígua; clusters livres; conteúdo não comprovado",name,"FAT"+str(fs.bits)))
        count+=1
        if count>=MAX_RESULTS:return "limit",count
    if cancel():return "cancelled",count
    progress(src.size,src.size)
    return "complete",count
