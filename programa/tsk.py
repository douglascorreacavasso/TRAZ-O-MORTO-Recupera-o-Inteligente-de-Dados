"""Optional TSK adapter, restricted to regular disk images; no shell."""
import argparse, hashlib, json, os, re, shutil, subprocess, tempfile, time
from pathlib import Path
LIMIT=32*1024*1024
def run(tool,args,limit=LIMIT,timeout=60):
    exe=shutil.which(tool)
    if not exe:raise RuntimeError("Instale The Sleuth Kit: "+tool)
    with tempfile.TemporaryFile() as out,tempfile.TemporaryFile() as err:
        p=subprocess.Popen([exe,*args],stdin=subprocess.DEVNULL,stdout=out,stderr=err,shell=False)
        try:
            end=time.monotonic()+timeout
            while p.poll() is None:
                if time.monotonic()>end or os.fstat(out.fileno()).st_size>limit or os.fstat(err.fileno()).st_size>limit:
                    raise RuntimeError("Limite de execução TSK")
                time.sleep(.02)
            if p.returncode or os.fstat(out.fileno()).st_size>limit or os.fstat(err.fileno()).st_size>limit:raise RuntimeError("TSK falhou ou excedeu limite")
            out.seek(0);return out.read(limit+1)
        finally:
            if p.poll() is None:p.kill()
            p.wait()
def image(path):
    p=Path(path).resolve(strict=True)
    if not p.is_file():raise ValueError("Somente imagem regular")
    return str(p)
def list_deleted(path):
    raw=run("fls",["-r","-d","-p","-F",image(path)],4*1024*1024)
    rows=[]
    for line in raw.decode("utf-8","replace").splitlines():
        m=re.fullmatch(r"r/[r-]\s+\*\s+([0-9]+(?:-[0-9]+){0,2}):\s+(.*)",line)
        if m and m[1]!="0":rows.append({"inode":m[1],"name":m[2],"engine":"TSK","validation":"Entrada apagada; identidade não comprovada"})
        if len(rows)>=2000:break
    return rows
def extract(path,inode,dest):
    if not re.fullmatch(r"[0-9]+(?:-[0-9]+){0,2}",inode):raise ValueError("Inode inválido")
    src=image(path);target=Path(dest).resolve(strict=True)
    if not target.is_dir():raise ValueError("Destino inválido")
    data=run("icat",["-r",src,inode])
    if not data:raise ValueError("Sem conteúdo")
    digest=hashlib.sha256(data).hexdigest()
    p=target/("TSK_"+inode+"_"+digest[:12]+".bin")
    with p.open("xb") as f:f.write(data)
    return {"path":str(p),"sha256":digest,"bytes":len(data)}
def main():
    p=argparse.ArgumentParser();p.add_argument("image");p.add_argument("--inode");p.add_argument("--destination");p.add_argument("--confirm-separate-disk",action="store_true");a=p.parse_args()
    if a.inode:
        if not a.destination or not a.confirm_separate_disk:p.error("Confirme destino em disco separado")
        result=extract(a.image,a.inode,a.destination)
    else:result=list_deleted(a.image)
    print(json.dumps(result,ensure_ascii=True))
if __name__=="__main__":main()
