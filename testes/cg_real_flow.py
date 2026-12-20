"""Linux CI: real PhotoRec carving of deleted PNG/JPEG and TestDisk diagnosis."""
import hashlib
import json
import subprocess
import tempfile
import time
from pathlib import Path
from unittest.mock import patch
from PIL import Image
from PySide6.QtWidgets import QApplication,QFileDialog,QMessageBox
from programa.__main__ import Window
from programa import cgsecurity

def wait(app,w):
    deadline=time.monotonic()+155
    while w.worker is not None and time.monotonic()<deadline:
        app.processEvents();time.sleep(.02)
    assert w.worker is None,"worker timeout"
    app.processEvents()

def main():
    assert all(cgsecurity.available(e) for e in ("photorec","testdisk"))
    with tempfile.TemporaryDirectory() as d:
        root=Path(d);img=root/"disk.img";dest=root/"export";dest.mkdir()
        with img.open("wb") as f:f.truncate(32*1024*1024)
        subprocess.run(["mkfs.vfat","-F","16",str(img)],check=True)
        im=Image.new("RGB",(96,96))
        im.putdata([((i*19)%256,(i*23)%256,(i*29)%256) for i in range(96*96)])
        inputs=[]
        for name,fmt in (("PROVA.PNG","PNG"),("PROVA.JPG","JPEG")):
            f=root/name;im.save(f,format=fmt)
            data=f.read_bytes();inputs.append((name,len(data),hashlib.sha256(data).hexdigest()))
            subprocess.run(["mcopy","-i",str(img),str(f),"::"+name],check=True)
        for name,_,_ in inputs:subprocess.run(["mdel","-i",str(img),"::"+name],check=True)
        before=cgsecurity.file_hash(img)
        app=QApplication([]);w=Window();w.show();app.processEvents()
        with patch.object(QFileDialog,"getOpenFileName",return_value=(str(img),"")):w.image.click()
        w.start.click();wait(app,w);assert not w.scan_failed
        out=Path("evidencias-ci");out.mkdir(exist_ok=True)
        with patch.object(QFileDialog,"getExistingDirectory",return_value=str(dest)),patch.object(QMessageBox,"question",return_value=QMessageBox.StandardButton.Yes):
            w.cg_photo.trigger();wait(app,w)
            assert not w.scan_failed,w.status.text()
            pr=next(dest.glob("TOM-photorec-*/relatorio.json"))
            report=json.loads(pr.read_text(encoding="utf-8"))
            found={f["sha256"]:f for f in report["files"]}
            for name,size,sha in inputs:
                assert sha in found, f"{name} missing; recovered={list(found)}; console={report['console'][-1200:]}"
                assert cgsecurity.file_hash(pr.parent/found[sha]["file"])==sha
                print(f"PhotoRec real: {name} bytes={size} sha256={sha}")
            assert {c.sha256 for c in w.rows if c.engine=="PhotoRec"} >= {sha for _,_,sha in inputs}
            assert w.grab().save(str(out/"08-photorec-real.png"))
            w.cg_test.trigger();wait(app,w)
            assert not w.scan_failed,w.status.text()
            tr=next(dest.glob("TOM-testdisk-*/relatorio.json"))
            diagnostic=json.loads(tr.read_text(encoding="utf-8"))
            assert diagnostic["engine"]=="testdisk" and "image.img" in diagnostic["console"],diagnostic["console"]
            assert "FAT16" in diagnostic["console"] or "FAT" in diagnostic["console"],diagnostic["console"]
            assert w.grab().save(str(out/"09-testdisk-real.png"))
        assert cgsecurity.file_hash(img)==before
        assert not list(dest.glob(".tom-cg-*"))
        print(f"TestDisk real: FAT diagnosis; image_sha256={before}; original unchanged")
        w.close()
if __name__=="__main__":main()
