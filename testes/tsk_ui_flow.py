"""Exercise TSK orchestration in real Qt; mock only absent external executable."""
import tempfile
from pathlib import Path
from unittest.mock import patch
from PySide6.QtWidgets import QApplication,QFileDialog,QMessageBox
from programa.__main__ import Window
from testes.ui_flow import wait

def main():
    app=QApplication([]);w=Window();w.show();app.processEvents()
    out=Path("evidencias-ci");out.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/"image.img";p.write_bytes(b"\x00"*4096)
        dest=Path(d)/"export";dest.mkdir()
        with patch.object(QFileDialog,"getOpenFileName",return_value=(str(p),"")):
            w.image.click()
        w.start.click();wait(app,w)
        assert not w.rows and w.external.isVisible()
        with patch("programa.tsk.available",return_value=True),patch("programa.tsk.run",side_effect=[b"r/r * 42: teste.txt\n",b"known bytes"]):
            w.external.click();wait(app,w)
        assert len(w.rows)==1 and w.rows[0].engine=="TSK" and not w.scan_failed
        assert w.table.item(0,3).text()=="inode 42"
        w.table.selectRow(0);app.processEvents();assert w.save.isEnabled()
        assert w.grab().save(str(out/"04-tsk-interface-mock.png"))
        with patch.object(QFileDialog,"getExistingDirectory",return_value=str(dest)),patch.object(QMessageBox,"question",return_value=QMessageBox.StandardButton.Yes),patch("programa.tsk.run",return_value=b"known bytes"):
            w.save.click();wait(app,w)
        assert not w.scan_failed and next(dest.iterdir()).read_bytes()==b"known bytes"
        assert p.read_bytes()==b"\x00"*4096
    w.close();print("TSK Qt orchestration passed (mocked external command)")
if __name__=="__main__":main()
