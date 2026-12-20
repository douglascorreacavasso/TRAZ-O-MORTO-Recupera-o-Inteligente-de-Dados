"""Optional CGSecurity engines. Work on a private copy of a regular image.

Never pass a physical medium or the original path to TestDisk/PhotoRec.
Bounds are monitored, not an OS sandbox. Run trusted local binaries only.
"""
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
import argparse
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import tempfile
import time

from .core import verify_image
from .tsk import Cancelled, identity

MAX_IMAGE = 512 * 1024 * 1024
MAX_OUTPUT = 128 * 1024 * 1024
MAX_FILE = 32 * 1024 * 1024
MAX_FILES = 256
MAX_LOG = 4 * 1024 * 1024
CHUNK = 1024 * 1024
TIMEOUT = 120
TOOLS = {"photorec": ("photorec", "photorec_win.exe"),
         "testdisk": ("testdisk", "testdisk_win.exe")}
# Deliberately narrow: this first increment only carves and validates PNG/JPEG.
PHOTO_COMMAND = "partition_none,fileopt,everything,disable,jpg,enable,png,enable,wholespace,search"


@dataclass(frozen=True)
class Exported:
    name: str
    kind: str
    length: int
    sha256: str
    path: str
    engine: str = "PhotoRec"
    validation: str = "Exportado · imagem decodificada; original não comprovado"


def executable(engine):
    if engine not in TOOLS:
        raise ValueError("Motor CGSecurity inválido")
    return next((p for name in TOOLS[engine] if (p := shutil.which(name))), None)


def available(engine):
    return executable(engine) is not None


def check_cancel(cancel):
    if cancel():
        raise Cancelled("Operação CGSecurity cancelada")


def file_hash(path, cancel=lambda: False):
    digest = hashlib.sha256()
    with Path(path).open("rb") as f:
        for data in iter(lambda: f.read(CHUNK), b""):
            check_cancel(cancel)
            digest.update(data)
    return digest.hexdigest()


@contextmanager
def private_copy(source, dest, cancel, progress):
    source = Path(source).resolve(strict=True)
    dest = Path(dest).resolve(strict=True)
    if not source.is_file() or not dest.is_dir():
        raise ValueError("Escolha uma imagem regular e um diretório de destino")
    # Explicitly reject segmented images (the adapter guarantees one source only).
    if re.fullmatch(r"\.\d{2,}", source.suffix):
        raise ValueError("Imagem segmentada não suportada")
    original = identity(source)
    size = original[2]
    if not 0 < size <= MAX_IMAGE:
        raise ValueError("Limite desta alpha: 512 MiB por imagem regular")
    if shutil.disk_usage(dest).free < size + MAX_OUTPUT + MAX_LOG:
        raise ValueError("Espaço insuficiente no destino para cópia e resultados")
    with tempfile.TemporaryDirectory(prefix=".tom-cg-", dir=dest) as tmp:
        work = Path(tmp)
        copy = work / "image.img"
        digest = hashlib.sha256(); done = 0
        with source.open("rb") as src, copy.open("xb") as out:
            for data in iter(lambda: src.read(CHUNK), b""):
                check_cancel(cancel)
                done += len(data)
                if done > size:
                    raise ValueError("Imagem mudou durante a cópia")
                out.write(data)
                digest.update(data)
                progress(25 * done // size)
            out.flush()
            os.fsync(out.fileno())
        if done != size or identity(source) != original:
            raise ValueError("Imagem mudou durante a cópia")
        expected = digest.hexdigest()
        # Tool receives only a relative path inside the private directory.
        # Permission is defense in depth; cleanup needs writable files on Windows.
        copy.chmod(stat.S_IRUSR)
        try:
            yield work, copy, expected, source, original
        finally:
            if copy.exists():
                copy.chmod(stat.S_IRUSR | stat.S_IWUSR)


def assert_preserved(copy, source, expected, original, cancel):
    if identity(source) != original or file_hash(source, cancel) != expected:
        raise ValueError("Imagem original mudou durante a operação")
    if file_hash(copy, cancel) != expected:
        raise ValueError("Motor modificou a cópia; resultados rejeitados")


def tree_usage(work, copy):
    total = count = 0
    for root, dirs, files in os.walk(work, followlinks=False):
        for name in dirs + files:
            p = Path(root) / name
            if p.is_symlink():
                raise RuntimeError("Link inesperado nos resultados do motor")
        for name in files:
            p = Path(root) / name
            if p == copy:
                continue
            try:
                st = p.stat()
            except FileNotFoundError:
                continue  # external tool may rename transient files
            if not stat.S_ISREG(st.st_mode):
                raise RuntimeError("Arquivo não regular gerado pelo motor")
            # Log files are included in the budget.
            count += 1
            total += st.st_size
            if count > MAX_FILES + 16 or total > MAX_OUTPUT:
                raise RuntimeError("Limite de resultados CGSecurity atingido")
    return count, total


def run_engine(engine, work, copy, cancel=lambda: False):
    exe = executable(engine)
    if not exe:
        raise RuntimeError("Instale os binários oficiais de " + engine + " no PATH")
    check_cancel(cancel)
    args = (["-l", copy.name] if engine == "testdisk" else
            ["/d", "recovered", "/cmd", copy.name, PHOTO_COMMAND])
    env = dict(os.environ)
    env["TERM"] = "xterm"
    log = bytearray()
    # PhotoRec uses curses; supply a real pseudo-terminal on Unix without a shell.
    if engine == "photorec" and os.name != "nt":
        import pty
        import select
        import errno
        import struct
        import fcntl
        import termios
        master, slave = pty.openpty()
        try:
            fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 30, 100, 0, 0))
            proc = subprocess.Popen([exe, *args], cwd=work, env=env, stdin=slave,
                                    stdout=slave, stderr=slave, shell=False)
            os.close(slave); slave = None
            deadline = time.monotonic()+TIMEOUT
            try:
                while True:
                    check_cancel(cancel)
                    if time.monotonic() > deadline:
                        raise RuntimeError("Tempo limite CGSecurity")
                    if select.select([master], [], [], .05)[0]:
                        try:
                            data = os.read(master, 65536)
                        except OSError as e:
                            if e.errno != errno.EIO:
                                raise
                            data = b""
                        log.extend(data)
                        if len(log) > MAX_LOG:
                            raise RuntimeError("Limite de log CGSecurity")
                    tree_usage(work, copy)
                    if proc.poll() is not None:
                        break
                if proc.returncode:
                    raise RuntimeError(f"{engine} saiu com código {proc.returncode}: {bytes(log[-500:]).decode(errors='replace')}")
            finally:
                if proc.poll() is None:
                    proc.kill()
                proc.wait()
        finally:
            if slave is not None:
                os.close(slave)
            os.close(master)
    else:
        logfile = work / "console.log"
        with logfile.open("xb") as out:
            proc = subprocess.Popen([exe, *args], cwd=work, env=env,
                                    stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, shell=False)
            deadline = time.monotonic()+TIMEOUT
            try:
                while proc.poll() is None:
                    check_cancel(cancel)
                    if time.monotonic() > deadline or logfile.stat().st_size > MAX_LOG:
                        raise RuntimeError("Limite de execução CGSecurity")
                    tree_usage(work, copy)
                    time.sleep(.05)
                check_cancel(cancel)
                if logfile.stat().st_size > MAX_LOG:
                    raise RuntimeError("Limite de log CGSecurity")
                if proc.returncode:
                    raise RuntimeError(f"{engine} saiu com código {proc.returncode}")
            finally:
                if proc.poll() is None:
                    proc.kill()
                proc.wait()
        log.extend(logfile.read_bytes())
    tree_usage(work, copy)
    return bytes(log)


