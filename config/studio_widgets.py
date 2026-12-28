"""Native Qt drawing and theme for the 9BitDo configuration studio."""
from PySide6.QtCore import Qt,QRectF,QPointF,Signal
from PySide6.QtGui import QColor,QPainter,QPainterPath,QLinearGradient,QRadialGradient,QPen,QFont
from PySide6.QtWidgets import QWidget,QPushButton,QLabel,QFrame,QVBoxLayout,QHBoxLayout,QStyledItemDelegate,QStyle,QComboBox,QSpinBox,QCheckBox,QStyleOptionButton,QStyleOptionSpinBox

BG="#101318"; PANEL="#191e25"; INSET="#11161c"; LINE="#2c3641"; TEXT="#e9eef3"; MUTED="#91a0b1"; ACCENT="#61daca"; ACCENT_DIM="#173e3e"; GREEN="#83e4ae"
STYLE=f"""
QWidget {{background:{BG};color:{TEXT};font-family:'Segoe UI','Yu Gothic UI','Noto Sans CJK JP';font-size:12px;}}
QMainWindow,QDialog {{background:{BG};}}
QFrame#card {{background:{PANEL};border:1px solid {LINE};border-radius:12px;}}
QFrame#inset {{background:{INSET};border:1px solid {LINE};border-radius:8px;}}
QFrame#header {{background:#14191f;border-bottom:1px solid {LINE};}}
QFrame#footer {{background:#14191f;border-top:1px solid {LINE};}}
QLabel {{background:transparent;}}
QLabel#title {{font-size:22px;font-weight:700;}}
QLabel#overline {{font-size:10px;color:{MUTED};font-weight:700;letter-spacing:1px;}}
QLabel#subtitle {{font-size:11px;color:{MUTED};}}
QLabel#section {{font-size:15px;font-weight:650;}}
QLabel#big {{font-size:31px;font-weight:700;color:{ACCENT};}}
QLabel#badge {{background:{ACCENT_DIM};border:1px solid #2e625d;border-radius:6px;padding:4px 8px;color:{ACCENT};font-size:10px;font-weight:650;}}
QLabel#offline {{background:#232930;border:1px solid #36414d;border-radius:6px;padding:5px 9px;color:#b4c0cc;font-size:10px;}}
QPushButton {{background:#242c35;border:1px solid #384653;border-radius:7px;padding:8px 13px;color:{TEXT};font-weight:600;}}
QPushButton:hover {{background:#34434e;border-color:#56717a;}}
QPushButton:pressed {{background:#1a242c;}}
QPushButton:disabled {{background:#1c2229;color:#5d6874;border-color:#28313a;}}
QPushButton#primary {{background:{ACCENT};border:1px solid {ACCENT};color:#102926;font-weight:700;}}
QPushButton#primary:hover {{background:#94e8dd;}}
QPushButton#ghost {{background:transparent;border:1px solid transparent;color:{MUTED};}}
QPushButton#ghost:hover {{background:#28333d;color:{TEXT};}}
QPushButton#segment {{padding:6px 12px;background:#1c242c;border-color:#303c48;color:{MUTED};}}
QPushButton#segment:checked {{background:{ACCENT_DIM};color:{ACCENT};border-color:#43867d;}}
QPushButton#segment:hover {{border-color:#64b2a8;}}
QPushButton#mode {{padding:4px 3px;background:#242c35;border-color:#384653;color:{TEXT};font-size:11px;}}
QPushButton#mode:checked {{background:{ACCENT_DIM};color:{ACCENT};border-color:#43867d;}}
QPushButton#mode:hover {{border-color:#64b2a8;}}
QPushButton#mode:disabled {{background:#1c2229;color:#5d6874;border-color:#28313a;}}
QComboBox,QLineEdit,QSpinBox {{background:{INSET};border:1px solid #34424f;border-radius:7px;padding:7px 10px;min-height:19px;color:{TEXT};selection-background-color:#3e8c83;}}
QComboBox:hover,QLineEdit:focus,QSpinBox:focus {{border:1px solid {ACCENT};}}
QComboBox::drop-down {{subcontrol-origin:padding;subcontrol-position:top right;width:25px;border:0;}}
QComboBox::down-arrow {{image:none;}}
QWidget#formContent {{background:transparent;}}
QComboBox QAbstractItemView {{background:#252f39;selection-background-color:#27635e;color:{TEXT};border:1px solid #40515e;}}
QCheckBox {{background:transparent;spacing:7px;}}
QCheckBox::indicator {{width:15px;height:15px;border:1px solid #52606b;border-radius:3px;background:{INSET};}}
QCheckBox::indicator:checked {{background:{ACCENT};border-color:{ACCENT};image:none;}}
QCheckBox:disabled {{color:#677582;}}
QListWidget {{background:{INSET};border:1px solid {LINE};border-radius:8px;outline:0;padding:5px;}}
QListWidget::item {{border-radius:5px;}}
QListWidget::item:selected {{background:{ACCENT_DIM};color:{TEXT};}}
QScrollArea {{border:0;background:transparent;}}
QScrollArea > QWidget > QWidget {{background:transparent;}}
QScrollBar:vertical {{background:#151a20;width:8px;margin:1px;}}
QScrollBar::handle:vertical {{background:#45535e;min-height:30px;border-radius:3px;}}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {{height:0;}}
QProgressBar {{background:{INSET};border:1px solid {LINE};border-radius:5px;min-height:16px;text-align:center;}}
QProgressBar::chunk {{background:{ACCENT};border-radius:4px;}}
QToolTip {{color:{TEXT};background:#28333c;border:1px solid #55706c;padding:6px;}}
"""
def label(text,name=None,wrap=False):
    x=QLabel(text)
    if name:x.setObjectName(name)
    x.setWordWrap(wrap)
    return x
