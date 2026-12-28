"""Original scalable illustration of Ultimate 2 Wireless, referenced against
the product photographs and physical-control layout in the official manual.
No product photo or vendor artwork is bundled. Rear/top views are viewed
from behind: the physical right side appears at image left.
"""
from PySide6.QtCore import Qt,QRectF,QPointF,Signal
from PySide6.QtGui import (QColor,QPainter,QPainterPath,QLinearGradient,QRadialGradient,QPen,QFont)
from PySide6.QtWidgets import QWidget
from studio_widgets import ACCENT,TEXT,MUTED,color,gradient,font

def rad(cx,cy,r,stops,focal=None):
    g=QRadialGradient(cx,cy,r)
    if focal:g.setFocalPoint(QPointF(*focal))
    for pos,c in stops:g.setColorAt(pos,c if isinstance(c,QColor) else QColor(c))
    return g

def alpha(c,a):
    q=QColor(c);q.setAlpha(a);return q

def path_points(points):
    p=QPainterPath();p.moveTo(*points[0])
    for x,y in points[1:]:p.lineTo(x,y)
    p.closeSubpath();return p

class ControllerDiagram(QWidget):
    selected=Signal(str)
    W=600;H=390
    FRONT={"LB","RB","L3","R3","Up","Down","Left","Right","A","B","X","Y","Select","Start","Home","Square"}
    BACK={"PR","PL","RT","LT","RB","LB","R4","L4"}
    TOP={"RT","LT","RB","LB","R4","L4"}
    def __init__(self):
        super().__init__();self.setMinimumSize(0,0);self.setMouseTracking(True)
        self.view="front";self.active="R3";self.hover=None;self.types={};self.hit=[]
    def set_state(self,view,active,types):
        self.view=view;self.active=active;self.types=types;self.hover=None;self.update()
    def transform(self):
        s=min(self.width()/self.W,self.height()/self.H)
        return s,(self.width()-self.W*s)/2,(self.height()-self.H*s)/2
    def outline(self):
        # The real shell is tall, with a wide level top and tapered inward grips
        # meeting a deep, nearly horizontal U-shaped bottom cutout.
        p=QPainterPath();p.moveTo(129,56)
        p.cubicTo(160,40,218,43,300,43);p.cubicTo(382,43,440,40,471,56)
        p.cubicTo(501,67,518,96,532,142)
        p.cubicTo(548,197,557,275,538,320)
        p.cubicTo(528,345,512,357,491,363)
        p.cubicTo(472,359,459,329,443,302)
        p.cubicTo(426,273,416,259,396,254)
        p.cubicTo(372,248,228,248,204,254)
        p.cubicTo(184,259,174,273,157,302)
        p.cubicTo(141,329,128,359,109,363)
        p.cubicTo(88,357,72,345,62,320)
        p.cubicTo(43,275,52,197,68,142)
        p.cubicTo(82,96,99,67,129,56);p.closeSubpath();return p
    def hitbox(self,name,r):self.hit.append((name,r))
    def hitpath(self,name,path):
        # Store generous rectangular extents for keyboard/UI tests, but use
        # exact path containment for irregular paddles to avoid nearby false hits.
        self.hit.append((name,path.boundingRect()))
        self.hit_shapes[name]=path
    def highlight(self,p,name,r,shape="ellipse",path=None):
        active=name==self.active;hover=name==self.hover;custom=self.types.get(name) in (3,4,5,6)
        if not(active or hover or custom):return
        c=QColor(ACCENT if active or custom else "#b3c7ca")
        c.setAlpha(255 if active or hover else 130)
        p.setBrush(Qt.BrushStyle.NoBrush)
        if active:
            p.setPen(QPen(alpha(ACCENT,65),8))
            if path:p.drawPath(path)
            elif shape=="ellipse":p.drawEllipse(r.adjusted(-3,-3,3,3))
            else:p.drawRoundedRect(r.adjusted(-3,-3,3,3),9,9)
        p.setPen(QPen(c,2.6 if active else 1.2))
        if path:p.drawPath(path)
        elif shape=="ellipse":p.drawEllipse(r.adjusted(-3,-3,3,3))
        else:p.drawRoundedRect(r.adjusted(-2,-2,2,2),7,7)
    def shell(self,p,back=False):
        body=self.outline()
        # Ground shading follows the silhouette, not a floating rounded rectangle.
        for offset,w,a in ((9,15,35),(6,9,65),(3,4,115)):
            p.save();p.translate(0,offset);p.setPen(QPen(alpha("#030507",a),w));p.setBrush(alpha("#06080a",a));p.drawPath(body);p.restore()
        p.setPen(QPen(color("#4c555b"),1.4));p.setBrush(gradient(0,40,0,365,[(0,"#383b3e"),(.18,"#303336"),(.44,"#222527"),(.8,"#191c1f"),(1,"#0c0e10")]))
        p.drawPath(body)
        p.save();p.setClipPath(body);p.setPen(Qt.PenStyle.NoPen)
        # Broad softbox reflections and dark taper. Multiple clipped gradients
        # give the modeled plastic volume while remaining native vector art.
        p.setBrush(rad(300,56,315,[(0,alpha("#bec5c8",33)),(.45,alpha("#788084",21)),(1,alpha("#788084",0))]));p.drawRect(QRectF(35,40,530,325))
        for x in (115,485):
            p.setBrush(rad(x,222,132,[(0,alpha("#a3a9ad",40 if back else 30)),(.55,alpha("#737c81",12)),(1,alpha("#737c81",0))],(x-8,200)))
            p.drawRect(QRectF(x-119,82,238,280))
            p.setBrush(rad(x,355,120,[(0,alpha("#000000",172)),(.5,alpha("#000000",64)),(1,alpha("#000000",0))]));p.drawRect(QRectF(x-125,241,250,128))
        # Fine molded grip on the rear, barely visible on the front.
        for mirror in (False,True):
            if mirror:p.save();p.translate(600,0);p.scale(-1,1)
            grip=QPainterPath();grip.moveTo(80,130);grip.cubicTo(140,160,161,224,160,271);grip.cubicTo(143,307,122,348,109,363);grip.lineTo(34,343);grip.lineTo(31,170);grip.closeSubpath()
            p.setBrush(gradient(45,170,170,300,[(0,alpha("#000000",20)),(.48,alpha("#111416",20)),(1,alpha("#000000",105))]));p.setPen(Qt.PenStyle.NoPen);p.drawPath(grip)
            p.save();p.setClipPath(grip,Qt.ClipOperation.IntersectClip)
            p.setPen(QPen(alpha("#92999b",25 if back else 12),.8))
            for yy in range(151,350,4):
                for xx in range(63,158,5):p.drawPoint(QPointF(xx+(yy%8)*.3,yy))
            p.restore()
            if back:
                p.setPen(QPen(alpha("#090b0c",175),1.6));p.setBrush(Qt.BrushStyle.NoBrush)
                seam=QPainterPath();seam.moveTo(133,105);seam.cubicTo(148,162,146,220,128,296);seam.cubicTo(119,327,118,348,109,362);p.drawPath(seam)
            if mirror:p.restore()
        p.restore()
        p.setPen(QPen(alpha("#b1b9bb",60),1));p.setBrush(Qt.BrushStyle.NoBrush);p.drawPath(body)
    def cap(self,p,name,r,txt=None,letter=None):
        # Convex convex cap with subtly raised edge and color-printed legend.
        p.setPen(QPen(color("#090b0d"),2.5));p.setBrush(color("#0b0e10"));p.drawEllipse(r.adjusted(-2,-1,2,4))
        p.setPen(QPen(color("#575c60"),.8));p.setBrush(rad(r.center().x()-3,r.center().y()-5,r.width()*.65,[(0,"#515558"),(.42,"#333638"),(1,"#121517")]))
        p.drawEllipse(r)
        p.setPen(QPen(alpha("#dbe0e2",49),1.2));p.setBrush(Qt.BrushStyle.NoBrush);p.drawArc(r.adjusted(2,2,-2,-2),35*16,110*16)
        if name or txt:
            p.setFont(font(16 if r.width()>=30 else 13,True));p.setPen(color(letter or "#b5babd"));p.drawText(r,Qt.AlignmentFlag.AlignCenter,txt or name)
        if name:self.hitbox(name,r.adjusted(-2,-2,2,2));self.highlight(p,name,r)
    def ring_stick(self,p,name,x,y):
        r=42;outer=QRectF(x-r,y-r,r*2,r*2)
        p.setPen(Qt.PenStyle.NoPen);p.setBrush(rad(x,y+6,51,[(0,alpha("#000000",185)),(.76,alpha("#000000",135)),(1,alpha("#000000",0))]));p.drawEllipse(QPointF(x,y+6),50,50)
        p.setPen(QPen(color("#101416"),3));p.setBrush(rad(x-7,y-8,48,[(0,"#3a4144"),(.7,"#1f2528"),(1,"#0a0d0e")]))
        p.drawEllipse(outer)
        # Original RGB Fire Ring look: cyan inner core and a soft blue outer halo.
        for radius,w,a,c in ((35,12,38,"#1ea6e9"),(34,7,105,"#24c6fa"),(33,5,255,"#60e8ff"),(33,1.5,255,"#c0ffff")):
            p.setBrush(Qt.BrushStyle.NoBrush);p.setPen(QPen(alpha(c,a),w));p.drawEllipse(QPointF(x,y),radius,radius)
        p.setPen(QPen(color("#07090a"),2));p.setBrush(rad(x-9,y-10,39,[(0,"#3c4246"),(.55,"#24292b"),(1,"#111517")]));p.drawEllipse(QPointF(x,y-1),29,29)
        p.setPen(QPen(color("#4a5053"),1.5));p.setBrush(rad(x-6,y-9,29,[(0,"#363a3d"),(1,"#1c1f21")]));p.drawEllipse(QPointF(x,y-1),23,23)
        # Knurled cap rim — discrete tiny marks rather than flat clip art.
        import math
        p.setPen(QPen(alpha("#778186",105),1))
        for k in range(36):
            a=k*math.tau/36;cs=math.cos(a);sn=math.sin(a)
            p.drawLine(QPointF(x+25*cs,y-1+25*sn),QPointF(x+27*cs,y-1+27*sn))
        p.setFont(font(11,True));p.setPen(color("#d8e1e2" if name==self.active else "#828a8c"));p.drawText(QRectF(x-20,y-12,40,24),Qt.AlignmentFlag.AlignCenter,name)
        self.hitbox(name,outer);self.highlight(p,name,outer)
    def shoulder_front(self,p):
        for name,x in (("LB",102),("RB",390)):
            r=QRectF(x,27,108,35);p.setPen(QPen(color("#40474a"),1.4));p.setBrush(gradient(0,25,0,65,[(0,"#414446"),(.38,"#242729"),(1,"#0e1113")]))
            p.drawRoundedRect(r,18,18)
            self.hitbox(name,r.adjusted(1,3,-1,-9))
    def dpad(self,p,x,y):
        p.setPen(Qt.PenStyle.NoPen);p.setBrush(rad(x,y,49,[(0,"#0d1012"),(.85,"#191e20"),(1,alpha("#080b0c",0))]));p.drawEllipse(QPointF(x,y),48,48)
        outer=QPainterPath();outer.addRoundedRect(QRectF(x-16,y-43,32,86),6,6);horizontal=QPainterPath();horizontal.addRoundedRect(QRectF(x-43,y-16,86,32),6,6);outer=outer.united(horizontal)
        p.setPen(QPen(color("#080a0b"),3.5));p.setBrush(gradient(x-42,y-43,x+43,y+43,[(0,"#4c5052"),(.46,"#323638"),(1,"#111517")]));p.drawPath(outer)
        for name,r,sym in (("Up",QRectF(x-13,y-39,26,27),"▲"),("Down",QRectF(x-13,y+12,26,27),"▼"),("Left",QRectF(x-39,y-13,27,26),"◀"),("Right",QRectF(x+12,y-13,27,26),"▶")):
            p.setPen(QPen(color("#141719"),1));p.setBrush(gradient(r.left(),r.top(),r.right(),r.bottom(),[(0,"#383d40"),(1,"#24292b")]));p.drawRoundedRect(r,3,3)
            p.setPen(color("#858c90"));p.setFont(font(14));p.drawText(r,Qt.AlignmentFlag.AlignCenter,sym);self.hitbox(name,r.adjusted(-1,-1,1,1));self.highlight(p,name,r,"rect")
        p.setPen(QPen(color("#1b1e20"),1));p.setBrush(rad(x-4,y-5,17,[(0,"#63696b"),(1,"#24282b")]));p.drawEllipse(QPointF(x,y),11,11)
    def front_view(self,p):
        self.shoulder_front(p);self.shell(p)
        self.ring_stick(p,"L3",161,117);self.ring_stick(p,"R3",365,194)
        self.dpad(p,234,194)
        for n,x,y,c in (("Y",435,78,"#e6d24a"),("X",401,112,"#5ed9f6"),("B",469,112,"#ef6a72"),("A",435,146,"#8be45c")):
            self.cap(p,n,QRectF(x-16,y-16,32,32),letter=c)
        # Correct central layout from the manual: square left of Star; separate
        # Profile button and LEDs are not mapped by the current firmware.
        self.cap(p,"Select",QRectF(228,64,24,24),"−");self.cap(p,"Start",QRectF(348,64,24,24),"+")
        home=QRectF(286,61,28,28)
        p.setPen(QPen(alpha("#ffffff",35),7));p.setBrush(Qt.BrushStyle.NoBrush);p.drawEllipse(home.adjusted(-2,-2,2,2))
        self.cap(p,"Home",home,"⌂");p.setPen(QPen(color("#d5e0e0"),1.8));p.setBrush(Qt.BrushStyle.NoBrush);p.drawEllipse(home.adjusted(-2,-2,2,2))
        self.cap(p,"Square",QRectF(266,105,21,21),"■")
        self.cap(p,None,QRectF(313,105,21,21),"★")
        p.setPen(QPen(color("#4b5154"),1));p.setBrush(gradient(0,142,0,157,[(0,"#34383a"),(1,"#1b1e20")]));p.drawRoundedRect(QRectF(287,143,26,12),6,6)
        p.setPen(Qt.PenStyle.NoPen)
        for yy in (180,193,206):p.setBrush(color("#9bd7d1" if yy==180 else "#5c6568"));p.drawEllipse(QPointF(300,yy),2.6,2.6)
    def hardware_button(self,p,name,r,rad_=10,txt=None):
        p.setPen(QPen(color("#080a0b"),2));p.setBrush(color("#111517"));p.drawRoundedRect(r.adjusted(-2,0,2,3),rad_,rad_)
        p.setPen(QPen(color("#555c60"),1));p.setBrush(gradient(r.left(),r.top(),r.left(),r.bottom(),[(0,"#44494b"),(.43,"#2e3335"),(1,"#15191b")]))
        p.drawRoundedRect(r,rad_,rad_)
        p.setPen(QPen(alpha("#bac3c6",50),1));p.drawLine(QPointF(r.left()+rad_,r.top()+3),QPointF(r.right()-rad_,r.top()+3))
        p.setPen(color("#c8ced0"));p.setFont(font(12,True));p.drawText(r,Qt.AlignmentFlag.AlignCenter,txt or name)
        self.hitbox(name,r);self.highlight(p,name,r,"rect")
    def back_view(self,p):
        # The left side of this rear view is the controller's physical RIGHT.
        self.shell(p,True)
        for n,x in (("RB",106),("LB",400)):
            self.hardware_button(p,n,QRectF(x,33,94,30),13)
        for n,x in (("RT",105),("LT",401)):
            self.hardware_button(p,n,QRectF(x,60,94,46),16)
        for n,x in (("R4",205),("L4",350)):
            self.hardware_button(p,n,QRectF(x,43,45,23),7)
        # Trigger mode switches (non-mappable physical switches).
        for x in (220,380):
            p.setPen(QPen(color("#4f5558"),.8));p.setBrush(color("#181c1e"));p.drawRoundedRect(QRectF(x-17,115,34,13),6,6)
            p.setBrush(rad(x-5,118,9,[(0,"#666c6e"),(1,"#202426")]));p.drawEllipse(QPointF(x-7 if x<300 else x+7,121.5),5,5)
        # Paddles are compact asymmetric kidney shapes; mirror the actual sides.
        left=QPainterPath();left.moveTo(214,177);left.cubicTo(195,176,184,190,180,208);left.cubicTo(174,229,178,247,187,254)
        left.cubicTo(197,260,206,237,214,224);left.cubicTo(219,216,229,217,230,204);left.cubicTo(233,189,229,179,214,177);left.closeSubpath()
        from PySide6.QtGui import QTransform
        tr=QTransform();tr.translate(600,0);tr.scale(-1,1)
        for n,shape in (("PR",left),("PL",tr.map(left))):
            r=shape.boundingRect();p.save();p.translate(0,3);p.setPen(QPen(color("#080a0b"),3));p.setBrush(color("#0b0e10"));p.drawPath(shape);p.restore()
            p.setPen(QPen(color("#4b5255"),1.3));p.setBrush(gradient(r.left(),r.top(),r.right(),r.bottom(),[(0,"#383d3f"),(.4,"#282d2e"),(1,"#0f1315")]))
            p.drawPath(shape);p.setPen(color("#bec6c7"));p.setFont(font(14,True));p.drawText(r,Qt.AlignmentFlag.AlignCenter,n)
            self.hitpath(n,shape);self.highlight(p,n,r,path=shape)
        # Minimal non-interactive model plate and central mode/charging contacts.
        p.setPen(QPen(color("#464d50"),1));p.setBrush(color("#212628"));p.drawRoundedRect(QRectF(247,145,106,51),4,4)
        p.setFont(font(10,True));p.setPen(color("#8d9598"));p.drawText(QRectF(249,151,102,16),Qt.AlignmentFlag.AlignCenter,"ULTIMATE 2")
        p.setFont(font(8));p.drawText(QRectF(249,167,102,14),Qt.AlignmentFlag.AlignCenter,"WIRELESS CONTROLLER")
        p.setBrush(color("#111416"));p.setPen(QPen(color("#53595b"),.8));p.drawRoundedRect(QRectF(287,207,27,12),6,6)
        p.setBrush(color("#464c4e"));p.drawEllipse(QPointF(296,213),4,4)
        for x in (282,300,318):
            p.setPen(QPen(color("#786943"),.9));p.setBrush(rad(x-2,237,7,[(0,"#e0c488"),(1,"#6e5732")]));p.drawEllipse(QPointF(x,240),4.5,4.5)
        p.setPen(QPen(color("#07090a"),1));p.setBrush(color("#0b0e10"));p.drawRoundedRect(QRectF(286,46,28,8),3,3)
    def top_view(self,p):
        # Upper edge as seen from the back, like the actual USB/shoulder photo.
        # Sticks protrude from the front face behind the shoulder block.
        for x in (167,433):
            p.setPen(QPen(color("#171a1c"),1.5));p.setBrush(gradient(0,81,0,137,[(0,"#3e4446"),(1,"#141719")]))
            p.drawRoundedRect(QRectF(x-9,85,18,51),4,4)
            p.setPen(QPen(color("#111416"),1.6));p.setBrush(gradient(0,67,0,91,[(0,"#4b5053"),(1,"#171b1d")]))
            p.drawRoundedRect(QRectF(x-39,69,78,20),8,8)
        pth=QPainterPath();pth.moveTo(89,111);pth.cubicTo(124,100,184,110,216,112);pth.cubicTo(260,118,340,118,384,112);pth.cubicTo(416,110,476,100,511,111)
        pth.cubicTo(547,134,558,184,544,220);pth.cubicTo(532,255,502,285,468,286);pth.cubicTo(441,283,428,258,409,236);pth.lineTo(191,236)
        pth.cubicTo(172,258,159,283,132,286);pth.cubicTo(98,285,68,255,56,220);pth.cubicTo(42,184,53,134,89,111);pth.closeSubpath()
        p.setPen(QPen(color("#484f52"),1.5));p.setBrush(gradient(0,110,0,288,[(0,"#484c4e"),(.3,"#2d3234"),(.75,"#191d1f"),(1,"#0e1113")]));p.drawPath(pth)
        for n,x in (("RB",104),("LB",397)):
            self.hardware_button(p,n,QRectF(x,122,99,37),12)
        for n,x in (("RT",103),("LT",398)):
            self.hardware_button(p,n,QRectF(x,164,100,61),15)
        for n,x in (("R4",209),("L4",347)):
            self.hardware_button(p,n,QRectF(x,149,44,36),9)
        p.setPen(QPen(color("#4e5457"),1));p.setBrush(color("#0a0d0e"));p.drawRoundedRect(QRectF(282,148,36,13),5,5)
        p.setPen(QPen(color("#8f969a"),1));p.drawRoundedRect(QRectF(288,152,24,5),2,2)
        p.setPen(QPen(color("#41484b"),1));p.setBrush(color("#181c1f"));p.drawEllipse(QPointF(333,155),6,6)
        p.setBrush(color("#83c1c5"));p.setPen(Qt.PenStyle.NoPen);p.drawEllipse(QPointF(269,155),2.4,2.4)
        p.setFont(font(10,True));p.setPen(color("#778186"));p.drawText(QRectF(250,183,100,16),Qt.AlignmentFlag.AlignCenter,"USB-C")
    def paintEvent(self,_):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        s,dx,dy=self.transform();p.translate(dx,dy);p.scale(s,s);self.hit=[];self.hit_shapes={}
        # Neutral stage halo, not a product photo background.
        p.setPen(Qt.PenStyle.NoPen);p.setBrush(rad(300,192,292,[(0,alpha("#52626b",22)),(.7,alpha("#52626b",8)),(1,alpha("#52626b",0))]))
        p.drawEllipse(QRectF(8,0,584,390))
        if self.view=="front":self.front_view(p)
        elif self.view=="back":self.back_view(p)
        else:self.top_view(p)
        p.end()
    def name_at(self,pos):
        s,dx,dy=self.transform()
        if s<=0:return None
        q=QPointF((pos.x()-dx)/s,(pos.y()-dy)/s)
        for n,r in reversed(self.hit):
            if r.contains(q) and (n not in self.hit_shapes or self.hit_shapes[n].contains(q)):return n
        return None
    def mouseMoveEvent(self,e):
        n=self.name_at(e.position());self.setCursor(Qt.CursorShape.PointingHandCursor if n else Qt.CursorShape.ArrowCursor)
        if n!=self.hover:self.hover=n;self.update();self.setToolTip(n or "")
    def leaveEvent(self,_):self.hover=None;self.update()
    def mousePressEvent(self,e):
        n=self.name_at(e.position())
        if n and e.button()==Qt.MouseButton.LeftButton:self.selected.emit(n)
