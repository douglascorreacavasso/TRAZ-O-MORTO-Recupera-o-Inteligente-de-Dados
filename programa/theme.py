"""Necromante: deep blue translucent glass, spectral teal, amethyst and aged silver."""
STYLE = """
QWidget {color:#e5eaf7;font: 14px 'Segoe UI';}
QFrame#glass {background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 rgba(9,16,37,210),stop:0.52 rgba(17,31,54,188),stop:1 rgba(28,16,47,205));border:1px solid #71658f;border-radius:22px;}
QLabel#title {font-size:23px;font-weight:700;color:#e7f1ff;}
QLabel#mark {font-size:11px;color:#a898d2;font-weight:600;letter-spacing:2px;}
QLabel#empty {font-size:21px;color:#82dcd2;}
QPushButton,QComboBox,QLineEdit {background:rgba(30,41,72,222);border:1px solid #657397;border-radius:9px;padding:10px;}
QComboBox QAbstractItemView {background:#142239;color:#eaf3ff;selection-background-color:#324e67;}
QPushButton:hover {background:#304766;border-color:#75d6ce;}
QPushButton:disabled {color:#8192aa;background:#1a2438;border-color:#3b465d;}
QPushButton#primary {background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #1a4865,stop:1 #274562);border:1px solid #69d9cb;color:#e4fff9;font-weight:700;}
QPushButton#primary:hover {background:#285d72;}
QPushButton#primary:disabled {background:#1a293d;color:#8298ae;border-color:#526178;}
QTableWidget {background:rgba(10,22,39,226);gridline-color:#2c3852;border:1px solid #485473;border-radius:8px;selection-background-color:#31516a;}
QHeaderView::section {background:#202d49;color:#d9e7fa;padding:8px;border:0;border-bottom:1px solid #62567f;}
QProgressBar {background:#121e31;border:1px solid #4b617f;border-radius:6px;text-align:center;}
QProgressBar::chunk {background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #547fc5,stop:0.7 #64dfc7,stop:1 #b098e6);border-radius:5px;}
QMessageBox,QFileDialog {background:#111c30;}
"""
