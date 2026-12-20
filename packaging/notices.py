"""Collect installed upstream distribution license texts for the binary candidate."""
import importlib.metadata as metadata
from pathlib import Path
import shutil

ROOT=Path(__file__).resolve().parent.parent
out=ROOT/"dist"/"TRAZ-DE-VOLTA"/"third-party-notices"
out.mkdir(parents=True,exist_ok=True)
lines=["TRAZ DE VOLTA — Candidata de distribuição, não assinatura de código.",
       "Dependências empacotadas: Python, PySide6/Qt (bibliotecas dinâmicas), Pillow, PyInstaller.",
       "Não inclui TSK, PhotoRec ou TestDisk: instalação oficial separada.",
       "Licenças e fontes upstream: https://www.python.org/ ; https://code.qt.io/ ; https://github.com/python-pillow/Pillow ; https://github.com/pyinstaller/pyinstaller",
       "Consulte os textos de licença coletados nesta pasta. A revisão jurídica de distribuição permanece pendente."]
for name in ("PySide6","PySide6-Essentials","PySide6-Addons","shiboken6","Pillow","PyInstaller"):
    dist=metadata.distribution(name);lines.append(f"{dist.metadata['Name']} {dist.version}")
    for f in dist.files or []:
        path=Path(str(f))
        if not any(t in str(path).lower() for t in ("license","licence","copying","notice")):continue
        src=Path(dist.locate_file(f))
        if not src.is_file() or src.stat().st_size>2*1024*1024:continue
        if any(part==".." for part in path.parts) or path.is_absolute():continue
        target=out/name/path
        target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,target)
(out/"NOTICES.txt").write_text("\n".join(lines)+"\n",encoding="utf-8")
