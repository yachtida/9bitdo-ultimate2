"""9BitDo Studio — offline-first native Qt configuration application.
Profile codec and guarded device transport are unchanged. Never flashes firmware."""
import argparse,ctypes as C,json,os,sys,time
from pathlib import Path
from PySide6.QtCore import Qt,QTimer,QSize,QThread,QEventLoop,QEvent,QPoint
from PySide6.QtGui import QFont,QKeySequence
from PySide6.QtWidgets import (QApplication,QMainWindow,QDialog,QWidget,QFrame,QVBoxLayout,QHBoxLayout,QGridLayout,
    QScrollArea,QListWidget,QListWidgetItem,QComboBox,QLineEdit,QSpinBox,QCheckBox,QLabel,QMessageBox,
    QFileDialog,QButtonGroup,QProgressBar,QSizePolicy,QProgressDialog)
from profile import *
from studio_widgets import *
from controller_art import ControllerDiagram
from binding_modes import MODES,MODE_LABELS,project,compile_mode,output_name,mode_summary

KIND_LABELS=("通常レイヤーを継承","無効","ゲームパッド","キーボード","レイヤー PL","レイヤー PR","入力シーケンス")
NAMES={"Select":"ビュー","Start":"メニュー","Square":"本体登録 ■","Home":"電源 / ホーム"}
OP_LABELS=("Pad 押下","Pad 解放","キー押下","キー解放","修飾キー押下","修飾キー解放","待機")
def describe(b):
    k=b["kind"]
    summary=mode_summary(b)
    if summary is not None:return summary
    if k==2:return " → ".join(BUTTONS[c] for c in b["codes"])
    if k==3:return " + ".join([n.replace("LCtrl","Ctrl").replace("LShift","Shift").replace("LAlt","Alt") for i,n in enumerate(MOD_NAMES) if b["mods"]&(1<<i)]+[KEY_NAMES.get(c,str(c)) for c in b["codes"]])
    if k==SEQ:return "  ".join(format_sequence(b["codes"]))
    return ("継承","無効","","","PL レイヤー","PR レイヤー","")[k]
def divider():
    q=QFrame();q.setFixedHeight(1);q.setStyleSheet(f"background:{LINE};");return q
def select_combo(entries):
    c=Combo()
    for text,value in entries:c.addItem(text,value)
    return c
def find_combo_data(combo,value):
    return next((i for i in range(combo.count()) if combo.itemData(i)==value),-1)
def show_error(parent,title,e):QMessageBox.critical(parent,title,str(e))
def ask_replace(parent,text):
    return QMessageBox.question(parent,"確認",text,QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No)==QMessageBox.StandardButton.Yes
def export_text(b):
    if b["kind"]==SEQ:return ", ".join(format_sequence(b["codes"]))
    if b["kind"]==2:return ", ".join(BUTTONS[c] for c in b["codes"])
    if b["kind"]==3:return ", ".join(KEY_NAMES.get(c,str(c)) for c in b["codes"])
    return ""
def sequence_state(tokens):
    """Final ownership computed from the same bytecode semantics as firmware."""
    try:
        c=parse_sequence(tokens);validate_sequence(c,35,0)
        pad=set();keys=set();mods=0
        for op,arg in sequence_steps(c):
            if op<32:pad.add(op)
            elif op<64:pad.discard(op-PAD_UP)
            elif op==KEY_DOWN:keys.add(arg)
            elif op==KEY_UP:keys.discard(arg)
            elif op==MOD_DOWN:mods|=arg
            elif op==MOD_UP:mods&=~arg
        held=[BUTTONS[i] for i in sorted(pad)]+[n for i,n in enumerate(MOD_NAMES) if mods&(1<<i)]+[KEY_NAMES.get(k,str(k)) for k in sorted(keys)]
        return "  +  ".join(held) or "すべて解放"
    except Exception:return "未確定"
class DeviceTask(QThread):
    def __init__(self,action):
        super().__init__();self.action=action;self.result=None;self.error=None
    def run(self):
        try:self.result=self.action()
        except Exception as e:self.error=e
def run_device(parent,title,action):
    # Device is accessed on one worker thread. The modal progress window blocks
    # concurrent writes and cannot be cancelled while transport is in flight.
    task=DeviceTask(action)
    dlg=QProgressDialog(title,"",0,0,parent);dlg.setWindowTitle("本体との通信")
    dlg.setCancelButton(None);dlg.setWindowFlag(Qt.WindowType.WindowCloseButtonHint,False)
    dlg.setWindowModality(Qt.WindowModality.ApplicationModal);dlg.setMinimumDuration(0)
    loop=QEventLoop();task.finished.connect(loop.quit);parent.setEnabled(False);dlg.show()
    try:
        task.start()
        if task.isRunning():loop.exec()
        task.wait()
    finally:dlg.close();parent.setEnabled(True)
    if task.error:raise task.error
    return task.result
