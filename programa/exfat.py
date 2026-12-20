"""Bounded, read-only exFAT root undelete. Reference: Microsoft exFAT specification."""
import hashlib,re
from .core import Candidate,MAX_FILE,MAX_RESULTS
MAX_ROOT=8*1024*1024
MAX_BITMAP=32*1024*1024
def u(b,p,n):return int.from_bytes(b[p:p+n],"little")
def checksum(data):
    x=0
    for i,v in enumerate(data):
        if i not in (2,3):x=(((x>>1)|((x&1)<<15))+v)&65535
    return x
class ExFAT:
    def __init__(self,s):
        self.s=s;b=s.read(0,512)
        if len(b)!=512 or b[3:11]!=b"EXFAT   " or b[510:]!=b"\x55\xaa" or any(b[11:64]):
            raise ValueError("Não exFAT")
        shift=b[108];sp=b[109]
        if not 9<=shift<=12 or sp>25-shift or b[110]!=1 or u(b,104,2)!=0x100:
            raise ValueError("Geometria exFAT não suportada")
        self.bps=1<<shift;self.cb=1<<(shift+sp)
        self.total=u(b,72,8)*self.bps;self.fat=u(b,80,4)*self.bps
        self.fatlen=u(b,84,4)*self.bps;self.heap=u(b,88,4)*self.bps
        self.count=u(b,92,4);self.root=u(b,96,4)
        if not self.count or self.total>s.size or self.fat<24*self.bps or self.fatlen<4*(self.count+2) or self.fat+self.fatlen>self.heap or self.heap+self.count*self.cb>self.total:
            raise ValueError("Limites inválidos")
        # Main boot region checksum; reject corrupted geometry.
        boot=s.read(0,12*self.bps);ck=0
        for i,v in enumerate(boot[:11*self.bps]):
            if i not in (106,107,112):ck=(((ck>>1)|((ck&1)<<31))+v)&0xffffffff
        if boot[11*self.bps:]!=ck.to_bytes(4,"little")*(self.bps//4):
            raise ValueError("Checksum de boot inválido")
    def offset(self,c):
        if not 2<=c<self.count+2:raise ValueError("Cluster inválido")
        return self.heap+(c-2)*self.cb
    def chain(self,c,limit,cancel,exact=None):
        out=bytearray();seen=set()
        while True:
            if cancel():raise InterruptedError()
            if c in seen or len(out)+self.cb>limit:raise ValueError("Cadeia excede limite")
            seen.add(c);out.extend(self.s.read(self.offset(c),self.cb))
            nxt=u(self.s.read(self.fat+4*c,4),0,4)
            if nxt>=0xfffffff8:break
            if exact is not None and len(out)>=exact:raise ValueError("Cadeia maior que declarada")
            c=nxt
        if exact is not None and not len(out)-self.cb<exact<=len(out):raise ValueError("Cadeia menor que declarada")
        return bytes(out if exact is None else out[:exact]),seen
    def load(self,cancel):
        root,used=self.chain(self.root,MAX_ROOT,cancel)
        entries=[]
        for p in range(0,len(root),32):
            if root[p]==0:break
            entries.append(root[p:p+32])
        bm=[e for e in entries if e[0]==0x81 and e[1]==0]
        if len(bm)!=1:raise ValueError("Bitmap ausente ou ambíguo")
        size=u(bm[0],24,8)
        if size!=(self.count+7)//8 or size>MAX_BITMAP:raise ValueError("Bitmap inválido")
        bitmap,bc=self.chain(u(bm[0],20,4),MAX_BITMAP+self.cb,cancel,size)
        if used&bc:raise ValueError("Metadados sobrepostos")
        self.bitmap=bitmap;self.reserved=used|bc
        if any(not self.allocated(c) for c in self.reserved):raise ValueError("Bitmap inconsistente")
        return entries
    def allocated(self,c):
        i=c-2
        return bool(self.bitmap[i//8]&(1<<(i%8)))
    def parse(self,es):
        if len(es)<3 or es[0][0]!=0x05 or es[1][0]!=0x40 or any(e[0]!=0x41 for e in es[2:]):return None
        if u(es[0],4,2)&0x10 or es[1][1]!=3:return None
        active=bytearray(b"".join(es))
        for i in range(0,len(active),32):active[i]|=0x80
        if checksum(active)!=u(es[0],2,2):return None
        n=es[1][3]
        if not n or len(es)!=2+(n+14)//15:return None
        try:name=b"".join(e[2:32] for e in es[2:])[:2*n].decode("utf-16-le")
        except UnicodeError:return None
        if not name or any(ord(c)<32 or c in '/\\:*?"<>|' for c in name):return None
        c=u(es[1],20,4);size=u(es[1],24,8);valid=u(es[1],8,8)
        if not 0<size<=MAX_FILE or valid!=size:return None
        k=(size+self.cb-1)//self.cb
        if c<2 or c+k>self.count+2 or any(i in self.reserved or self.allocated(i) for i in range(c,c+k)):return None
        off=self.offset(c);data=self.s.read(off,size)
        ext=name.rsplit(".",1)[-1].lower() if "." in name else "bin"
        if not re.fullmatch("[a-z0-9]{1,8}",ext):ext="bin"
        return Candidate(off,size,ext.upper(),hashlib.sha256(data).hexdigest(),"exFAT apagado; bitmap livre; identidade não comprovada",name,"exFAT")
def quick_scan(src,emit,progress=lambda a,b:None,cancel=lambda:False):
    try:fs=ExFAT(src);entries=fs.load(cancel)
    except InterruptedError:return "cancelled",0
    except ValueError:return "unsupported",0
    count=0;i=0
    while i<len(entries):
        if cancel():return "cancelled",count
        e=entries[i];n=e[1] if e[0]==0x05 else 0
        if 2<=n<=18 and i+n<len(entries):
            c=fs.parse(entries[i:i+n+1])
            if c:
                emit(c);count+=1;i+=n
                if count>=MAX_RESULTS:return "limit",count
        i+=1
    progress(len(entries),max(1,len(entries)))
    return "partial",count
