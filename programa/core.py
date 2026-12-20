"""Read-only acquisition and bounded contiguous carving. No repair of source."""
import os, struct, zlib, hashlib, io, stat, re
from dataclasses import dataclass
from pathlib import Path

PNG = b'\x89PNG\r\n\x1a\n'
JPEG = b'\xff\xd8\xff'
MAX_FILE = 32 * 1024 * 1024
BLOCK = 1024 * 1024
MAX_RESULTS = 2000

@dataclass(frozen=True)
class Candidate:
    offset: int
    length: int
    kind: str
    sha256: str
    validation: str
    name: str = ""
    engine: str = "Assinatura"

class Source:
    def __init__(self, path, volume=False):
        self.path, self.volume = str(path), volume
        self.sector = 1
        if volume:
            from .windows import open_volume
            self.f, self.size, self.sector, self.disks = open_volume(self.path)
        else:
            p = Path(path).resolve(strict=True)
            if not p.is_file():
                raise ValueError("Escolha uma imagem de disco regular.")
            self.f = open(p, "rb", buffering=0)
            self.size = os.fstat(self.f.fileno()).st_size
            self.disks = set()
    def __enter__(self): return self
    def __exit__(self, *args): self.f.close()
    def read(self, offset, length):
        if offset < 0 or length < 0 or offset > self.size:
            raise ValueError("Intervalo inválido")
        length = min(length, self.size - offset)
        if not length: return b""
        base = offset // self.sector * self.sector
        end = min(self.size, ((offset + length + self.sector - 1)//self.sector)*self.sector)
        self.f.seek(base)
        raw = self.f.read(end-base)
        if len(raw) != end-base:
            raise OSError("Leitura incompleta; interrompida para preservar a mídia.")
        return raw[offset-base:offset-base+length]

def png_length(src, start, cancel):
    pos = start + len(PNG)
    first, idat = True, False
    while pos + 12 <= min(src.size, start + MAX_FILE):
        if cancel(): return None
        header = src.read(pos, 8)
        n, kind = struct.unpack(">I4s", header)
        if pos + 12 + n > min(src.size, start + MAX_FILE): return None
        if first and (kind != b"IHDR" or n != 13): return None
        first = False
        data = src.read(pos+8, n+4)
        if zlib.crc32(kind+data[:-4]) & 0xffffffff != int.from_bytes(data[-4:],"big"):
            return None
        if kind == b"IDAT": idat = True
        pos += 12+n
        if kind == b"IEND": return pos-start if n == 0 and idat else None
    return None

def jpeg_length(src, start, cancel):
    # EOI heuristic followed by actual decoder verification; contiguous only.
    pos, carry = start+3, b""
    end = min(src.size, start+MAX_FILE)
    while pos < end:
        if cancel(): return None
        data = src.read(pos, min(65536, end-pos))
        combo = carry+data
        hit = combo.find(b"\xff\xd9")
        if hit >= 0:
            return pos-len(carry)+hit+2-start
        carry = combo[-1:]
        pos += len(data)
    return None

def verify_image(data, kind):
    from PIL import Image
    try:
        with Image.open(io.BytesIO(data)) as im:
            if im.format != kind or im.width*im.height > 20_000_000:
                return False
            im.verify()
        with Image.open(io.BytesIO(data)) as im:
            im.load()
        return True
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        return False

def scan(src, emit, progress=lambda a,b:None, cancel=lambda:False):
    pos, tail, count = 0, b"", 0
    while pos < src.size:
        if cancel(): return "cancelled"
        chunk = src.read(pos, min(BLOCK,src.size-pos))
        merged, base = tail+chunk, pos-len(tail)
        for magic, kind, parser in ((PNG,"PNG",png_length),(JPEG,"JPEG",jpeg_length)):
            i=0
            while True:
                if cancel(): return "cancelled"
                i=merged.find(magic,i)
                if i<0: break
                offset=base+i
                i+=1
                if offset+len(magic)<=pos: continue
                n=parser(src,offset,cancel)
                if n:
                    data=src.read(offset,n)
                    if verify_image(data,kind):
                        emit(Candidate(offset,n,kind,hashlib.sha256(data).hexdigest(),"Estrutura decodificada; original não comprovado"))
                        count+=1
                        if count>=MAX_RESULTS: return "limit"
        tail=merged[-7:]
        pos+=len(chunk)
        progress(pos,src.size)
    return "complete"

def recover(src, candidate, directory):
    target=Path(directory).resolve(strict=True)
    if not target.is_dir(): raise ValueError("Destino inválido")
    if src.volume:
        from .windows import destination_disks
        disks=destination_disks(target)
        if not disks or not src.disks or disks & src.disks:
            raise ValueError("Destino deve estar em outro disco físico verificável.")
    data=src.read(candidate.offset,candidate.length)
    if hashlib.sha256(data).hexdigest()!=candidate.sha256:
        raise ValueError("Fonte mudou desde a varredura.")
    ext=candidate.kind.lower().replace("jpeg","jpg")
    if not re.fullmatch(r"[a-z0-9]{1,8}",ext): ext="bin"
    # Never create executable/script extensions from untrusted deleted metadata.
    if ext not in {"png","jpg","pdf","doc","docx","xls","xlsx","ppt","pptx","txt","csv","zip","mp3","wav","mp4","mov","gif","bmp","tif","dat","bin"}: ext="bin"
    label=re.sub(r"[^A-Za-z0-9_-]","_",Path(candidate.name).stem)[:40] if candidate.name else "arquivo"
    path=target / ("TOM_%016x_%s_%s.%s" % (candidate.offset,candidate.sha256[:8],label,ext))
    # Exclusive creation; never overwrite an existing file.
    with path.open("xb") as out:
        try:
            out.write(data)
            out.flush()
            os.fsync(out.fileno())
        except BaseException:
            out.close()
            path.unlink(missing_ok=True)
            raise
    return path
