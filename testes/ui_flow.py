"""CI screenshot and real end-to-end Qt flow on synthetic disk image only."""
import os,sys,tempfile,time,io
from pathlib import Path
from PIL import Image
from PySide6.QtWidgets import QApplication,QFileDialog,QMessageBox
from programa.__main__ import Window
def wait(app,w):
    until=time.monotonic()+20
    while w.worker is not None and time.monotonic()<until:
        app.processEvents();time.sleep(.01)
    assert w.worker is None,"worker timed out"
    app.processEvents()
def main():
    app=QApplication([]);w=Window();w.show();app.processEvents()
    out=Path("evidencias-ci");out.mkdir(exist_ok=True)
    assert w.grab().save(str(out/"01-inicio.png"))
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/"fixture.img";dest=Path(d)/"output";dest.mkdir()
        x=io.BytesIO();Image.new("RGB",(24,24),"blue").save(x,format="PNG")
        original=b"\0"*100+x.getvalue();p.write_bytes(original)
        QFileDialog.getOpenFileName=lambda *a,**k:(str(p),"")
        w.image.click();assert w.start.isEnabled()
        w.start.click();wait(app,w);assert len(w.rows)==1 and not w.scan_failed
        w.table.selectRow(0);app.processEvents();assert w.save.isEnabled()
        assert w.grab().save(str(out/"02-resultados.png"))
        w.more.click();wait(app,w);assert len(w.rows)==1
        w.table.selectRow(0);app.processEvents()
        QFileDialog.getExistingDirectory=lambda *a,**k:str(dest)
        QMessageBox.question=lambda *a,**k:QMessageBox.StandardButton.Yes
        w.save.click();wait(app,w)
        assert len(list(dest.iterdir()))==1 and next(dest.iterdir()).read_bytes()==x.getvalue()
        assert p.read_bytes()==original
        assert w.grab().save(str(out/"03-recuperado.png"))
    w.close();print("UI flow and source preservation passed")
if __name__=="__main__":main()
