import sys, os, threading
from pathlib import Path
if __name__ == '__main__' and '--synthetic-cain' in sys.argv:
    from .cain_fixture import main as fixture_main
    fixture_main(sys.argv[sys.argv.index('--synthetic-cain')+1:])
    raise SystemExit(0)
from PySide6.QtCore import Qt,QThread,Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (QApplication,QWidget,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QComboBox,QFileDialog,QProgressBar,QTableWidget,QTableWidgetItem,QHeaderView,QMessageBox,QAbstractItemView,QLineEdit,QFrame,QMenu)
from .core import Source,scan,recover
from .fat import quick_scan
from .ntfs import quick_scan as ntfs_scan
from .exfat import quick_scan as exfat_scan
from .theme import STYLE
from . import tsk,cgsecurity

ROOT=Path(__file__).resolve().parent.parent
class Worker(QThread):
    item=Signal(object); progress=Signal(int); status=Signal(str); failed=Signal(str)
    def __init__(self,source,volume,candidates=None,destination=None,deep=False,external=False,cg_engine=None):
        super().__init__(); self.source=source;self.volume=volume;self.candidates=candidates;self.destination=destination;self.stop=threading.Event();self.deep=deep;self.external=external;self.cg_engine=cg_engine
    def run(self):
        try:
            if self.cg_engine:
                if self.volume:raise ValueError("Motor externo aceita somente imagens regulares")
                result=cgsecurity.execute(self.cg_engine,self.source,self.destination,self.stop.is_set,self.progress.emit)
                for f in result["files"]:
                    self.item.emit(cgsecurity.Exported(f["file"],f["kind"],f["bytes"],f["sha256"],str(Path(result["path"])/f["file"])))
                label="PhotoRec" if self.cg_engine=="photorec" else "TestDisk"
                self.status.emit(f"{label}: {result['count']} arquivo(s) exportado(s). Relatório: {result['path']}/relatorio.json")
                return
            if self.external:
                if self.volume:raise ValueError("TSK aceita somente imagens regulares")
                stats=tsk.scan(self.source,self.item.emit,lambda a,b:self.progress.emit(int(100*a/max(1,b))),self.stop.is_set)
                self.status.emit(f"TSK: {stats['count']} candidato(s), {stats['errors']} extração(ões) indisponível(is)" + ("; limite atingido." if stats['limited'] else "."))
                return
            with Source(self.source,self.volume) as src:
                if self.candidates is None:
                    progress=lambda a,b:self.progress.emit(int(100*a/max(1,b)))
                    if not self.deep:
                        for label,engine in (("FAT",quick_scan),("NTFS",ntfs_scan),("exFAT",exfat_scan)):
                            result,count=engine(src,self.item.emit,progress,self.stop.is_set)
                            if result=="unsupported":continue
                            self.status.emit({"complete":f"{label}: {count} candidato(s). Aprofunde se necessário.","partial":f"{label}: {count} candidato(s); busca parcial.","cancelled":"Varredura interrompida","limit":"Limite de candidatos atingido"}[result])
                            return
                    result=scan(src,self.item.emit,progress,self.stop.is_set)
                    self.status.emit({"complete":"Varredura por assinaturas concluída (PNG/JPEG)","cancelled":"Varredura interrompida","limit":"Limite de 2.000 candidatos atingido"}[result])
                else:
                    ok=0
                    for n,c in enumerate(self.candidates):
                        if self.stop.is_set(): break
                        if isinstance(c,tsk.TSKCandidate):
                            if self.volume:raise ValueError("TSK aceita somente imagens regulares")
                            tsk.recover(self.source,c,self.destination,self.stop.is_set)
                        else:recover(src,c,self.destination)
                        ok+=1
                        self.progress.emit(int(100*(n+1)/len(self.candidates)))
                    self.status.emit(f"{ok} arquivo(s) salvo(s), sem sobrescrita.")
        except tsk.Cancelled: self.status.emit("Operação externa cancelada")
        except Exception as e: self.failed.emit(str(e))

