"""Real Qt interface with simulated external process (cross-platform)."""
import io
import json
import tempfile
from pathlib import Path
from unittest.mock import patch
from PIL import Image
from PySide6.QtWidgets import QApplication,QFileDialog,QMessageBox
from programa.__main__ import Window
from testes.ui_flow import wait

def main():
    app=QApplication([]);w=Window();w.show();app.processEvents()
    out=Path("evidencias-ci");out.mkdir(exist_ok=True)
    def command(engine, work, copy, cancel):
        if engine=="photorec":
            d=work/"recovered.1";d.mkdir();Image.new("RGB",(30,30),"red").save(d/"f0001.png")
        return b"Mock CGSecurity"
    with tempfile.TemporaryDirectory() as d:
        root=Path(d);img=root/"fixture.img";img.write_bytes(b"\0"*4096);dest=root/"export";dest.mkdir()
        with patch.object(QFileDialog,"getOpenFileName",return_value=(str(img),"")):w.image.click()
        w.start.click();wait(app,w)
        assert w.cg.isVisible() and not w.scan_failed
        with patch("programa.cgsecurity.available",return_value=True), patch("programa.cgsecurity.run_engine",side_effect=command), patch.object(QFileDialog,"getExistingDirectory",return_value=str(dest)),patch.object(QMessageBox,"question",return_value=QMessageBox.StandardButton.Yes):
            w.cg_photo.trigger();wait(app,w)
            assert not w.scan_failed and "PhotoRec: 1" in w.status.text(),w.status.text()
            assert len(w.rows)==1 and w.rows[0].engine=="PhotoRec"
            w.table.selectRow(0);app.processEvents();assert not w.save.isEnabled()
            assert w.grab().save(str(out/"07-photorec-interface-mock.png"))
            w.cg_test.trigger();wait(app,w)
            assert not w.scan_failed and "TestDisk: 0" in w.status.text(),w.status.text()
        reports=[json.loads(p.read_text(encoding="utf-8")) for p in dest.glob("*/relatorio.json")]
        assert {r["engine"] for r in reports}=={"photorec","testdisk"}
        assert img.read_bytes()==b"\0"*4096
    w.close();print("CGSecurity Qt orchestration passed (mocked binaries)")
if __name__=="__main__":main()
