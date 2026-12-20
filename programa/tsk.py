"""Optional, bounded TSK integration for authorized regular volume images.

Reads through fls/icat without a shell. Limits and cancellation are not a
sandbox; use trusted installed executables and offline, immutable images.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

LIMIT = 32 * 1024 * 1024
MAX_ROWS = 2000
MAX_PROBES = 128
MAX_TOTAL = 128 * 1024 * 1024
INODE = re.compile(r"[0-9]+(?:-[0-9]+){0,2}")


class Cancelled(RuntimeError):
    pass


def available():
    return bool(shutil.which("fls") and shutil.which("icat"))


def run(tool, args, limit=LIMIT, timeout=60, cancel=lambda: False):
    if tool not in {"fls", "icat"}:
        raise ValueError("Motor TSK inválido")
    if cancel():
        raise Cancelled("Operação TSK cancelada")
    exe = shutil.which(tool)
    if not exe:
        raise RuntimeError("Instale The Sleuth Kit: " + tool)
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        p = subprocess.Popen([exe, *args], stdin=subprocess.DEVNULL,
                             stdout=out, stderr=err, shell=False)
        try:
            end = time.monotonic() + timeout
            while p.poll() is None:
                if cancel():
                    raise Cancelled("Operação TSK cancelada")
                if time.monotonic() > end or any(os.fstat(f.fileno()).st_size > limit for f in (out, err)):
                    raise RuntimeError("Limite de execução TSK")
                time.sleep(.02)
            if cancel():
                raise Cancelled("Operação TSK cancelada")
            if p.returncode or any(os.fstat(f.fileno()).st_size > limit for f in (out, err)):
                raise RuntimeError("TSK falhou ou excedeu limite")
            out.seek(0)
            return out.read(limit + 1)
        finally:
            if p.poll() is None:
                p.kill()
            p.wait()


def image(path):
    p = Path(path).resolve(strict=True)
    if not p.is_file():
        raise ValueError("Somente imagem regular")
    return str(p)


def identity(path):
    st = Path(path).stat()
    return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)


def list_deleted(path, cancel=lambda: False, timeout=60):
    raw = run("fls", ["-r", "-d", "-p", "-F", "-i", "raw", image(path)],
              4 * 1024 * 1024, timeout=timeout, cancel=cancel)
    rows = []
    seen = set()
    for line in raw.decode("utf-8", "replace").splitlines():
        m = re.fullmatch(r"r/[r-]\s+\*\s+([0-9]+(?:-[0-9]+){0,2}):\s+(.*)", line)
        if m and m[1] != "0" and m[1] not in seen:
            seen.add(m[1])
            rows.append({"inode": m[1], "name": m[2][:512], "engine": "TSK",
                         "validation": "Entrada apagada; identidade não comprovada"})
        if len(rows) >= MAX_ROWS:
            break
    return rows


def read_inode(path, inode, cancel=lambda: False, timeout=60):
    if not INODE.fullmatch(inode) or inode == "0":
        raise ValueError("Inode inválido")
    data = run("icat", ["-r", "-i", "raw", image(path), inode],
               timeout=timeout, cancel=cancel)
    if not data or len(data) > LIMIT:
        raise ValueError("Sem conteúdo ou acima do limite")
    return data


@dataclass(frozen=True)
class TSKCandidate:
    inode: str
    name: str
    length: int
    sha256: str
    source_identity: tuple
    kind: str = "BIN"
    engine: str = "TSK"
    validation: str = "Bytes extraídos; original não comprovado"


def scan(path, emit, progress=lambda a, b: None, cancel=lambda: False):
    """Probe at most 128 entries and 128 MiB, with a shared 120-second budget."""
    src = image(path)
    initial = identity(src)
    end = time.monotonic() + 120
    rows = list_deleted(src, cancel)
    total = count = errors = 0
    targets = rows[:MAX_PROBES]
    limited = len(rows) > len(targets)
    for i, row in enumerate(targets):
        if cancel():
            raise Cancelled("Operação TSK cancelada")
        remaining = end - time.monotonic()
        if remaining <= 0 or total >= MAX_TOTAL:
            limited = True
            break
        try:
            data = read_inode(src, row["inode"], cancel, min(60, remaining))
        except Cancelled:
            raise
        except (RuntimeError, ValueError):
            errors += 1
        else:
            total += len(data)
            if total > MAX_TOTAL:
                limited = True
                break
            if identity(src) != initial:
                raise ValueError("Imagem mudou durante a varredura")
            emit(TSKCandidate(row["inode"], row["name"], len(data),
                              hashlib.sha256(data).hexdigest(), initial))
            count += 1
        progress(i+1, len(targets))
    if identity(src) != initial:
        raise ValueError("Imagem mudou durante a varredura")
    return {"count": count, "errors": errors, "limited": limited,
            "listed": len(rows), "bytes_probed": total}


def write_result(data, inode, dest):
    target = Path(dest).resolve(strict=True)
    if not target.is_dir():
        raise ValueError("Destino inválido")
    digest = hashlib.sha256(data).hexdigest()
    p = target / ("TSK_" + inode + "_" + digest[:12] + ".bin")
    with p.open("xb") as f:
        try:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        except BaseException:
            f.close()
            p.unlink(missing_ok=True)
            raise
    return {"path": str(p), "sha256": digest, "bytes": len(data)}


def recover(path, candidate, dest, cancel=lambda: False):
    src = image(path)
    if identity(src) != candidate.source_identity:
        raise ValueError("Imagem mudou desde a varredura")
    data = read_inode(src, candidate.inode, cancel)
    if (identity(src) != candidate.source_identity or len(data) != candidate.length
            or hashlib.sha256(data).hexdigest() != candidate.sha256):
        raise ValueError("Conteúdo TSK mudou desde a varredura")
    if cancel():
        raise Cancelled("Operação TSK cancelada")
    return write_result(data, candidate.inode, dest)


def extract(path, inode, dest):
    """Legacy CLI export: no prior reviewed candidate/hash."""
    src = image(path)
    initial = identity(src)
    data = read_inode(src, inode)
    if identity(src) != initial:
        raise ValueError("Imagem mudou durante a extração")
    return write_result(data, inode, dest)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("image")
    p.add_argument("--inode")
    p.add_argument("--destination")
    p.add_argument("--confirm-separate-disk", action="store_true")
    a = p.parse_args()
    if a.inode:
        if not a.destination or not a.confirm_separate_disk:
            p.error("Confirme destino em disco separado")
        result = extract(a.image, a.inode, a.destination)
    else:
        result = list_deleted(a.image)
    print(json.dumps(result, ensure_ascii=True))


if __name__ == "__main__":
    main()