class SequenceDialog(QDialog):
    def __init__(self,parent,codes,gap,guard,on_accept):
        super().__init__(parent);self.setWindowTitle("入力シーケンス | 9BitDo Studio")
        self.resize(860,710);self.setMinimumSize(720,625);self.on_accept=on_accept
        layout=QVBoxLayout(self);layout.setContentsMargins(20,18,20,18);layout.setSpacing(10)
        top=row();left=QVBoxLayout();left.addWidget(label("INPUT SEQUENCE","overline"));left.addWidget(label("入力シーケンスを構成","title"));left.addWidget(label("押下・解放・待機を組み合わせて、最後の状態を保持。ループはしません。","subtitle",True));top.addLayout(left,1)
        top.addWidget(label("HOLD","badge"),0,Qt.AlignmentFlag.AlignTop);layout.addLayout(top)
        quick= row();quick.addWidget(label("テンプレート","subtitle"));quick.addStretch()
        for text,tokens in (("RT ×2 保持",["+RT","-RT","+RT"]),("LT ×2 保持",["+LT","-LT","+LT"]),("RT → LT",["+RT","+LT"]),("LT → RT",["+LT","+RT"])):
            quick.addWidget(button(text,lambda _,t=tokens:self.replace(t),"segment"))
        layout.addLayout(quick)
        main=row(12);timeline,tl=card(margin=13);tl.addWidget(label("タイムライン","section"))
        self.steps=QListWidget();self.steps.setAlternatingRowColors(False);self.steps.setSpacing(3);tl.addWidget(self.steps,1)
        self.steps.currentRowChanged.connect(self.select_step)
        tools=row();tools.addWidget(button("▲",lambda:self.move(-1)));tools.addWidget(button("▼",lambda:self.move(1)));tools.addStretch();tools.addWidget(button("削除",self.remove));tl.addLayout(tools)
        main.addWidget(timeline,3)
        panel,pr=card(margin=12,space=7);pr.addWidget(label("ステップを編集","section"))
        pr.addWidget(label("アクション","subtitle"));self.op=select_combo([(s,i) for i,s in enumerate(OP_LABELS)]);pr.addWidget(self.op)
        pr.addWidget(label("対象 / 時間 (ms)","subtitle"));self.arg=Combo();pr.addWidget(self.arg)
        self.op.currentIndexChanged.connect(self.args);self.args()
        action=row();action.addWidget(button("＋ 追加",self.add,"primary"));action.addWidget(button("更新",self.change));pr.addLayout(action)
        pr.addWidget(divider());pr.addWidget(label("既定の間隔","subtitle"));self.gap=Spin();self.gap.setRange(10,255);self.gap.setValue(gap);self.gap.setSuffix(" ms");pr.addWidget(self.gap)
        self.guard=Check("トリガー切替確認まで入力を抑制");self.guard.setChecked(guard);self.guard.setToolTip("LT/RTのみのシーケンスで、無線応答前のABXY/十字キー入力を取り消します。改めて押してください。");pr.addWidget(self.guard)
        pr.addWidget(label("待機ステップで個別の間隔を指定できます。","subtitle",True));pr.addStretch();main.addWidget(panel,2)
        layout.addLayout(main,1)
        final,fl=card("inset",12,5);fl.addWidget(label("ボタンを離すまで維持する最終出力","overline"));self.final=label("","section");fl.addWidget(self.final)
        self.status=label("","subtitle",True);fl.addWidget(self.status);layout.addWidget(final)
        foot=row();foot.addStretch();foot.addWidget(button("キャンセル",self.reject,"ghost"));self.ok=button("適用する",self.apply,"primary");foot.addWidget(self.ok);layout.addLayout(foot)
        self.gap.valueChanged.connect(self.summary);self.guard.toggled.connect(self.summary)
        self.replace(format_sequence(codes))
    def tokens(self):return [self.steps.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.steps.count())]
    def step_text(self,i,t):
        if t.startswith("wait:"):return f"{i+1:02d}    待機       {t.split(':')[1]} ms"
        return f"{i+1:02d}    {'押下  ↓' if t[0]=='+' else '解放  ↑'}     {t[1:].replace('K:','KEY · ').replace('M:','MOD · ')}"
    def replace(self,tokens,index=None):
        self.steps.blockSignals(True);self.steps.clear()
        for i,t in enumerate(tokens):
            it=QListWidgetItem(self.step_text(i,t));it.setData(Qt.ItemDataRole.UserRole,t);it.setSizeHint(QSize(200,39));self.steps.addItem(it)
        self.steps.blockSignals(False)
        if tokens:self.steps.setCurrentRow(min(index if index is not None else 0,len(tokens)-1))
        self.summary()
    def args(self):
        i=self.op.currentData()
        vals=[BUTTONS[n] for n in sorted(PAD)] if i in (0,1) else list(KEYS) if i in (2,3) else list(MOD_NAMES) if i in (4,5) else [str(i) for i in (10,20,35,50,80,100,150,200,255)]
        self.arg.clear();self.arg.setEditable(i==6);self.arg.addItems(vals)
    def select_step(self,i):
        if i<0:return
        t=self.steps.item(i).data(Qt.ItemDataRole.UserRole)
        if t.startswith("wait:"):op=6;arg=t[5:]
        else:
            down=t.startswith("+");arg=t[1:];op=0
            if arg.startswith("K:"):op=2;arg=arg[2:]
            elif arg.startswith("M:"):op=4;arg=arg[2:]
            if not down:op+=1
        self.op.setCurrentIndex(op);self.args()
        if self.arg.findText(arg)<0:self.arg.addItem(arg)
        self.arg.setCurrentText(arg)
    def current_token(self):
        i=self.op.currentData();a=self.arg.currentText()
        t="wait:"+a if i==6 else ("+" if i%2==0 else "-")+("K:" if i in (2,3) else "M:" if i in (4,5) else "")+a
        parse_sequence([t]);return t
    def add(self):
        try:
            tokens=self.tokens();tokens.append(self.current_token());self.replace(tokens,len(tokens)-1)
        except Exception as e:show_error(self,"ステップ入力",e)
    def change(self):
        i=self.steps.currentRow()
        if i<0:return
        try:
            tokens=self.tokens();tokens[i]=self.current_token();self.replace(tokens,i)
        except Exception as e:show_error(self,"ステップ入力",e)
    def move(self,d):
        i=self.steps.currentRow();j=i+d;tokens=self.tokens()
        if 0<=i<len(tokens) and 0<=j<len(tokens):tokens[i],tokens[j]=tokens[j],tokens[i];self.replace(tokens,j)
    def remove(self):
        i=self.steps.currentRow();tokens=self.tokens()
        if 0<=i<len(tokens):tokens.pop(i);self.replace(tokens,max(0,i-1))
    def summary(self):
        tokens=self.tokens();self.final.setText(sequence_state(tokens))
        try:
            b=seq(tokens,self.gap.value(),self.guard.isChecked());self.status.setText(f"{len(b['codes'])} / 16 バイト    ·    有効なシーケンス");self.status.setStyleSheet(f"color:{ACCENT};")
            self.ok.setEnabled(True)
        except Exception as e:self.status.setText(str(e));self.status.setStyleSheet("color:#e5a974;");self.ok.setEnabled(False)
    def apply(self):
        try:b=seq(self.tokens(),self.gap.value(),self.guard.isChecked());self.on_accept(b);self.accept()
        except Exception as e:show_error(self,"シーケンス",e)

