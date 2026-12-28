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
class ControllerDiagram(QWidget):
    """Interactive diagram, not a literal hardware/PCB rendering. All hit regions
    use the same logical button names as the mapping list."""
    selected=Signal(str)
    FRONT={"LT":(140,54),"RT":(460,54),"LB":(151,78),"RB":(449,78),
           "L4":(218,70),"R4":(382,70),"L3":(187,139),"R3":(369,217),
           "Up":(230,190),"Down":(230,242),"Left":(204,216),"Right":(256,216),
           "Y":(425,116),"X":(395,146),"B":(455,146),"A":(425,176),
           "Select":(263,123),"Start":(337,123),"Home":(300,97),"Square":(300,170)}
    BACK={"LT":(140,54),"RT":(460,54),"LB":(151,78),"RB":(449,78),
          "L4":(218,70),"R4":(382,70),"PL":(201,196),"PR":(399,196)}
    def __init__(self):
        super().__init__();self.setMinimumSize(0,0);self.setMouseTracking(True)
        self.view="front";self.active="R3";self.hover=None;self.types={};self.hit=[];self.setCursor(Qt.CursorShape.ArrowCursor)
    def set_state(self,view,active,types):
        self.view=view;self.active=active;self.types=types;self.update()
    def transform(self):
        s=min(self.width()/600,self.height()/355)
        return s,(self.width()-600*s)/2,(self.height()-355*s)/2
    def path(self):
        p=QPainterPath();p.moveTo(115,95);p.cubicTo(146,76,190,81,228,88)
        p.cubicTo(250,94,350,94,372,88);p.cubicTo(410,81,454,76,485,95)
        p.cubicTo(515,120,540,191,552,255);p.cubicTo(566,320,514,345,484,309)
        p.lineTo(443,251);p.cubicTo(430,229,410,225,386,229);p.cubicTo(345,237,255,237,214,229)
        p.cubicTo(190,225,170,229,157,251);p.lineTo(116,309)
        p.cubicTo(86,345,34,320,48,255);p.cubicTo(60,191,85,120,115,95);p.closeSubpath();return p
    def shell(self,p):
        body=self.path();p.save();p.translate(0,7);p.setPen(Qt.PenStyle.NoPen);p.setBrush(color("#0b0f12"));p.drawPath(body);p.restore()
        p.setPen(QPen(color("#536370"),1.6));p.setBrush(gradient(0,80,0,330,[(0,"#45515d"),(.27,"#2c3741"),(.68,"#202931"),(1,"#171e26")]))
        p.drawPath(body)
        p.save();p.setClipPath(body)
        p.setPen(QPen(color("#303d46"),1));p.setBrush(gradient(0,150,0,340,[(0,"#27323a"),(1,"#171f28")]))
        for side in (0,1):
            x=0 if side==0 else 600
            if side:p.save();p.translate(x,0);p.scale(-1,1)
            grip=QPainterPath();grip.moveTo(69,150);grip.cubicTo(95,192,143,222,152,273);grip.lineTo(128,339);grip.lineTo(25,354);grip.lineTo(23,210);grip.closeSubpath();p.drawPath(grip)
            p.setPen(QPen(color("#32414b"),.75))
            for yy in range(217,313,6):
                for xx in range(68,126,7):p.drawPoint(QPointF(xx+(yy%2)*2,yy))
            if side:p.restore()
        p.restore()
        p.setPen(QPen(color("#64747f"),1));p.drawPath(body)
    def hitbox(self,name,rect):self.hit.append((name,rect))
    def ring_color(self,name):
        if name==self.active:return ACCENT
        if name==self.hover:return "#9db5bc"
        if self.types.get(name) in (3,4,5,6):return "#438f85"
        return "#4b5965"
    def rounded(self,p,name,rect,text=None):
        ring=self.ring_color(name);p.setPen(QPen(color(ring),2.2 if name==self.active else 1.2))
        p.setBrush(gradient(rect.left(),rect.top(),rect.left(),rect.bottom(),[(0,"#343f4a"),(1,"#151d25")]))
        p.drawRoundedRect(rect,6,6)
        p.setPen(color(ACCENT if name==self.active else TEXT));p.setFont(font(12,True));p.drawText(rect,Qt.AlignmentFlag.AlignCenter,text or name)
        self.hitbox(name,rect.adjusted(-3,-3,3,3))
    def circle(self,p,name,cx,cy,r,t=None,stick=False):
        ring=self.ring_color(name)
        p.setPen(QPen(color("#11171d"),4));p.setBrush(color("#12191f"));p.drawEllipse(QPointF(cx,cy+2),r+3,r+3)
        p.setPen(QPen(color(ring),2.4 if name==self.active else 1.5))
        g=QRadialGradient(cx-5,cy-7,r*1.45);g.setColorAt(0,color("#46545e"));g.setColorAt(1,color("#1b242c"))
        p.setBrush(g);p.drawEllipse(QPointF(cx,cy),r,r)
        if stick:
            p.setPen(QPen(color("#202a31"),2));p.setBrush(color("#2f3b43"));p.drawEllipse(QPointF(cx,cy),r*.78,r*.78)
            p.setPen(QPen(color("#53616a"),.7));p.setBrush(Qt.BrushStyle.NoBrush);p.drawEllipse(QPointF(cx,cy),r*.65,r*.65)
        p.setFont(font(13 if stick else 14,True));p.setPen(color(ACCENT if name==self.active else TEXT));p.drawText(QRectF(cx-r,cy-r,2*r,2*r),Qt.AlignmentFlag.AlignCenter,t or name)
        self.hitbox(name,QRectF(cx-r-3,cy-r-3,2*r+6,2*r+6))
    def paintEvent(self,_):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        s,dx,dy=self.transform();p.translate(dx,dy);p.scale(s,s)
        self.hit=[]
        # Subtle center stage rings — intentionally low contrast.
        p.setBrush(Qt.BrushStyle.NoBrush);p.setPen(QPen(color("#242f38"),1))
        p.drawEllipse(QRectF(88,15,424,335));p.setPen(QPen(color("#222b34"),1,Qt.PenStyle.DashLine));p.drawEllipse(QRectF(42,0,516,354))
        # Trigger surfaces behind main shell.
        for n,x in (("LT",105),("RT",425)):
            self.rounded(p,n,QRectF(x,31,70,35))
        self.shell(p)
        for n,x in (("LB",111),("RB",418)):
            self.rounded(p,n,QRectF(x,66,71,24))
        for n,x in (("L4",190),("R4",362)):
            self.rounded(p,n,QRectF(x,59,48,25))
        if self.view=="front":
            self.circle(p,"L3",187,139,33,stick=True);self.circle(p,"R3",369,217,33,stick=True)
            # D-pad center and four independently assignable directions.
            p.setPen(QPen(color("#11171d"),1.3));p.setBrush(color("#141b22"));p.drawRoundedRect(QRectF(192,178,76,76),13,13)
            for n,rect,t in (("Up",QRectF(218,178,24,29),"▲"),("Down",QRectF(218,225,24,29),"▼"),("Left",QRectF(192,204,28,24),"◀"),("Right",QRectF(240,204,28,24),"▶")):
                self.rounded(p,n,rect,t)
            p.setPen(QPen(color("#3b4851"),1));p.setBrush(color("#252f37"));p.drawRoundedRect(QRectF(219,205,22,22),4,4)
            for n,x,y in (("Y",425,116),("X",395,146),("B",455,146),("A",425,176)):self.circle(p,n,x,y,15)
            self.rounded(p,"Select",QRectF(245,113,36,19),"−")
            self.rounded(p,"Start",QRectF(319,113,36,19),"+")
            self.circle(p,"Home",300,101,10,"⌂");self.circle(p,"Square",300,166,11,"■")
            p.setFont(font(9,True));p.setPen(color("#7b8995"));p.drawText(QRectF(260,191,80,20),Qt.AlignmentFlag.AlignCenter,"9BitDo")
            for i in range(3):
                p.setPen(Qt.PenStyle.NoPen);p.setBrush(color(ACCENT if i==0 else "#43515b"));p.drawRoundedRect(QRectF(286+i*11,214,6,3),1,1)
        else:
            p.setPen(QPen(color("#34434e"),1));p.setBrush(gradient(0,103,0,229,[(0,"#202a32"),(1,"#27323b")]))
            p.drawRoundedRect(QRectF(235,110,130,105),17,17)
            p.setPen(color("#8997a3"));p.setFont(font(13,True));p.drawText(QRectF(235,120,130,20),Qt.AlignmentFlag.AlignCenter,"9BitDo")
            p.setFont(font(9));p.drawText(QRectF(235,144,130,20),Qt.AlignmentFlag.AlignCenter,"ULTIMATE 2 WIRELESS")
            for x,y in ((116,130),(484,130),(171,267),(429,267),(271,199),(329,199)):
                p.setPen(QPen(color("#596671"),1));p.setBrush(color("#19222a"));p.drawEllipse(QPointF(x,y),4,4);p.drawLine(QPointF(x-2,y),QPointF(x+2,y))
            for n,x,ang in (("PL",185,-14),("PR",379,14)):
                p.save();p.translate(x+18,194);p.rotate(ang)
                self.rounded(p,n,QRectF(-20,-46,40,92),n)
                p.restore()
                # replace transformed hitbox with stage-space area.
                self.hit[-1]=(n,QRectF(x-10,141,57,110))
        p.end()
    def name_at(self,pos):
        s,dx,dy=self.transform()
        if s<=0:return None
        q=QPointF((pos.x()-dx)/s,(pos.y()-dy)/s)
        for name,r in reversed(self.hit):
            if r.contains(q):return name
        return None
    def mouseMoveEvent(self,e):
        n=self.name_at(e.position());self.setCursor(Qt.CursorShape.PointingHandCursor if n else Qt.CursorShape.ArrowCursor)
        if n!=self.hover:self.hover=n;self.update();self.setToolTip(n or "")
    def leaveEvent(self,_):self.hover=None;self.update()
    def mousePressEvent(self,e):
        n=self.name_at(e.position())
        if n and e.button()==Qt.MouseButton.LeftButton:self.selected.emit(n)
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