class Window(QWidget):
    def __init__(self):
        super().__init__();self.setWindowTitle("TRAZ DE VOLTA • TOM");self.resize(1000,650);self.setMinimumSize(720,420)
        self.setWindowIcon(QIcon(str(ROOT/"assets/tom.svg")))
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint|Qt.WindowType.Window)
        self.worker=None;self.source=None;self.rows=[];self.selected_image=None;self.keys=set();self.scan_failed=False
        outer=QVBoxLayout(self);outer.setContentsMargins(12,12,12,12)
        frame=QFrame();frame.setObjectName("glass");outer.addWidget(frame);main=QVBoxLayout(frame);main.setContentsMargins(20,16,20,18);main.setSpacing(13)
        title=QHBoxLayout(); logo=QLabel();logo.setPixmap(self.windowIcon().pixmap(42,42));title.addWidget(logo)
        name=QLabel("TRAZ DE VOLTA");name.setObjectName("title");title.addWidget(name);mark=QLabel("✦  NECROMANTE");mark.setObjectName("mark");title.addWidget(mark);title.addStretch()
        minimize=QPushButton("—");minimize.clicked.connect(self.showMinimized);close=QPushButton("×");close.clicked.connect(self.close);title.addWidget(minimize);title.addWidget(close);main.addLayout(title)
        self.subtitle=QLabel("Escolha o disco e faça a varredura.");main.addWidget(self.subtitle)
        bar=QHBoxLayout();self.drives=QComboBox();self.drives.addItem("Selecione uma unidade…",None)
        if os.name=="nt":
            from .windows import volumes
            for v in volumes():self.drives.addItem(v,v)
        self.drives.currentIndexChanged.connect(self.choose_drive)
        bar.addWidget(self.drives,2);self.image=QPushButton("Abrir imagem de disco");self.image.clicked.connect(self.choose_image);bar.addWidget(self.image)
        self.start=QPushButton("Fazer varredura");self.start.setObjectName("primary");self.start.clicked.connect(self.start_scan);self.start.setEnabled(False);bar.addWidget(self.start);main.addLayout(bar)
        self.status=QLabel("Somente leitura • FAT16/32, exFAT, NTFS residente e PNG/JPEG • Alpha");self.status.setWordWrap(True);main.addWidget(self.status)
        self.search=QLineEdit();self.search.setPlaceholderText("Filtrar resultados por tipo, nome gerado ou posição");self.search.textChanged.connect(self.filter);main.addWidget(self.search);self.search.hide()
        self.table=QTableWidget(0,5);self.table.setHorizontalHeaderLabels(["Arquivo","Tipo","Tamanho","Posição","Validação"]);self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch);self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows);self.table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection);self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers);self.table.itemSelectionChanged.connect(self.selection);main.addWidget(self.table,1);self.table.hide()
        self.empty=QLabel("✧     ◉     ✧\nNenhuma varredura iniciada");self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter);self.empty.setObjectName("empty");main.addWidget(self.empty,1)
        self.progress=QProgressBar();self.progress.hide();main.addWidget(self.progress)
        actions=QHBoxLayout();self.cancel=QPushButton("Cancelar");self.cancel.clicked.connect(self.stop);self.cancel.hide();actions.addWidget(self.cancel)
        self.more=QPushButton("Varredura profunda");self.more.clicked.connect(self.tools);self.more.hide();actions.addWidget(self.more)
        self.external=QPushButton("Investigar com TSK");self.external.clicked.connect(self.external_scan);self.external.hide();actions.addWidget(self.external)
        self.cg=QPushButton("PhotoRec / TestDisk");self.cg.hide();actions.addWidget(self.cg)
        self.cg_menu=QMenu(self.cg)
        self.cg_photo=self.cg_menu.addAction("PhotoRec — recuperar PNG/JPEG")
        self.cg_test=self.cg_menu.addAction("TestDisk — diagnóstico de partições")
        self.cg_photo.triggered.connect(lambda:self.cg_scan("photorec"))
        self.cg_test.triggered.connect(lambda:self.cg_scan("testdisk"))
        self.cg.setMenu(self.cg_menu);self.cain_fixture=QPushButton("Bancada CAIN (sintetica)");self.cain_fixture.clicked.connect(self.run_cain_fixture);actions.addWidget(self.cain_fixture);actions.addStretch()
        self.save=QPushButton("Recuperar selecionados");self.save.setObjectName("primary");self.save.clicked.connect(self.save_files);self.save.hide();self.save.setEnabled(False);actions.addWidget(self.save);main.addLayout(actions)
        self.setStyleSheet(STYLE)
    def run_cain_fixture(self):
        if self.worker:return
        from .cain_fixture import benchmark
        profile=Path(os.environ.get("LOCALAPPDATA",str(Path.home()))) / "TRAZ-DE-VOLTA" / "synthetic.cain-fixture.sqlite"
        profile.parent.mkdir(parents=True,exist_ok=True)
        r=benchmark(17,'split',profile)
        QMessageBox.information(self,"CAIN - simulacao",f"Fixture gerada em memoria. Baseline: {r['baseline_exact']}; CAIN: {r['status']}. Nenhum disco acessado.")
    def mousePressEvent(self,e):
        if e.button()==Qt.MouseButton.LeftButton and e.position().y()<82:
            if self.windowHandle():self.windowHandle().startSystemMove()
        super().mousePressEvent(e)
    def choose_drive(self):
        v=self.drives.currentData();self.source=(v,True) if v else None;self.selected_image=None;self.start.setEnabled(bool(v) and not self.worker)
        self.reset_results();self.subtitle.setText("Unidade: "+v if v else "Escolha o disco e faça a varredura.")
    def choose_image(self):
        p,_=QFileDialog.getOpenFileName(self,"Escolha uma imagem de disco","","Imagens (*.img *.dd *.raw *.bin);;Todos (*)")
        if p:
            self.drives.setCurrentIndex(0);self.source=(p,False);self.selected_image=p;self.start.setEnabled(True);self.reset_results();self.status.setText("Imagem selecionada: "+Path(p).name);self.subtitle.setText("Imagem: "+Path(p).name)
    def reset_results(self):
        self.rows.clear();self.keys.clear();self.table.setRowCount(0);self.table.hide();self.search.hide();self.save.hide();self.more.hide();self.external.hide();self.cg.hide();self.empty.show();self.progress.hide();self.search.clear();self.scan_failed=False
    def start_scan(self):
        if not self.source or self.worker:return
        if self.source[1] and QMessageBox.question(self,"Leitura experimental","Use somente mídia autorizada e saudável. Discos com falha física devem ser clonados antes. A unidade do sistema está bloqueada. Prosseguir?")!=QMessageBox.StandardButton.Yes:return
        self.reset_results();self.empty.hide();self.table.show();self.search.show();self.progress.show();self.progress.setValue(0);self.status.setText("Varrendo em somente leitura…")
        self.launch(Worker(*self.source))
    def launch(self,w):
        self.scan_failed=False;self.worker=w;self.drives.setEnabled(False);self.image.setEnabled(False);self.start.setEnabled(False);self.save.setEnabled(False);self.cancel.show();self.cancel.setEnabled(True);self.more.setEnabled(False);self.external.setEnabled(False);self.cg.setEnabled(False)
        w.item.connect(self.add);w.progress.connect(self.progress.setValue);w.status.connect(self.status.setText);w.failed.connect(self.error);w.finished.connect(self.done);w.start()
    def error(self,s): self.scan_failed=True;self.status.setText("Interrompido: "+s)
    def stop(self):
        if self.worker:self.worker.stop.set();self.cancel.setEnabled(False)
    def done(self):
        self.worker=None;self.drives.setEnabled(True);self.image.setEnabled(True);self.start.setEnabled(bool(self.source));self.cancel.hide();self.more.setVisible(not self.scan_failed);self.more.setEnabled(not self.scan_failed);self.save.setVisible(bool(self.rows))
        self.external.setVisible(bool(self.source and not self.source[1]))
        self.external.setEnabled(bool(self.source and not self.source[1]))
        self.cg.setVisible(bool(self.source and not self.source[1]));self.cg.setEnabled(bool(self.source and not self.source[1]))
        self.selection()
    def add(self,c):
        key=("PhotoRec",c.sha256) if isinstance(c,cgsecurity.Exported) else (("TSK",c.inode,c.sha256) if isinstance(c,tsk.TSKCandidate) else (c.offset,c.length,c.sha256))
        if key in self.keys:return
        if len(self.rows)>=4000:return
        self.keys.add(key);r=len(self.rows);self.rows.append(c);self.table.insertRow(r)
        position="Exportado" if isinstance(c,cgsecurity.Exported) else (f"inode {c.inode}" if isinstance(c,tsk.TSKCandidate) else f"0x{c.offset:X}")
        name=c.name or (f"TSK_{c.inode}.bin" if isinstance(c,tsk.TSKCandidate) else f"TOM_{c.offset:016x}.{c.kind.lower()}")
        for col,val in enumerate([name,c.kind+" · "+c.engine,f"{c.length:,} bytes",position,c.validation]):
            cell=QTableWidgetItem(val);cell.setToolTip(c.path if isinstance(c,cgsecurity.Exported) and col==0 else val);self.table.setItem(r,col,cell)
        self.table.setRowHidden(r,not any(self.search.text().lower() in self.table.item(r,col).text().lower() for col in range(5)))
    def filter(self,*args):
        s=self.search.text().lower()
        for r in range(self.table.rowCount()):
            self.table.setRowHidden(r,not any(s in self.table.item(r,c).text().lower() for c in range(5)))
        self.selection()
    def selection(self):self.save.setEnabled(not self.worker and not self.scan_failed and any(not self.table.isRowHidden(i.row()) and not isinstance(self.rows[i.row()],cgsecurity.Exported) for i in self.table.selectionModel().selectedRows()))
    def save_files(self):
        if self.worker or not self.source or self.scan_failed:return
        selected=[self.rows[i.row()] for i in self.table.selectionModel().selectedRows() if not self.table.isRowHidden(i.row()) and not isinstance(self.rows[i.row()],cgsecurity.Exported)]
        if not selected:return
        d=QFileDialog.getExistingDirectory(self,"Escolha destino em outro disco físico")
        if not d:return
        if not self.source[1] and QMessageBox.question(self,"Destino","Confirme que esta pasta não está na mídia original que você deseja recuperar.")!=QMessageBox.StandardButton.Yes:return
        self.progress.show();self.progress.setValue(0);self.launch(Worker(*self.source,selected,d))
    def tools(self):
        if self.worker or not self.source or self.scan_failed:return
        self.progress.show();self.progress.setValue(0)
        self.status.setText("Investigando assinaturas PNG/JPEG; resultados anteriores preservados…")
        self.launch(Worker(*self.source,deep=True))
    def external_scan(self):
        if self.worker or not self.source or self.source[1]:return
        if not tsk.available():
            QMessageBox.information(self,"The Sleuth Kit","Instale fls e icat oficiais no PATH. A recuperação nativa continua disponível.")
            return
        self.progress.show();self.progress.setValue(0)
        self.status.setText("Investigando entradas apagadas com The Sleuth Kit…")
        self.launch(Worker(*self.source,external=True))
    def cg_scan(self,engine):
        if self.worker or not self.source or self.source[1]:return
        label="PhotoRec" if engine=="photorec" else "TestDisk"
        if not cgsecurity.available(engine):
            QMessageBox.information(self,label,"Instale os binários oficiais do CGSecurity no PATH. A recuperação nativa continua disponível.")
            return
        d=QFileDialog.getExistingDirectory(self,"Destino em outro disco físico (cópia temporária e relatório)")
        if not d:return
        if QMessageBox.question(self,label,"A análise usa uma cópia temporária da imagem (até 512 MiB). Os resultados são gravados na pasta escolhida. Confirme que ela NÃO está na mídia original a recuperar.")!=QMessageBox.StandardButton.Yes:return
        self.progress.show();self.progress.setValue(0);self.status.setText(label+": preparando cópia isolada…")
        self.launch(Worker(*self.source,destination=d,cg_engine=engine))
    def closeEvent(self,e):
        if self.worker:self.stop();e.ignore();self.status.setText("Cancelando; feche após a operação terminar.")
        else:e.accept()

def main():
    if '--synthetic-cain' in sys.argv:
        from .cain_fixture import main as fixture_main
        return fixture_main(sys.argv[sys.argv.index('--synthetic-cain')+1:])
    app=QApplication(sys.argv);app.setApplicationName("TRAZ DE VOLTA");app.setWindowIcon(QIcon(str(ROOT/"assets/tom.svg")));window=Window();window.show()
    if "--smoke-test" in sys.argv:
        try:
            report=Path(sys.argv[sys.argv.index("--smoke-test")+1]).resolve()
            app.processEvents()
            assert not window.start.isEnabled() and not window.windowIcon().isNull()
            if not window.grab().save(str(report)):raise RuntimeError("Captura falhou")
            window.close();sys.exit(0)
        except Exception:
            window.close();sys.exit(1)
    sys.exit(app.exec())
if __name__=="__main__":main()