class App(QMainWindow):
    def __init__(self):
        super().__init__();self.setWindowTitle("9BitDo Studio | Ultimate 2 Wireless");self.resize(1250,800);self.setMinimumSize(990,625)
        self.p=defaults();self.profile_name="標準プロファイル";self.layer=0;self.button=BUTTONS.index("R3");self.view="front";self.loading=False;self.dirty=False;self.modified=False
        root=QWidget();self.setCentralWidget(root);outer=QVBoxLayout(root);outer.setContentsMargins(0,0,0,0);outer.setSpacing(0)
        header=QFrame();header.setObjectName("header");h=row(13);header.setLayout(h);h.setContentsMargins(22,14,22,14)
        mark=label("9B");mark.setAlignment(Qt.AlignmentFlag.AlignCenter);mark.setFixedSize(46,46);mark.setStyleSheet(f"background:{ACCENT};color:#102926;border-radius:11px;font-size:21px;font-weight:800;");h.addWidget(mark)
        brand=QVBoxLayout();brand.setSpacing(2);brand.addWidget(label("9BitDo Studio","title"));brand.addWidget(label("ULTIMATE 2 WIRELESS  ·  CONFIGURATION","overline"));h.addLayout(brand)
        h.addStretch();self.connection=label("●  OFFLINE / 本体未確認","offline");h.addWidget(self.connection)
        h.addWidget(button("本体から読込",self.device_load))
        save_button=button("本体へ保存",self.device_save,"primary")
        save_button.setToolTip("保存前の設定を自動バックアップし、本体へ保存して読み戻し照合します。")
        h.addWidget(save_button);outer.addWidget(header)
        work=QWidget();wl=QVBoxLayout(work);wl.setContentsMargins(19,16,19,15);wl.setSpacing(12);outer.addWidget(work,1)
        toolbar=row(10);profilebox,pl=card(margin=10,space=1);pl.addWidget(label("ACTIVE PROFILE","overline"));self.profile_title=label(self.profile_name,"section");pl.addWidget(self.profile_title);toolbar.addWidget(profilebox,1)
        preset=select_combo([("標準パッド",2),("FF14（サンプル）",1)])
        self.preset_combo=preset;toolbar.addWidget(preset,0);toolbar.addWidget(button("プリセット適用",self.preset));toolbar.addWidget(button("入力確認",self.monitor));wl.addLayout(toolbar)
        layers=row(8);layers.addWidget(label("入力レイヤー","section"));self.layer_buttons=[]
        group=QButtonGroup(self);group.setExclusive(True)
        for i,(name,desc) in enumerate((("Normal","基本"),("PL","レイヤー 1"),("PR","レイヤー 2"),("PL+PR","レイヤー 3"))):
            b=button(f"{name}    {desc}",lambda _,n=i:self.set_layer(n),"segment",True);group.addButton(b);self.layer_buttons.append(b);layers.addWidget(b)
        layers.addStretch();self.layer_caption=label("","subtitle");layers.addWidget(self.layer_caption);wl.addLayout(layers)
        main=row(12);wl.addLayout(main,1)
        # Mapping list
        left,ll=card(margin=11,space=8);left.setMinimumWidth(195);left.setMaximumWidth(232)
        ll.addWidget(label("ボタンマップ","section"));self.list_count=label("22 ボタン","subtitle");ll.addWidget(self.list_count)
        self.list=QListWidget();self.list.setItemDelegate(MappingDelegate(self.list));self.list.setMouseTracking(True);self.list.setSpacing(1)
        self.list.currentRowChanged.connect(self.select_row);ll.addWidget(self.list,1)
        ll.addWidget(label("Home / ■ は本体機能を維持","subtitle",True));main.addWidget(left,0)
        # Controller stage
        stage,sl=card(margin=15,space=10);stage.setMinimumWidth(390)
        top=row();headline=QVBoxLayout();headline.setSpacing(2);headline.addWidget(label("コントローラー","section"));self.view_hint=label("ボタンをクリックして割り当てを編集","subtitle",True);headline.addWidget(self.view_hint);top.addLayout(headline,1)
        self.front=button("前面",lambda:self.set_view("front"),"segment",True);self.back=button("背面",lambda:self.set_view("back"),"segment",True);self.top=button("上面",lambda:self.set_view("top"),"segment",True)
        top.addWidget(self.front);top.addWidget(self.back);top.addWidget(self.top);sl.addLayout(top)
        diagram_panel,dl=card("inset",6,0);self.diagram=ControllerDiagram();self.diagram.selected.connect(lambda n:self.select_button(BUTTONS.index(n)));dl.addWidget(self.diagram,1)
        sl.addWidget(diagram_panel,1)
        legend=row();legend.addWidget(label("●  カスタム割り当て","subtitle"));legend.itemAt(0).widget().setStyleSheet(f"color:{ACCENT};")
        legend.addWidget(label("  ○ 標準 / 継承","subtitle"));legend.addStretch();legend.addWidget(label("DIRECT MAPPING","overline"));sl.addLayout(legend)
        summary,sm=card("inset",12,8);self.summary_panel=summary;r=row();col=QVBoxLayout();col.setSpacing(2);col.addWidget(label("PROFILE OVERVIEW","overline"));self.stage_title=label("入力レイヤーと割り当て","section");col.addWidget(self.stage_title);r.addLayout(col,1)
        self.slot_count=label("0","big");r.addWidget(self.slot_count);r.addWidget(label("変更箇所","subtitle"),0,Qt.AlignmentFlag.AlignBottom);sm.addLayout(r)
        self.stage_desc=label("ボタン・キー・入力シーケンスを自由に組み合わせられます。","subtitle",True);sm.addWidget(self.stage_desc);sl.addWidget(summary)
        main.addWidget(stage,1)
        # Right inspector, scrollable
        side,rl=card(margin=14,space=9);side.setMinimumWidth(330);side.setMaximumWidth(370)
        itop=row();self.selected_badge=label("R3","badge");itop.addWidget(self.selected_badge);self.inspector_title=label("割り当て設定","section");itop.addWidget(self.inspector_title);itop.addStretch();rl.addLayout(itop)
        self.inspector_sub=label("Normal | ゲームパッド","subtitle",True);rl.addWidget(self.inspector_sub)
        scroll=QScrollArea();scroll.setWidgetResizable(True);scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content=QWidget();content.setObjectName("formContent");form=QVBoxLayout(content);form.setContentsMargins(0,0,3,0);form.setSpacing(5)
        form.addWidget(label("動作モード","section"))
        self.mode_group=QButtonGroup(self);self.mode_group.setExclusive(True);self.mode_buttons={}
        mode_grid=QGridLayout();mode_grid.setHorizontalSpacing(5);mode_grid.setVerticalSpacing(5)
        for i,(mode,name,tip) in enumerate(MODES):
            b=button(name,lambda _,m=mode:self.choose_mode(m),"mode",True)
            b.setToolTip(tip);b.setMinimumHeight(30);self.mode_group.addButton(b);self.mode_buttons[mode]=b
            mode_grid.addWidget(b,i//3,i%3)
        for col in range(3):mode_grid.setColumnStretch(col,1)
        form.addLayout(mode_grid)
        self.mode_help=label("","subtitle",True);form.addWidget(self.mode_help)
        self.targets_wrap=QWidget();self.targets_wrap.setObjectName("formContent");tr=row(8);tr.setContentsMargins(0,0,0,0);self.targets_wrap.setLayout(tr)
        self.target_wrap=QWidget();self.target_wrap.setObjectName("formContent");tv=QVBoxLayout(self.target_wrap);tv.setContentsMargins(0,0,0,0);tv.setSpacing(3)
        self.target_label=label("出力ボタン","subtitle");tv.addWidget(self.target_label)
        self.target_combo=Combo();tv.addWidget(self.target_combo);tr.addWidget(self.target_wrap,1)
        self.second_wrap=QWidget();self.second_wrap.setObjectName("formContent");sv=QVBoxLayout(self.second_wrap);sv.setContentsMargins(0,0,0,0);sv.setSpacing(3)
        self.second_label=label("2番目に押す","subtitle");sv.addWidget(self.second_label)
        self.second_combo=select_combo([(BUTTONS[i],i) for i in sorted(PAD)]);sv.addWidget(self.second_combo);tr.addWidget(self.second_wrap,1)
        form.addWidget(self.targets_wrap)
        self.double_hold=Check("2回目をホールド");form.addWidget(self.double_hold);self.double_hold.toggled.connect(self.changed)
        self.advanced_label=label("詳細の入力形式","subtitle");form.addWidget(self.advanced_label)
        self.kind=select_combo([(name,i) for i,name in enumerate(KIND_LABELS)]);form.addWidget(self.kind)
        self.input_label=label("出力するボタン / キー","subtitle");form.addWidget(self.input_label)
        self.codes=QLineEdit();self.codes.setMinimumHeight(34);self.codes.setPlaceholderText("RT, LT");form.addWidget(self.codes)
        self.sequence_edit=button("タイムラインを編集  →",self.sequence_dialog,"primary");form.addWidget(self.sequence_edit)
        self.gap_wrap=QWidget();self.gap_wrap.setObjectName("formContent");gr=row(8);gr.setContentsMargins(0,0,0,0);self.gap_wrap.setLayout(gr);self.gap_label=label("押下間隔","subtitle");gr.addWidget(self.gap_label,1);self.gap=Spin();self.gap.setRange(0,255);self.gap.setSuffix(" ms");self.gap.setMaximumWidth(112);gr.addWidget(self.gap);form.addWidget(self.gap_wrap)
        self.mods_wrap=QWidget();self.mods_wrap.setObjectName("formContent");ml=QVBoxLayout(self.mods_wrap);ml.setContentsMargins(0,0,0,0);ml.setSpacing(6);ml.addWidget(label("同時に押す修飾キー","subtitle"));grid=QGridLayout();self.mods=[]
        for i,n in enumerate(MOD_NAMES):
            w=Check(n);w.toggled.connect(self.changed);self.mods.append(w);grid.addWidget(w,i//2,i%2)
        ml.addLayout(grid);form.addWidget(self.mods_wrap)
        self.guard=Check("トリガー切替保護");self.guard.setToolTip("LT/RTのみのシーケンスで、無線応答前のABXY/十字キーを取り消します。改めて押してください。");form.addWidget(self.guard)
        self.preview_card,pv=card("inset",9,4);pv.addWidget(label("ボタンを押したとき","overline"));self.preview=label("","section",True);pv.addWidget(self.preview)
        self.preview_note=label("","subtitle",True);pv.addWidget(self.preview_note)
        self.help=label("","subtitle",True);form.addWidget(self.help);form.addStretch()
        scroll.setWidget(content);rl.addWidget(scroll,1);rl.addWidget(self.preview_card)
        footer=row();footer.addWidget(button("標準に戻す",self.reset_binding,"ghost"));footer.addStretch();self.apply_button=button("適用する",self.apply,"primary");footer.addWidget(self.apply_button);rl.addLayout(footer)
        main.addWidget(side,0)
        self.kind.currentIndexChanged.connect(self.kind_changed);self.codes.textChanged.connect(self.changed);self.gap.valueChanged.connect(self.changed);self.guard.toggled.connect(self.changed)
        self.target_combo.currentIndexChanged.connect(self.target_changed);self.second_combo.currentIndexChanged.connect(self.target_changed)
        foot=QFrame();foot.setObjectName("footer");f=row(10);f.setContentsMargins(19,10,19,10);foot.setLayout(f)
        f.addWidget(label("プロファイル","section"));f.addWidget(button("開く",self.load));f.addWidget(button("JSON保存",self.save));f.addWidget(button("バイナリ出力",self.export));f.addStretch()
        self.status=label("開発版  ·  本体書き込みは未検証","offline");f.addWidget(self.status);outer.addWidget(foot)
        self.refresh()
    def resizeEvent(self,event):
        super().resizeEvent(event)
        if hasattr(self,"summary_panel"):self.summary_panel.setVisible(self.height()>=730)
    def set_view(self,v):
        self.view=v;self.front.setChecked(v=="front");self.back.setChecked(v=="back");self.top.setChecked(v=="top");self.update_diagram()
    def update_diagram(self):
        self.view_hint.setText("ボタンをクリックして割り当てを編集" if self.view=="front" else "背面から見た向き · 物理右側は画面左")
        self.diagram.set_state(self.view,BUTTONS[self.button],{BUTTONS[i]:x["kind"] for i,x in enumerate(self.p[self.layer])})
    def changed(self,*_):
        if not self.loading:self.dirty=True;self.apply_button.setText("変更を適用");self.refresh_preview()
    def status_text(self,text):self.status.setText(text)
    def check_draft(self):
        if not self.dirty:return True
        res=QMessageBox.question(self,"未適用の割り当て","編集中の割り当てを適用しますか？",QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No|QMessageBox.StandardButton.Cancel)
        if res==QMessageBox.StandardButton.Cancel:return False
        if res==QMessageBox.StandardButton.Yes:return self.apply()
        self.dirty=False;return True
    def set_layer(self,l):
        if self.layer==l:self.layer_buttons[l].setChecked(True);return
        if not self.check_draft():
            self.layer_buttons[self.layer].setChecked(True);return
        self.layer=l;self.refresh()
    def select_row(self,i):
        if not self.loading and i>=0:self.select_button(i)
    def select_button(self,i):
        if i==self.button:return
        if not self.check_draft():
            self.list.blockSignals(True);self.list.setCurrentRow(self.button);self.list.blockSignals(False);return
        self.button=i
        name=BUTTONS[i]
        if name in ("PL","PR"):self.view="back"
        elif name in ("LT","RT","LB","RB","L4","R4") and self.view=="front":self.view="top"
        elif name not in ("LT","RT","LB","RB","L4","R4"):self.view="front"
        self.refresh()
    def refresh(self):
        self.loading=True;self.list.blockSignals(True);self.list.clear()
        for i,b in enumerate(self.p[self.layer]):
            d=describe(b)
            if i in (12,13):d="本体専用"
            it=QListWidgetItem();it.setData(Qt.ItemDataRole.UserRole,(BUTTONS[i],d,b["kind"]));it.setText(f"{BUTTONS[i]} · {d}");self.list.addItem(it)
        self.list.setCurrentRow(self.button);self.list.scrollToItem(self.list.item(self.button));self.list.blockSignals(False)
        self.layer_buttons[self.layer].setChecked(True)
        self.layer_caption.setText(("通常操作","PL を保持","PR を保持","PL + PR を保持")[self.layer])
        standard=defaults()
        self.list_count.setText(f"22 ボタン  ·  {sum(b!=d for b,d in zip(self.p[self.layer],standard[self.layer]))} カスタム")
        self.profile_title.setText(self.profile_name+("  •" if self.modified else ""))
        self.front.setChecked(self.view=="front");self.back.setChecked(self.view=="back");self.top.setChecked(self.view=="top");self.update_diagram()
        self.slot_count.setText(str(sum(b!=d for actual,base in zip(self.p,standard) for b,d in zip(actual,base))))
        self.stage_title.setText("4 入力レイヤー")
        self.stage_desc.setText("ゲームパッド・キーボード・入力シーケンスを組み合わせる。")
        self.load_binding();self.loading=False
    def load_binding(self):
        self.loading=True;b=self.p[self.layer][self.button];n=BUTTONS[self.button]
        p=project(b);self.mode=p["mode"];self.legacy_combo=p.get("legacy",False)
        self.selected_badge.setText(n);self.inspector_title.setText(NAMES.get(n,"割り当て設定"))
        self.inspector_sub.setText(f"{LAYERS[self.layer]}   /   現在: "+("本体機能を維持" if n in ("Home","Square") else describe(b)))
        self.load_raw(b);self.double_hold.setChecked(p.get("hold",True));self.populate_targets(self.mode,p.get("target"),p.get("second"))
        self.mode_buttons[self.mode].setChecked(True)
        self.set_controls();self.dirty=False;self.apply_button.setText("適用する");self.loading=False;self.refresh_preview()
    def load_raw(self,b):
        self.kind.setCurrentIndex(b["kind"]);self.codes.setText(export_text(b));self.gap.setMinimum(0);self.gap.setValue(b["gap"])
        self.guard.setChecked(b["kind"]==SEQ and bool(b["mods"]&SEQ_GUARD_FACE))
        for i,m in enumerate(self.mods):m.setChecked(b["kind"]==3 and bool(b["mods"]&(1<<i)))
    def populate_targets(self,mode,target=None,second=None):
        self.target_combo.clear()
        pads=[(BUTTONS[i],("pad",i)) for i in sorted(PAD)]
        keys=[(KEY_NAMES.get(i,f"HID キー {i}"),("key",i)) for i in sorted(KEY_NAMES)]
        if target and isinstance(target,tuple) and target[0]=="key" and target[1] is not None and target[1] not in KEY_NAMES:
            keys.append((f"HID キー {target[1]}",target))
        if mode=="layer":items=[("PL · レイヤー 1",4),("PR · レイヤー 2",5)]
        elif mode=="keyboard":items=[("修飾キーのみ",("key",None))]+keys
        elif mode=="double":items=[(f"Pad · {name}",value) for name,value in pads]+[(f"Key · {name}",value) for name,value in keys]
        else:items=pads
        for name,value in items:self.target_combo.addItem(name,value)
        default=target
        if default is None:
            default=4 if mode=="layer" else ("key",KEYS["F1"]) if mode=="keyboard" else ("pad",7 if mode in ("double","combo") else self.button if self.button in PAD else 0)
        idx=find_combo_data(self.target_combo,default)
        self.target_combo.setCurrentIndex(idx if idx>=0 else 0)
        if mode=="combo":
            self.second_combo.setCurrentIndex(self.second_combo.findData(second if second is not None else (6 if default!=("pad",6) else 7)))
    def choose_mode(self,mode):
        if self.loading or mode==self.mode:return
        try:old=self.draft()
        except Exception:old=self.p[self.layer][self.button]
        self.loading=True;self.mode=mode;self.legacy_combo=False
        op=project(old);target=op.get("target")
        if mode=="advanced":
            b=old if old["kind"] in (2,3,SEQ) else seq(["+RT","-RT","+RT"])
            self.load_raw(b)
        else:
            self.gap.setValue(35);self.guard.setChecked(False);self.double_hold.setChecked(True)
            for m in self.mods:m.setChecked(False)
            if not isinstance(target,tuple) or (mode in ("normal","combo") and target[0]!="pad") or (mode=="keyboard" and target[0]!="key") or (mode=="double" and target[1] is None):target=None
            if mode=="layer":target=None
            self.populate_targets(mode,target)
        self.set_controls();self.loading=False;self.changed()
    def guard_allowed(self):
        if self.mode=="advanced":return self.kind.currentData()==SEQ
        t=self.target_combo.currentData()
        if self.mode not in ("double","combo") or not isinstance(t,tuple) or t[0]!="pad" or t[1] not in (6,7):return False
        return self.mode=="double" or self.second_combo.currentData() in (6,7) and not self.legacy_combo
    def target_changed(self,*_):
        if self.loading:return
        self.loading=True
        allowed=self.guard_allowed();self.guard.setVisible(allowed)
        if not allowed:self.guard.setChecked(False)
        self.loading=False;self.changed()
    def set_controls(self):
        mode=self.mode;k=self.kind.currentData();advanced=mode=="advanced";reserved=self.button in (12,13)
        for m,b in self.mode_buttons.items():
            b.setEnabled(not reserved and (m!="inherit" or self.layer!=0) and (m!="layer" or self.layer==0))
        self.apply_button.setEnabled(not reserved)
        has_target=mode in ("normal","combo","double","keyboard","layer") and not reserved
        self.targets_wrap.setVisible(has_target);self.target_wrap.setVisible(has_target)
        self.target_label.setText("1番目に押す" if mode=="combo" else "切り替えるレイヤー" if mode=="layer" else "出力キー" if mode=="keyboard" else "2回押すボタン / キー" if mode=="double" else "出力ボタン")
        self.second_wrap.setVisible(mode=="combo" and not reserved)
        self.double_hold.setVisible(mode=="double" and not reserved)
        for w in (self.advanced_label,self.kind):w.setVisible(advanced and not reserved)
        for w in (self.input_label,self.codes):w.setVisible(advanced and k in (2,3,SEQ) and not reserved)
        self.sequence_edit.setVisible(advanced and k==SEQ and not reserved)
        timing=mode in ("combo","double") or advanced and k in (2,SEQ)
        self.gap_wrap.setVisible(timing and not reserved)
        self.gap.setMinimum(1 if self.legacy_combo else 10 if mode in ("combo","double") else 0)
        self.mods_wrap.setVisible((mode=="keyboard" or advanced and k==3) and not reserved)
        self.guard.setVisible(self.guard_allowed() and not reserved)
        self.input_label.setText("シーケンス（詳細はタイムライン）" if k==SEQ else "出力するキー / ボタン")
        self.help.setText("電源・本体登録は標準機能のままです。" if reserved else "")
        self.help.setVisible(reserved)
        self.mode_help.setText(next(t for m,_,t in MODES if m==mode));self.mode_help.setVisible(advanced and not reserved)
        self.preview_card.setVisible(not reserved)
    def kind_changed(self,_):
        k=self.kind.currentData()
        if self.loading:return
        self.loading=True
        self.codes.setText("+RT, -RT, +RT" if k==SEQ else BUTTONS[self.button] if k==2 and self.button in PAD else "A" if k==2 else "1" if k==3 else "")
        self.gap.setValue(35);self.guard.setChecked(False)
        for m in self.mods:m.setChecked(False)
        self.set_controls();self.loading=False;self.changed()
    def draft(self):
        if not self.dirty and not self.loading:return self.p[self.layer][self.button]
        if self.mode!="advanced":
            mods=sum(1<<i for i,m in enumerate(self.mods) if m.isChecked())
            return compile_mode(self.mode,self.target_combo.currentData(),self.second_combo.currentData(),
                                self.gap.value(),mods,self.guard.isChecked() and self.guard_allowed(),self.legacy_combo,self.double_hold.isChecked())
        k=self.kind.currentData();tokens=[x.strip() for x in self.codes.text().split(",") if x.strip()]
        codes=[BUTTONS.index(x) for x in tokens] if k==2 else [KEYS[x] if x in KEYS else int(x,0) for x in tokens] if k==3 else parse_sequence(tokens) if k==SEQ else []
        mods=sum(1<<i for i,m in enumerate(self.mods) if m.isChecked()) if k==3 else SEQ_GUARD_FACE if k==SEQ and self.guard.isChecked() else 0
        return {"kind":k,"codes":codes,"gap":self.gap.value(),"mods":mods}
    def refresh_preview(self):
        if self.button in (12,13):return
        try:
            b=self.draft();p=project(b);m=p["mode"]
            if m=="double":
                name=output_name(p["target"]);hold=p.get("hold",True);self.preview.setText(f"{name} 押す → 離す → {name} "+("保持" if hold else "押す → 離す"))
                note="2回目はボタンを離すまで保持。繰り返しません。" if hold else "2回押したら終了。押し続けても繰り返しません。"
            elif m=="combo":
                self.preview.setText(f"{output_name(p['target'])} → {BUTTONS[p['second']]} → 両方保持")
                note="指定した順序で押し、物理ボタンを離すと両方解放。"
            elif m in ("normal","keyboard"):
                self.preview.setText(describe(b));note="物理ボタンを押している間だけ出力。"
            elif m=="layer":
                self.preview.setText(describe(b));note="押している間だけレイヤーが切り替わります。"
            elif m=="inherit":
                self.preview.setText(describe(self.p[0][self.button]));note="通常レイヤーの割り当てを使用します。"
            elif m=="disabled":
                self.preview.setText("出力なし");note="このボタンを押しても出力しません。"
            else:
                self.preview.setText(describe(b));note="詳細設定で動作を変更できます。"
            self.preview_note.setText(note);self.preview.setStyleSheet("")
            # Validate against the current layer and reserved-button constraints.
            test=[list(layer) for layer in self.p];test[self.layer][self.button]=b;validate(test)
            self.apply_button.setEnabled(True)
        except Exception as e:
            self.preview.setText(str(e));self.preview.setStyleSheet("color:#e5a974;");self.preview_note.setText("入力を確認してください。");self.apply_button.setEnabled(False)
    def assign(self,b):
        old=self.p[self.layer][self.button];self.p[self.layer][self.button]=b
        try:validate(self.p)
        except Exception:self.p[self.layer][self.button]=old;raise
        if old!=b:self.modified=True
        self.dirty=False;self.refresh();self.status_text("割り当て適用済み · 本体へは未保存")
    def apply(self):
        try:self.assign(self.draft());return True
        except Exception as e:show_error(self,"割り当てエラー",e);return False
    def reset_binding(self):
        if self.button in (12,13):return
        self.assign(defaults()[self.layer][self.button])
    def sequence_dialog(self):
        if self.button in (12,13):return
        try:
            b=self.draft()
            c=b["codes"] if b["kind"]==SEQ else [];d=SequenceDialog(self,c,max(10,b["gap"]),bool(b["mods"]&SEQ_GUARD_FACE) if b["kind"]==SEQ else False,self.assign);area=self.screen().availableGeometry();d.resize(min(860,area.width()-12),max(d.minimumHeight(),min(710,area.height()-36)));d.exec()
        except Exception as e:show_error(self,"シーケンス編集",e)
    def preset(self):
        if not self.check_draft():return
        i=self.preset_combo.currentData()
        if not ask_replace(self,"現在の割り当てをプリセットで置き換えますか？"):return
        self.apply_preset(i)
    def apply_preset(self,i):
        self.p=defaults() if i==2 else ff14_preset();self.profile_name="標準プロファイル" if i==2 else "カスタムプロファイル"
        self.modified=True;self.layer=0;self.refresh();self.status_text("プリセット適用済み · 本体へは未保存")
    def load(self):
        if not self.check_draft():return
        f,_=QFileDialog.getOpenFileName(self,"プロファイルを開く","","JSON (*.json)")
        if f:
            if self.modified and not ask_replace(self,"未保存のプロファイル変更を破棄して開きますか？"):return
            try:self.p=validate(json.loads(Path(f).read_text()));self.profile_name=Path(f).stem;self.modified=False;self.refresh()
            except Exception as e:show_error(self,"プロファイル読込",e)
    def save(self):
        if not self.check_draft():return
        f,_=QFileDialog.getSaveFileName(self,"プロファイルを保存","9bitdo-profile.json","JSON (*.json)")
        if f:
            try:Path(f).write_text(json.dumps(self.p,indent=2));self.modified=False;self.profile_name=Path(f).stem;self.refresh();self.status_text("JSON保存済み")
            except Exception as e:show_error(self,"JSON保存",e)
    def export(self):
        if not self.check_draft():return
        f,_=QFileDialog.getSaveFileName(self,"プロファイル出力","9bitdo-profile.u2wl","Profile (*.u2wl)")
        if f:
            try:Path(f).write_bytes(encode(self.p));self.status_text("バイナリ出力済み")
            except Exception as e:show_error(self,"出力",e)
    def device_load(self):
        if not self.check_draft():return
        if self.modified and not ask_replace(self,"未保存のプロファイル変更を破棄して本体から読み込みますか？"):return
        try:
            def action():
                from device import Device
                d=Device()
                try:return d.read_profile()
                finally:d.close()
            self.p=run_device(self,"本体のプロファイルを読み込んでいます…",action)
            self.profile_name="本体から読み込んだ設定";self.modified=False;self.connection.setText("●  本体設定を確認");self.refresh();self.status_text("本体から読み込み済み")
        except Exception as e:self.connection.setText("●  OFFLINE / 本体未確認");show_error(self,"本体読込",e)
    def device_save(self):
        if not self.check_draft():return
        try:
            payload=decode(encode(self.p))
            from device import KnownSlotDamage
            def action(repair=False):
                from device import Device
                d=Device()
                try:return d.save(payload,**({"repair":True} if repair else {}))
                finally:d.close()
            try:result=run_device(self,"自動バックアップ・本体保存・読み戻し照合中…",action)
            except KnownSlotDamage:
                if not ask_replace(self,"既知の設定データ破損が確認されました。純正バックアップは保持し、現在の破損した設定領域を別のファイルに保存してから、表示中の設定で復旧します。ファームウェアは変更しません。続行しますか？"):return
                result=run_device(self,"破損設定のバックアップ・復旧・読み戻し照合中…",lambda:action(True))
            self.modified=False;self.refresh()
            self.connection.setText("●  本体設定を確認")
            self.status_text("本体保存済み · 自動バックアップ済み")
            self.status.setToolTip("保存前のバックアップ: "+result["backup_path"])
        except Exception as e:show_error(self,"本体保存",e)
    def closeEvent(self,event):
        if self.check_draft() and (not self.modified or ask_replace(self,"未保存のプロファイル変更を破棄して終了しますか？")):event.accept()
        else:event.ignore()
    def monitor(self):
        try:InputMonitor(self).exec()
        except Exception as e:show_error(self,"入力確認",e)

class InputMonitor(QDialog):
    def __init__(self,parent):
        super().__init__(parent)
        if os.name!="nt":raise RuntimeError("XInput確認はWindows専用です。")
        from xinput import State,snapshot
        self.State=State;self.snapshot=snapshot
        for name in ("xinput1_4","xinput9_1_0"):
            try:self.dll=C.WinDLL(name);break
            except OSError:pass
        else:raise RuntimeError("XInput DLLが見つかりません。")
        self.get=self.dll.XInputGetState;self.get.argtypes=[C.c_uint32,C.POINTER(State)];self.get.restype=C.c_uint32
        self.setWindowTitle("入力確認");self.resize(690,520);l=QVBoxLayout(self);l.setContentsMargins(22,22,22,22);l.setSpacing(10)
        l.addWidget(label("LIVE INPUT MONITOR","overline"));l.addWidget(label("入力の確認","title"));l.addWidget(label("読み取り専用。キーボード入力はこの画面がフォーカス中のみ表示します。","subtitle",True))
        self.index=select_combo([(str(i),i) for i in range(4)]);self.index.setCurrentIndex(next((i for i in range(4) if self.get(i,C.byref(State()))==0),0));l.addWidget(self.index)
        r=row();self.lt=QProgressBar();self.rt=QProgressBar()
        for name,w in (("LT",self.lt),("RT",self.rt)):w.setRange(0,255);w.setFormat(name+" %v");r.addWidget(w)
        l.addLayout(r);self.pad=label("未接続","section");l.addWidget(self.pad);self.keys=label("Keyboard: —","subtitle");l.addWidget(self.keys)
        self.held={};self.keyarea=QLineEdit();self.keyarea.setPlaceholderText("ここをクリックしてキーボード入力を確認");self.keyarea.setReadOnly(True);self.keyarea.installEventFilter(self);l.addWidget(self.keyarea)
        self.log=QListWidget();self.log.setFocusPolicy(Qt.FocusPolicy.NoFocus);l.addWidget(self.log,1)
        r=row();r.addWidget(button("履歴クリア",self.log.clear));r.addStretch();r.addWidget(button("閉じる",self.reject,"primary"));l.addLayout(r)
        self.last=None;self.start=time.monotonic();self.timer=QTimer(self);self.timer.timeout.connect(self.poll);self.timer.start(10);self.keyarea.setFocus()
    def emit(self,s):
        self.log.addItem(f"{(time.monotonic()-self.start)*1000:8.1f} ms    {s}")
        if self.log.count()>200:self.log.takeItem(0)
        self.log.scrollToBottom()
    def poll(self):
        s=self.State();err=self.get(self.index.currentData(),C.byref(s))
        if err:
            self.lt.setValue(0);self.rt.setValue(0);self.pad.setText("XInput: 未接続")
            if self.last!="disconnect":self.emit("XInput disconnected");self.last="disconnect"
        else:
            g=s.gamepad;held=self.snapshot(g);self.lt.setValue(g.lt);self.rt.setValue(g.rt)
            self.pad.setText((" + ".join(held) or "Neutral")+f"    LS {g.lx},{g.ly}   RS {g.rx},{g.ry}")
            if self.last!=held:self.emit("XInput: "+(" + ".join(held) or "neutral"));self.last=held
    def eventFilter(self,obj,event):
        if obj is self.keyarea:
            if event.type()==QEvent.Type.KeyPress:
                if not event.isAutoRepeat() and event.key() not in self.held:
                    name=QKeySequence(event.key()).toString() or event.text() or str(event.key())
                    self.held[event.key()]=name;self.emit("Keyboard + "+name)
                self.keys.setText("Keyboard: "+(", ".join(self.held.values()) or "—"));return True
            if event.type()==QEvent.Type.KeyRelease:
                if not event.isAutoRepeat() and event.key() in self.held:self.emit("Keyboard - "+self.held.pop(event.key()))
                self.keys.setText("Keyboard: "+(", ".join(self.held.values()) or "—"));return True
            if event.type()==QEvent.Type.FocusOut:
                if self.held:self.held.clear();self.keys.setText("Keyboard: フォーカス解除（解放は未確認）")
        return super().eventFilter(obj,event)
    def done(self,result):self.timer.stop();super().done(result)

def make_app():
    q=QApplication.instance() or QApplication(sys.argv[:1]);q.setStyle("Fusion");q.setStyleSheet(STYLE);return q
def smoke(q):
    w=App();w.show();q.processEvents()
    # First launch must be a neutral standard profile, not a game preset.
    assert w.p==defaults() and w.preset_combo.currentData()==2
    assert w.kind.currentData()==2 and not w.guard.isChecked()
    assert w.slot_count.text()=="0" and w.profile_title.text()=="標準プロファイル"
    assert w.mode=="normal" and w.mode_buttons["normal"].isChecked()
    assert w.target_combo.currentData()==("pad",BUTTONS.index("R3"))
    from PySide6.QtTest import QTest
    def mode_click(m):
        QTest.mouseClick(w.mode_buttons[m],Qt.MouseButton.LeftButton);q.processEvents();assert w.mode==m,m
    def target_choice(t):
        idx=find_combo_data(w.target_combo,t);assert idx>=0,t
        w.target_combo.setCurrentIndex(idx);q.processEvents()
    def apply_click():
        assert w.apply_button.isEnabled(),w.preview.text()
        QTest.mouseClick(w.apply_button,Qt.MouseButton.LeftButton);q.processEvents()
    r3=BUTTONS.index("R3")
    mode_click("double");target_choice(("pad",7));w.double_hold.setChecked(True);w.gap.setValue(60);w.guard.setChecked(True)
    assert "保持" in w.preview.text() and "RT" in w.preview.text()
    apply_click();assert w.p[0][r3]==seq(["+RT","-RT","+RT"],60,True)
    w.double_hold.setChecked(False);apply_click();assert w.p[0][r3]==seq(["+RT","-RT","+RT","-RT"],60,True)
    mode_click("combo");target_choice(("pad",7));w.second_combo.setCurrentIndex(w.second_combo.findData(6));apply_click()
    assert w.p[0][r3]==seq(["+RT","+LT"])
    target_choice(("pad",6));w.second_combo.setCurrentIndex(w.second_combo.findData(7));apply_click()
    assert w.p[0][r3]==seq(["+LT","+RT"])
    mode_click("normal");target_choice(("pad",0));apply_click();assert w.p[0][r3]["codes"]==[0]
    mode_click("keyboard");target_choice(("key",KEYS["F2"]));w.mods[0].setChecked(True);apply_click();assert w.p[0][r3]["kind"]==3 and w.p[0][r3]["mods"]==1
    mode_click("double");target_choice(("key",KEYS["F3"]));apply_click();assert w.p[0][r3]==seq(["+K:F3","-K:F3","+K:F3"])
    mode_click("layer");target_choice(5);apply_click();assert w.p[0][r3]["kind"]==5
    mode_click("disabled");apply_click();assert w.p[0][r3]["kind"]==1
    w.set_layer(1);assert w.mode=="inherit" and not w.mode_buttons["layer"].isEnabled()
    mode_click("normal");target_choice(("pad",1));apply_click();mode_click("inherit");apply_click();assert w.p[1][r3]["kind"]==0
    w.set_layer(0);w.select_button(BUTTONS.index("Square"));assert not w.apply_button.isEnabled() and not w.mode_buttons["normal"].isEnabled()
    w.select_button(r3)
    # Only the optional sample selector carries the game name.
    assert w.preset_combo.count()==2
    w.preset_combo.setCurrentIndex(w.preset_combo.findData(1))
    w.apply_preset(1)
    assert w.p==ff14_preset()
    assert w.p[0][BUTTONS.index("L4")]["gap"]==15 and w.p[0][BUTTONS.index("R4")]["gap"]==15
    assert all(w.p[0][BUTTONS.index(name)]==defaults()[0][BUTTONS.index(name)] for name in ("L3","R3"))
    assert w.profile_title.text().startswith("カスタムプロファイル")
    assert int(w.slot_count.text())>0
    w.preset_combo.setCurrentIndex(w.preset_combo.findData(2));w.apply_preset(2)
    assert w.p==defaults() and w.slot_count.text()=="0"
    w.preset_combo.setCurrentIndex(w.preset_combo.findData(1));w.apply_preset(1)
    w.select_button(BUTTONS.index("R4"))
    assert w.kind.currentData()==SEQ and w.guard.isChecked() and not any(x.isChecked() for x in w.mods)
    assert len(w.diagram.hit)>10
    # Exercise the real controller hotspot instead of only changing the list.
    from PySide6.QtTest import QTest
    def click_name(name):
        q.processEvents();r=next(r for n,r in w.diagram.hit if n==name)
        s,dx,dy=w.diagram.transform();QTest.mouseClick(w.diagram,Qt.MouseButton.LeftButton,pos=QPoint(round(dx+r.center().x()*s),round(dy+r.center().y()*s)));q.processEvents()
        assert w.button==BUTTONS.index(name),name
    all_names=set()
    for view,expected in (("front",w.diagram.FRONT),("back",w.diagram.BACK),("top",w.diagram.TOP)):
        w.set_view(view);q.processEvents();names={n for n,_ in w.diagram.hit}
        assert names==expected,(view,names,expected);all_names|=names
        for n,r in w.diagram.hit:
            s,dx,dy=w.diagram.transform();point=QPoint(round(dx+r.center().x()*s),round(dy+r.center().y()*s))
            assert w.diagram.name_at(point)==n,(view,n)
    assert all_names==set(BUTTONS)
    w.set_view("top");click_name("R4");w.set_view("front");click_name("R3")
    d=SequenceDialog(w,w.p[0][w.button]["codes"],35,True,w.assign);d.show();q.processEvents()
    d.replace(["+RT","-RT","+RT"]);d.apply();q.processEvents();assert w.p[0][w.button]==seq(["+RT","-RT","+RT"],guard=True)
    w.set_layer(1);w.select_button(BUTTONS.index("A"));assert w.kind.currentData()==3 and w.mods[0].isChecked()
    w.set_layer(0);w.set_view("back");click_name("PL");q.processEvents();assert w.view=="back" and w.kind.currentData()==4
    assert next(r.center().x() for n,r in w.diagram.hit if n=="PL")>300
    assert next(r.center().x() for n,r in w.diagram.hit if n=="PR")<300
    w.set_view("top");q.processEvents();assert next(r.center().x() for n,r in w.diagram.hit if n=="R4")<300
    assert run_device(w,"テスト",lambda:7)==7
    # Device save should require only the explicit save action, with no
    # backup picker or success/confirmation dialog. Exercise the UI entrypoint.
    from unittest.mock import patch
    class MockDevice:
        def save(self,payload):
            assert decode(encode(payload))==payload
            return {"backup_path":"local-backup.bin"}
        def close(self):pass
    w.dirty=False
    with patch("device.Device",MockDevice),patch.object(QFileDialog,"getSaveFileName",side_effect=AssertionError("unexpected backup picker")),patch.object(QMessageBox,"question",side_effect=AssertionError("unexpected confirmation")),patch.object(QMessageBox,"information",side_effect=AssertionError("unexpected success modal")),patch.object(QMessageBox,"critical",side_effect=AssertionError("unexpected save error")):
        w.device_save()
    assert not w.modified and "自動バックアップ済み" in w.status.text()
    assert "local-backup.bin" in w.status.toolTip()

    assert sequence_state(["+M:LCtrl+LShift","-M:LCtrl"])=="LShift"
    w.modified=False;w.close();q.processEvents()
def capture_ui(q,path):
    out=Path(path);out.mkdir(parents=True,exist_ok=True)
    w=App();w.resize(1250,800);w.show();q.processEvents();w.grab().save(str(out/"9bitdo-studio-front.png"))
    w.p[0][BUTTONS.index("PL")]["kind"]=4;w.p[0][BUTTONS.index("PR")]["kind"]=5
    w.p[1][BUTTONS.index("A")]={"kind":3,"codes":[KEYS["F2"]],"gap":35,"mods":0}
    w.p[0][BUTTONS.index("R3")]=seq(["+RT","-RT","+RT"],guard=True)
    w.p[0][BUTTONS.index("R4")]=seq(["+RT","+LT"],guard=True)
    w.profile_name="カスタムプロファイル";w.refresh();q.processEvents();w.grab().save(str(out/"9bitdo-studio-double.png"))
    w.set_layer(1);w.select_button(BUTTONS.index("A"));q.processEvents();w.grab().save(str(out/"9bitdo-studio-pl.png"))
    w.set_layer(0);w.select_button(BUTTONS.index("PL"));q.processEvents();w.grab().save(str(out/"9bitdo-studio-back.png"))
    w.set_view("top");w.select_button(BUTTONS.index("R4"));q.processEvents();w.grab().save(str(out/"9bitdo-studio-top.png"))
    w.select_button(BUTTONS.index("R3"));d=SequenceDialog(w,w.p[0][w.button]["codes"],35,True,w.assign);d.show();q.processEvents();d.grab().save(str(out/"9bitdo-studio-sequence.png"));d.reject();w.close()
if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument("--self-test",action="store_true");ap.add_argument("--smoke-ui",action="store_true");ap.add_argument("--capture-ui");a=ap.parse_args()
    if a.self_test:
        p=ff14_preset();assert decode(encode(p))==p
        print("9BitDo editor: preset and sequence codec OK")
    else:
        q=make_app()
        if a.smoke_ui:smoke(q)
        elif a.capture_ui:capture_ui(q,a.capture_ui)
        else:
            w=App();area=q.primaryScreen().availableGeometry();w.resize(max(w.minimumWidth(),min(1250,area.width()-12)),max(w.minimumHeight(),min(800,area.height()-36)));w.show();sys.exit(q.exec())