def button(text,fn=None,name=None,check=False):
    x=QPushButton(text)
    if name:x.setObjectName(name)
    if check:x.setCheckable(True)
    if fn:x.clicked.connect(fn)
    x.setCursor(Qt.CursorShape.PointingHandCursor);x.setMinimumHeight(34)
    return x
def card(name="card",margin=15,space=10):
    x=QFrame();x.setObjectName(name);l=QVBoxLayout(x);l.setContentsMargins(margin,margin,margin,margin);l.setSpacing(space)
    return x,l
def row(space=6):
    l=QHBoxLayout();l.setSpacing(space);return l
class Combo(QComboBox):
    def __init__(self,*args):
        super().__init__(*args);self.setMinimumHeight(34)
    def paintEvent(self,event):
        super().paintEvent(event)
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing);p.setPen(QPen(QColor(MUTED),1.6))
        x=self.width()-14;y=self.height()/2
        p.drawLine(QPointF(x-4,y-2),QPointF(x,y+2));p.drawLine(QPointF(x,y+2),QPointF(x+4,y-2))
        p.end()
class Spin(QSpinBox):
    def __init__(self,*args):
        super().__init__(*args);self.setMinimumHeight(34)
    def paintEvent(self,e):
        super().paintEvent(e)
        opt=QStyleOptionSpinBox();self.initStyleOption(opt)
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing);p.setPen(QPen(QColor(MUTED),1.4))
        for part,sgn in ((QStyle.SubControl.SC_SpinBoxUp,-1),(QStyle.SubControl.SC_SpinBoxDown,1)):
            r=self.style().subControlRect(QStyle.ComplexControl.CC_SpinBox,opt,part,self);x=r.center().x();y=r.center().y()
            p.drawLine(QPointF(x-3,y-sgn),QPointF(x,y+2*sgn));p.drawLine(QPointF(x,y+2*sgn),QPointF(x+3,y-sgn))
        p.end()
class Check(QCheckBox):
    def paintEvent(self,event):
        super().paintEvent(event)
        if not self.isChecked():return
        opt=QStyleOptionButton();self.initStyleOption(opt);r=self.style().subElementRect(QStyle.SubElement.SE_CheckBoxIndicator,opt,self)
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing);p.setPen(QPen(QColor("#142e2b"),2.0,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap,Qt.PenJoinStyle.RoundJoin))
        x=r.center().x();y=r.center().y();p.drawLine(QPointF(x-4,y),QPointF(x-1,y+3));p.drawLine(QPointF(x-1,y+3),QPointF(x+4,y-4));p.end()
def color(s):return QColor(s)
def gradient(x1,y1,x2,y2,stops):
    g=QLinearGradient(x1,y1,x2,y2)
    for i,c in stops:g.setColorAt(i,color(c))
    return g
def font(size=11,bold=False):
    f=QFont();f.setPixelSize(size);f.setBold(bold);return f
class MappingDelegate(QStyledItemDelegate):
    def paint(self,p,option,index):
        p.save();p.setRenderHint(QPainter.RenderHint.Antialiasing);r=QRectF(option.rect).adjusted(1,1,-1,-1)
        selected=bool(option.state&QStyle.StateFlag.State_Selected)
        if selected or option.state&QStyle.StateFlag.State_MouseOver:
            p.setPen(QPen(color("#458276" if selected else "#303d49"),1));p.setBrush(color(ACCENT_DIM if selected else "#24313b"));p.drawRoundedRect(r,7,7)
        name,desc,kind=index.data(Qt.ItemDataRole.UserRole)
        badge=QRectF(r.left()+7,r.top()+7,39,r.height()-14)
        p.setPen(QPen(color("#3d655f" if selected else "#35424e"),1));p.setBrush(color("#1c3334" if selected else "#222d37"));p.drawRoundedRect(badge,5,5)
        p.setFont(font(11,True));p.setPen(color(ACCENT if selected else "#d7e2eb"));p.drawText(badge,Qt.AlignmentFlag.AlignCenter,name)
        p.setFont(font(12,kind in (3,4,5,6)));p.setPen(color(TEXT if kind in (3,4,5,6) else MUTED));available=int(r.width()-61)
        dx=p.fontMetrics().elidedText(desc,Qt.TextElideMode.ElideRight,max(10,available))
        p.drawText(QRectF(r.left()+54,r.top(),available,r.height()),Qt.AlignmentFlag.AlignVCenter,dx);p.restore()
    def sizeHint(self,option,index):
        from PySide6.QtCore import QSize
        return QSize(164,35)
