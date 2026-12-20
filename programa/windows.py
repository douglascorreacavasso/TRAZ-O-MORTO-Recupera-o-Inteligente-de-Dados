"""Windows read-only volume API. No physical write handle is ever requested."""
import os, ctypes as C
from ctypes import wintypes as W
from pathlib import Path
if os.name != "nt": raise OSError("Acesso a volumes disponível somente no Windows")
import msvcrt
k=C.WinDLL("kernel32",use_last_error=True)
k.CreateFileW.argtypes=[W.LPCWSTR,W.DWORD,W.DWORD,W.LPVOID,W.DWORD,W.DWORD,W.HANDLE]
k.CreateFileW.restype=W.HANDLE
k.DeviceIoControl.argtypes=[W.HANDLE,W.DWORD,W.LPVOID,W.DWORD,W.LPVOID,W.DWORD,C.POINTER(W.DWORD),W.LPVOID]
k.DeviceIoControl.restype=W.BOOL
k.CloseHandle.argtypes=[W.HANDLE]
k.GetDiskFreeSpaceW.argtypes=[W.LPCWSTR,*([C.POINTER(W.DWORD)]*4)]
k.GetVolumePathNameW.argtypes=[W.LPCWSTR,W.LPWSTR,W.DWORD]
k.GetDriveTypeW.argtypes=[W.LPCWSTR]
INVALID=C.c_void_p(-1).value

class Extent(C.Structure):
    _fields_=[("disk",W.DWORD),("start",C.c_longlong),("length",C.c_longlong)]
class Extents(C.Structure):
    _fields_=[("count",W.DWORD),("first",Extent)]

def volumes():
    mask=k.GetLogicalDrives()
    return [chr(65+i)+":" for i in range(26) if mask & (1<<i) and k.GetDriveTypeW(chr(65+i)+":\\") in (2,3)]

def handle(letter):
    if len(letter)!=2 or not letter[0].isascii() or not letter[0].isalpha() or letter[1]!=":":
        raise ValueError("Unidade inválida")
    h=k.CreateFileW("\\\\.\\"+letter,0x80000000,7,None,3,0,None)
    if h==INVALID or h is None: raise C.WinError(C.get_last_error())
    return h

def ioctl(h,code,size):
    buf=C.create_string_buffer(size); n=W.DWORD()
    if not k.DeviceIoControl(h,code,None,0,buf,size,C.byref(n),None):
        raise C.WinError(C.get_last_error())
    return buf.raw[:n.value]

def physical(h):
    raw=ioctl(h,0x560000,65536)
    count=int.from_bytes(raw[:4],"little")
    base=Extents.first.offset; step=C.sizeof(Extent)
    if not count or base+count*step>len(raw): raise OSError("Discos físicos não identificados")
    return {Extent.from_buffer_copy(raw,base+i*step).disk for i in range(count)}

def destination_disks(path):
    root=C.create_unicode_buffer(32768)
    if not k.GetVolumePathNameW(str(Path(path).resolve(strict=True)),root,len(root)):
        raise C.WinError(C.get_last_error())
    value=root.value
    if len(value)!=3 or value[1:]!=":\\": raise ValueError("Destino em montagem não verificada")
    h=handle(value[:2])
    try: return physical(h)
    finally: k.CloseHandle(h)

def open_volume(letter):
    h=handle(letter)
    try:
        disks=physical(h)
        # Block the system disk (including other partitions on the same device).
        if disks & destination_disks(os.environ["SystemRoot"]):
            raise ValueError("Disco do sistema bloqueado nesta alpha; use uma imagem obtida offline.")
        size=int.from_bytes(ioctl(h,0x7405c,8),"little")
        a,b,c,d=(W.DWORD() for _ in range(4))
        if not k.GetDiskFreeSpaceW(letter+"\\",C.byref(a),C.byref(b),C.byref(c),C.byref(d)):
            raise C.WinError(C.get_last_error())
        if not b.value or not size or size%b.value: raise OSError("Geometria não verificável")
        fd=msvcrt.open_osfhandle(h,os.O_RDONLY|os.O_BINARY)
        h=None
        return os.fdopen(fd,"rb",buffering=0),size,b.value,disks
    finally:
        if h is not None: k.CloseHandle(h)
