"""Convert the original Necromante SVG to multi-resolution Windows ICO."""
from pathlib import Path
from PySide6.QtGui import QImage,QPainter
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtCore import Qt
from PIL import Image
import io

ROOT=Path(__file__).resolve().parent.parent
def main():
    renderer=QSvgRenderer(str(ROOT/"assets/tom.svg"))
    if not renderer.isValid():raise RuntimeError("SVG inválido")
    image=QImage(256,256,QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    painter=QPainter(image);renderer.render(painter);painter.end()
    out=ROOT/"packaging"/"tom-icon.png";assert image.save(str(out))
    with Image.open(out) as im:
        im.save(ROOT/"packaging"/"tom.ico",sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])
    out.unlink()
if __name__=="__main__":main()