def collect(work, cancel):
    """Validate only regular PNG/JPEG results; source names never become paths."""
    seen = set()
    for directory in sorted(work.glob("recovered.*")):
        if directory.is_symlink() or not directory.is_dir():
            raise RuntimeError("Diretório de resultados inválido")
        for p in sorted(directory.iterdir()):
            check_cancel(cancel)
            if p.is_symlink():
                raise RuntimeError("Link inesperado nos resultados")
            if not p.is_file() or p.stat().st_size > MAX_FILE:
                continue
            kind = {".png": "PNG", ".jpg": "JPEG", ".jpeg": "JPEG"}.get(p.suffix.lower())
            if not kind or not verify_image(p.read_bytes(), kind):
                continue
            digest = file_hash(p, cancel)
            if digest not in seen:
                seen.add(digest)
                yield p, kind, digest


def execute(engine, source, dest, cancel=lambda: False, progress=lambda n: None):
    if not available(engine):
        raise RuntimeError("Motor opcional não instalado: " + engine)
    dest = Path(dest).resolve(strict=True)
    with private_copy(source, dest, cancel, progress) as (work, copy, digest, original, ident):
        progress(30)
        log = run_engine(engine, work, copy, cancel)
        progress(80)
        assert_preserved(copy, original, digest, ident, cancel)
        results = list(collect(work, cancel)) if engine == "photorec" else []
        check_cancel(cancel)
        session = Path(tempfile.mkdtemp(prefix="TOM-"+engine+"-", dir=dest))
        try:
            records = []
            for p, kind, sha in results:
                check_cancel(cancel)
                out = session / ("PHOTOREC_"+sha+".bin")
                with out.open("xb") as f:
                    with p.open("rb") as src:
                        shutil.copyfileobj(src, f, CHUNK)
                if file_hash(out, cancel) != sha:
                    raise RuntimeError("Falha de integridade da exportação")
                records.append({"file": out.name, "kind": kind, "bytes": out.stat().st_size,
                                "sha256": sha, "validation": "Imagem decodificada; identidade original não comprovada"})
            # Raw console output in JSON, never executed or interpolated into HTML.
            text = log.decode("utf-8", errors="replace")
            report = {"engine": engine, "source_sha256": digest, "source_preserved": True,
                      "copy_preserved": True, "files": records,
                      "scope": "PNG/JPEG de imagem de volume" if engine == "photorec" else "listagem diagnóstica; sem reparação",
                      "console": text}
            with (session/"relatorio.json").open("x", encoding="utf-8") as f:
                json.dump(report, f, ensure_ascii=True, indent=2)
            progress(100)
            return {"path": str(session), "count": len(records), "sha256": digest, "files": records}
        except BaseException:
            shutil.rmtree(session)
            raise


def main():
    p = argparse.ArgumentParser()
    p.add_argument("engine", choices=TOOLS)
    p.add_argument("image")
    p.add_argument("destination")
    p.add_argument("--confirm-separate-disk", action="store_true")
    a = p.parse_args()
    if not a.confirm_separate_disk:
        p.error("Confirme o destino em outro disco físico")
    print(json.dumps(execute(a.engine, a.image, a.destination), ensure_ascii=True))


if __name__ == "__main__":
    main()
