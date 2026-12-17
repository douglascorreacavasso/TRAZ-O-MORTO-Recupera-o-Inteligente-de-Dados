import sys, os, threading
from pathlib import Path
from PySide6.QtCore import Qt,QThread,Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (QApplication,QWidget,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QComboBox,QFileDialog,QProgressBar,QTableWidget,QTableWidgetItem,QHeaderView,QMessageBox,QAbstractItemView,QLineEdit,QFrame)
from .core import Source,scan,recover
from .fat import quick_scan

ROOT=Path(__file__).resolve().parent.parent
class Worker(QThread):
    item=Signal(object); progress=Signal(int); status=Signal(str); failed=Signal(str)
    def __init__(self,source,volume,candidates=None,destination=None,deep=False):
        super().__init__(); self.source=source;self.volume=volume;self.candidates=candidates;self.destination=destination;self.stop=threading.Event();self.deep=deep
    def run(self):
        try:
            with Source(self.source,self.volume) as src:
                if self.candidates is None:
                    progress=lambda a,b:self.progress.emit(int(100*a/max(1,b)))
                    if not self.deep:
                        result,count=quick_scan(src,self.item.emit,progress,self.stop.is_set)
                        if result!="unsupported":
                            self.status.emit({"complete":f"Varredura FAT: {count} candidato(s). Aprofunde se necessário.","cancelled":"Varredura interrompida","limit":"Limite de candidatos atingido"}[result])
                            return
                    result=scan(src,self.item.emit,progress,self.stop.is_set)
                    self.status.emit({"complete":"Varredura por assinaturas concluída (PNG/JPEG)","cancelled":"Varredura interrompida","limit":"Limite de 2.000 candidatos atingido"}[result])
                else:
                    ok=0
                    for n,c in enumerate(self.candidates):
                        if self.stop.is_set(): break
                        recover(src,c,self.destination);ok+=1
                        self.progress.emit(int(100*(n+1)/len(self.candidates)))
                    self.status.emit(f"{ok} arquivo(s) salvo(s), sem sobrescrita.")
        except Exception as e: self.failed.emit(str(e))

