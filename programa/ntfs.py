"""Conservative NTFS undelete: resident unnamed data in initial MFT run only."""
import hashlib,re
from .core import Candidate,MAX_RESULTS
MAX_RECORDS=65536
def num(b,o,n,signed=False):
    if o<0 or o+n>len(b):raise ValueError("Campo fora do registro")
    return int.from_bytes(b[o:o+n],"little",signed=signed)
def fix(raw,bps):
    if raw[:4]!=b"FILE" or len(raw)%bps:raise ValueError("Registro inválido")
    p=num(raw,4,2);n=num(raw,6,2)
    if n!=len(raw)//bps+1 or p<8 or p+2*n>bps-2:raise ValueError("USA inválido")
    b=bytearray(raw)
    for i in range(1,n):
        e=i*bps-2
        if raw[e:e+2]!=raw[p:p+2]:raise ValueError("USA inconsistente")
        b[e:e+2]=raw[p+2*i:p+2*i+2]
    return bytes(b)
def attrs(b):
    end=num(b,24,4);p=num(b,20,2)
    if end>len(b) or p<42 or p%8 or p+4>end:raise ValueError("Atributos inválidos")
    while p+4<=end:
        t=num(b,p,4)
        if t==0xffffffff:return
        n=num(b,p+4,4)
        if n<24 or n%8 or p+n>end:raise ValueError("Atributo inválido")
        yield t,p,b[p:p+n]
        p+=n
    raise ValueError("Sem fim de atributos")
def resident(a):
    if a[8]!=0:raise ValueError("Não residente")
    n=num(a,16,4);o=num(a,20,2)
    if o<24 or o+n>len(a):raise ValueError("Valor inválido")
    return o,a[o:o+n]
class NTFS:
    def __init__(self,s):
        self.s=s;b=s.read(0,512)
        if len(b)!=512 or b[3:11]!=b"NTFS    " or b[510:]!=b"\x55\xaa":raise ValueError("Não NTFS")
        self.bps=num(b,11,2);spc=b[13]
        if self.bps not in (512,1024,2048,4096) or spc not in (1,2,4,8,16,32,64,128):raise ValueError("Geometria")
        cluster=self.bps*spc;total=num(b,40,8)*self.bps;self.base=num(b,48,8)*cluster
        exp=num(b,64,1,True)
        self.rs=(1<<-exp) if -16<=exp<0 else exp*cluster if 0<exp<=64 else 0
        if total>s.size or not self.bps<=self.rs<=65536 or self.rs%self.bps or self.base+self.rs>total:raise ValueError("MFT inválida")
        rec=fix(s.read(self.base,self.rs),self.bps)
        if not num(rec,22,2)&1 or num(rec,32,8):raise ValueError("MFT inválida")
        ds=[a for t,p,a in attrs(rec) if t==0x80 and a[8]==1 and a[9]==0 and num(a,16,8)==0]
        if len(ds)!=1:raise ValueError("Run indisponível")
        a=ds[0];p=num(a,32,2)
        if p<64 or p>=len(a) or num(a,12,2):raise ValueError("Run inválido")
        h=a[p];nl=h&15;no=h>>4
        if not 1<=nl<=8 or not 1<=no<=8 or p+1+nl+no>len(a):raise ValueError("Run inválido")
        length=num(a,p+1,nl);lcn=num(a,p+1+nl,no,True)
        if not length or lcn*cluster!=self.base or self.base+length*cluster>total:raise ValueError("Run fora do volume")
        self.count=min(MAX_RECORDS,min(length*cluster,num(a,48,8),num(a,56,8))//self.rs)
    def candidate(self,i):
        offset=self.base+i*self.rs;raw=self.s.read(offset,self.rs)
        try:
            b=fix(raw,self.bps)
            if num(b,22,2)&3 or num(b,32,8):return None
            aa=list(attrs(b))
            if any(t==0x20 for t,_,_ in aa):return None
            names=[];streams=[]
            for t,p,a in aa:
                if t==0x30 and a[8]==0:
                    _,v=resident(a)
                    if len(v)<66 or 66+2*v[64]>len(v) or v[65]>3:continue
                    name=v[66:66+2*v[64]].decode("utf-16-le")
                    if name and not any(c in name for c in "/\\:\x00"):names.append((v[65]==2,name))
                if t==0x80 and a[9]==0:
                    if a[8]!=0 or num(a,12,2):return None
                    o,data=resident(a);streams.append((p+o,data))
            if len(streams)!=1 or not names:return None
            p,data=streams[0]
            if not data:return None
            # Skip payloads overlapping USA tails: raw offsets would not preserve data.
            if any(p<e+2 and p+len(data)>e for e in range(self.bps-2,self.rs,self.bps)):return None
            if raw[p:p+len(data)]!=data:return None
            name=sorted(names)[0][1];ext=name.rsplit(".",1)[-1].lower() if "." in name else "bin"
            if not re.fullmatch("[a-z0-9]{1,8}",ext):ext="bin"
            return Candidate(offset+p,len(data),ext.upper(),hashlib.sha256(data).hexdigest(),"MFT não alocada; dado residente; identidade não comprovada",name,"NTFS/MFT")
        except (ValueError,UnicodeError,IndexError):return None
def quick_scan(src,emit,progress=lambda a,b:None,cancel=lambda:False):
    try:fs=NTFS(src)
    except ValueError:return "unsupported",0
    count=0
    for i in range(16,fs.count):
        if cancel():return "cancelled",count
        c=fs.candidate(i)
        if c:
            emit(c);count+=1
            if count>=MAX_RESULTS:return "limit",count
        if i%128==0:progress(i,fs.count)
    if cancel():return "cancelled",count
    progress(fs.count,fs.count)
    return "partial",count
