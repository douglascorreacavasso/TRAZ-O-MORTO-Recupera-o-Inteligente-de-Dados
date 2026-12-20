"""Required Linux CI check with system binaries, not mocks or fabricated results."""
import hashlib
import subprocess
import tempfile
from pathlib import Path
from unittest.mock import patch
from PySide6.QtWidgets import QApplication,QFileDialog,QMessageBox
from programa.__main__ import Window
from programa import tsk
from testes.ui_flow import wait

def main():
    assert tsk.available(), "fls/icat missing"
    with tempfile.TemporaryDirectory() as d:
        root=Path(d);p=root/"volume.img";fixture=root/"EVIDENCE.TXT"
        payload=b"TOM controlled deletion fixture\r\n"*20
        fixture.write_bytes(payload)
        with p.open("wb") as f:f.truncate(32*1024*1024)
        subprocess.run(["mkfs.vfat","-F","16",str(p)],check=True)
        subprocess.run(["mcopy","-i",str(p),str(fixture),"::EVIDENCE.TXT"],check=True)
        subprocess.run(["mdel","-i",str(p),"::EVIDENCE.TXT"],check=True)
        before=hashlib.sha256(p.read_bytes()).hexdigest()
        dest=root/"export";dest.mkdir()
        app=QApplication([]);w=Window();w.show();app.processEvents()
        with patch.object(QFileDialog,"getOpenFileName",return_value=(str(p),"")):w.image.click()
        w.start.click();wait(app,w)
        assert w.external.isVisible() and not w.scan_failed
        w.external.click();wait(app,w)
        assert not w.scan_failed,w.status.text()
        expected=hashlib.sha256(payload).hexdigest()
        idx=next(i for i,c in enumerate(w.rows) if c.engine=="TSK" and c.sha256==expected)
        w.table.selectRow(idx);app.processEvents()
        screenshots=Path("evidencias-ci");screenshots.mkdir(exist_ok=True)
        assert w.grab().save(str(screenshots/"05-tsk-real-resultados.png"))
        with patch.object(QFileDialog,"getExistingDirectory",return_value=str(dest)),patch.object(QMessageBox,"question",return_value=QMessageBox.StandardButton.Yes):
            w.save.click();wait(app,w)
        assert not w.scan_failed,w.status.text()
        files=list(dest.iterdir());assert len(files)==1
        assert files[0].read_bytes()==payload
        assert hashlib.sha256(p.read_bytes()).hexdigest()==before
        assert w.grab().save(str(screenshots/"06-tsk-real-recuperado.png"))
        print(f"TSK real FAT16: bytes={len(payload)} sha256={expected}; image_sha256={before}; source unchanged")
        w.close()
if __name__=="__main__":main()