class Window(QWidget):
    def __init__(self):
        super().__init__();self.setWindowTitle("TRAZ DE VOLTA • TOM");self.resize(1000,650);self.setMinimumSize(720,420)
        self.setWindowIcon(QIcon(str(ROOT/"assets/tom.svg")))
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint|Qt.WindowType.Window)
        self.worker=None;self.source=None;self.rows=[];self.selected_image=None;self.keys=set()
        outer=QVBoxLayout(self);outer.setContentsMargins(12,12,12,12)
        frame=QFrame();frame.setObjectName("glass");outer.addWidget(frame);main=QVBoxLayout(frame);main.setContentsMargins(20,16,20,18);main.setSpacing(13)
        title=QHBoxLayout(); logo=QLabel();logo.setPixmap(self.windowIcon().pixmap(42,42));title.addWidget(logo)
        name=QLabel("TRAZ DE VOLTA");name.setObjectName("title");title.addWidget(name);title.addStretch()
        minimize=QPushButton("—");minimize.clicked.connect(self.showMinimized);close=QPushButton("×");close.clicked.connect(self.close);title.addWidget(minimize);title.addWidget(close);main.addLayout(title)
        subtitle=QLabel("Escolha o disco e faça a varredura.");main.addWidget(subtitle)
        bar=QHBoxLayout();self.drives=QComboBox();self.drives.addItem("Selecione uma unidade…",None)
        if os.name=="nt":
            from .windows import volumes
            for v in volumes():self.drives.addItem(v,v)
        self.drives.currentIndexChanged.connect(self.choose_drive)
        bar.addWidget(self.drives,2);self.image=QPushButton("Abrir imagem de disco");self.image.clicked.connect(self.choose_image);bar.addWidget(self.image)
        self.start=QPushButton("Fazer varredura");self.start.setObjectName("primary");self.start.clicked.connect(self.start_scan);self.start.setEnabled(False);bar.addWidget(self.start);main.addLayout(bar)
        self.status=QLabel("Somente leitura • FAT16/32 (raiz) e PNG/JPEG • Alpha experimental");self.status.setWordWrap(True);main.addWidget(self.status)
        self.search=QLineEdit();self.search.setPlaceholderText("Filtrar resultados por tipo, nome gerado ou posição");self.search.textChanged.connect(self.filter);main.addWidget(self.search);self.search.hide()
        self.table=QTableWidget(0,5);self.table.setHorizontalHeaderLabels(["Arquivo","Tipo","Tamanho","Posição","Validação"]);self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch);self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows);self.table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection);self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers);self.table.itemSelectionChanged.connect(self.selection);main.addWidget(self.table,1);self.table.hide()
        self.empty=QLabel("◉\nNenhuma varredura iniciada");self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter);self.empty.setObjectName("empty");main.addWidget(self.empty,1)
        self.progress=QProgressBar();self.progress.hide();main.addWidget(self.progress)
        actions=QHBoxLayout();self.cancel=QPushButton("Cancelar");self.cancel.clicked.connect(self.stop);self.cancel.hide();actions.addWidget(self.cancel)
        self.more=QPushButton("Varredura profunda");self.more.clicked.connect(self.tools);self.more.hide();actions.addWidget(self.more);actions.addStretch()
        self.save=QPushButton("Recuperar selecionados");self.save.setObjectName("primary");self.save.clicked.connect(self.save_files);self.save.hide();self.save.setEnabled(False);actions.addWidget(self.save);main.addLayout(actions)
        self.setStyleSheet("""QWidget {color:#eaf5ff;font: 14px 'Segoe UI';} QFrame#glass{background:rgba(9,26,48,193);border:1px solid #5088bd;border-radius:20px;} QLabel#title{font-size:22px;font-weight:700;color:#d9f5ff;} QLabel#empty{font-size:20px;color:#90b4d8;} QPushButton,QComboBox,QLineEdit{background:rgba(35,75,116,225);border:1px solid #416e9d;border-radius:9px;padding:9px;} QPushButton:hover{background:#315f90;} QPushButton:disabled{color:#728ba4;background:#16293d;} QPushButton#primary{background:#166add;border-color:#55b5ff;font-weight:600;} QPushButton#primary:disabled{background:#18364f;color:#91a7ba;} QTableWidget{background:rgba(10,28,49,235);gridline-color:#25405c;border:1px solid #31577a;selection-background-color:#1e5792;} QHeaderView::section{background:#142f51;color:#def2ff;padding:7px;border:0;} QProgressBar{background:#14283e;border:1px solid #31577a;border-radius:6px;text-align:center;} QProgressBar::chunk{background:#1e9dff;border-radius:5px;} """)
    def mousePressEvent(self,e):
        if e.button()==Qt.MouseButton.LeftButton and e.position().y()<82:
            if self.windowHandle():self.windowHandle().startSystemMove()
        super().mousePressEvent(e)
    def choose_drive(self):
        v=self.drives.currentData();self.source=(v,True) if v else None;self.selected_image=None;self.start.setEnabled(bool(v) and not self.worker)
        self.reset_results()
    def choose_image(self):
        p,_=QFileDialog.getOpenFileName(self,"Escolha uma imagem de disco","","Imagens (*.img *.dd *.raw *.bin);;Todos (*)")
        if p:
            self.drives.setCurrentIndex(0);self.source=(p,False);self.selected_image=p;self.start.setEnabled(True);self.reset_results();self.status.setText("Imagem selecionada: "+Path(p).name)
    def reset_results(self):
        self.rows.clear();self.keys.clear();self.table.setRowCount(0);self.table.hide();self.search.hide();self.save.hide();self.more.hide();self.empty.show();self.progress.hide()
    def start_scan(self):
        if not self.source or self.worker:return
        if self.source[1] and QMessageBox.question(self,"Leitura experimental","Use somente mídia autorizada e saudável. Discos com falha física devem ser clonados antes. A unidade do sistema está bloqueada. Prosseguir?")!=QMessageBox.StandardButton.Yes:return
        self.reset_results();self.empty.hide();self.table.show();self.search.show();self.progress.show();self.progress.setValue(0);self.status.setText("Varrendo em somente leitura…")
        self.launch(Worker(*self.source))
    def launch(self,w):
        self.worker=w;self.drives.setEnabled(False);self.image.setEnabled(False);self.start.setEnabled(False);self.save.setEnabled(False);self.cancel.show();self.cancel.setEnabled(True);self.more.setEnabled(False)
        w.item.connect(self.add);w.progress.connect(self.progress.setValue);w.status.connect(self.status.setText);w.failed.connect(self.error);w.finished.connect(self.done);w.start()
    def error(self,s): self.status.setText("Interrompido: "+s)
    def stop(self):
        if self.worker:self.worker.stop.set();self.cancel.setEnabled(False)
    def done(self):
        self.worker=None;self.drives.setEnabled(True);self.image.setEnabled(True);self.start.setEnabled(bool(self.source));self.cancel.hide();self.more.show();self.more.setEnabled(True);self.save.show();self.selection()
    def add(self,c):
        key=(c.offset,c.length,c.sha256)
        if key in self.keys:return
        if len(self.rows)>=4000:return
        self.keys.add(key);r=len(self.rows);self.rows.append(c);self.table.insertRow(r)
        for col,val in enumerate([c.name or f"TOM_{c.offset:016x}.{c.kind.lower()}",c.kind+" · "+c.engine,f"{c.length:,} bytes",f"0x{c.offset:X}",c.validation]):
            self.table.setItem(r,col,QTableWidgetItem(val))
        self.table.setRowHidden(r,not any(self.search.text().lower() in self.table.item(r,col).text().lower() for col in range(5)))
    def filter(self,*args):
        s=self.search.text().lower()
        for r in range(self.table.rowCount()):
            self.table.setRowHidden(r,not any(s in self.table.item(r,c).text().lower() for c in range(5)))
        self.selection()
    def selection(self):self.save.setEnabled(not self.worker and any(not self.table.isRowHidden(i.row()) for i in self.table.selectionModel().selectedRows()))
    def save_files(self):
        if self.worker or not self.source:return
        selected=[self.rows[i.row()] for i in self.table.selectionModel().selectedRows() if not self.table.isRowHidden(i.row())]
        if not selected:return
        d=QFileDialog.getExistingDirectory(self,"Escolha destino em outro disco físico")
        if not d:return
        if not self.source[1] and QMessageBox.question(self,"Destino","Confirme que esta pasta não está na mídia original que você deseja recuperar.")!=QMessageBox.StandardButton.Yes:return
        self.progress.show();self.progress.setValue(0);self.launch(Worker(*self.source,selected,d))
    def tools(self):
        if self.worker or not self.source:return
        self.progress.show();self.progress.setValue(0)
        self.status.setText("Investigando assinaturas PNG/JPEG; resultados anteriores preservados…")
        self.launch(Worker(*self.source,deep=True))
    def closeEvent(self,e):
        if self.worker:self.stop();e.ignore();self.status.setText("Cancelando; feche após a operação terminar.")
        else:e.accept()

def main():
    app=QApplication(sys.argv);app.setApplicationName("TRAZ DE VOLTA");app.setWindowIcon(QIcon(str(ROOT/"assets/tom.svg")));window=Window();window.show();sys.exit(app.exec())
if __name__=="__main__":main()
