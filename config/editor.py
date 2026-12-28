"""9BitDo profile editor, offline and guarded optional settings transport.
Never flashes firmware or injects live OS input."""
import json,tkinter as tk
from datetime import datetime
from tkinter import ttk,filedialog,messagebox
from pathlib import Path
from profile import *

class SequenceDialog:
    def __init__(self,parent,codes,gap,guard,on_accept):
        self.window=tk.Toplevel(parent);self.window.title("入力シーケンス編集")
        self.window.transient(parent);self.window.grab_set();self.window.geometry("620x520")
        self.on_accept=on_accept
        f=ttk.Frame(self.window,padding=14);f.pack(fill="both",expand=True)
        ttk.Label(f,text="押下・解放・待機を順序どおり登録",font=("TkDefaultFont",15)).pack(anchor="w")
        ttk.Label(f,text="最後の入力状態は物理ボタンを離すまで維持します。ループしません。").pack(anchor="w",pady=6)
        row=ttk.Frame(f);row.pack(fill="x",pady=6)
        self.gap=tk.StringVar(value=str(gap));ttk.Label(row,text="既定の間隔 (10–255 ms)").pack(side="left")
        ttk.Spinbox(row,from_=10,to=255,textvariable=self.gap,width=7).pack(side="left",padx=8)
        self.guard=tk.BooleanVar(value=guard);ttk.Checkbutton(f,text="XHB誤爆防止（切替完了までABXY/十字入力は取り消す）",variable=self.guard,command=self.summary).pack(anchor="w")
        self.steps=tk.Listbox(f,exportselection=False,height=10);self.steps.pack(fill="both",expand=True)
        for step in format_sequence(codes):self.steps.insert("end",step)
        edit=ttk.Frame(f);edit.pack(fill="x",pady=6)
        self.op=tk.StringVar(value="Pad押下");self.arg=tk.StringVar()
        kinds=("Pad押下","Pad解放","キー押下","キー解放","修飾キー押下","修飾キー解放","待機")
        c=ttk.Combobox(edit,textvariable=self.op,values=kinds,state="readonly",width=16);c.pack(side="left")
        self.argbox=ttk.Combobox(edit,textvariable=self.arg,width=14,state="readonly");self.argbox.pack(side="left",padx=5)
        c.bind("<<ComboboxSelected>>",lambda _:self.args());self.args()
        ttk.Button(edit,text="追加",command=self.add).pack(side="left")
        for caption,cmd in (("↑",lambda:self.move(-1)),("↓",lambda:self.move(1)),("削除",self.remove)):
            ttk.Button(edit,text=caption,command=cmd,width=5).pack(side="left",padx=2)
        quick=ttk.Frame(f);quick.pack(fill="x",pady=5)
        for caption,tokens in (("RT×2保持",["+RT","-RT","+RT"]),("LT×2保持",["+LT","-LT","+LT"]),
                               ("RT→LT",["+RT","+LT"]),("LT→RT",["+LT","+RT"])):
            ttk.Button(quick,text=caption,command=lambda t=tokens:self.replace(t)).pack(side="left",padx=2)
        self.preview=ttk.Label(f,text="");self.preview.pack(anchor="w",pady=5)
        ttk.Button(f,text="適用",command=self.accept).pack(anchor="e");self.gap.trace_add("write",lambda *_:self.summary());self.summary()
    def args(self):
        op=self.op.get()
        vals=[BUTTONS[i] for i in sorted(PAD)] if op.startswith("Pad") else list(KEYS) if op.startswith("キー") else list(MOD_NAMES) if op.startswith("修飾") else ["10","20","35","50","80","100","150","200","255"]
        self.argbox.configure(values=vals,state="normal" if op=="待機" else "readonly")
        self.arg.set(vals[0])
    def values(self):return list(self.steps.get(0,"end"))
    def summary(self):
        try:
            c=parse_sequence(self.values());validate_sequence(c,int(self.gap.get()),SEQ_GUARD_FACE if self.guard.get() else 0)
            self.preview.configure(text=f"{len(c)}/16バイト • 最終状態保持")
        except Exception as e:self.preview.configure(text=str(e))
    def add(self):
        op=self.op.get();a=self.arg.get()
        prefix="+" if op.endswith("押下") else "-"
        token="wait:"+a if op=="待機" else prefix+("K:" if op.startswith("キー") else "M:" if op.startswith("修飾") else "")+a
        try:parse_sequence([token])
        except Exception as e:messagebox.showerror("入力エラー",str(e),parent=self.window);return
        self.steps.insert("end",token);self.summary()
    def replace(self,tokens):
        self.steps.delete(0,"end")
        for token in tokens:self.steps.insert("end",token)
        self.summary()
    def move(self,d):
        selected=self.steps.curselection()
        if not selected:return
        i=selected[0];j=i+d
        if not 0<=j<self.steps.size():return
        s=self.steps.get(i);self.steps.delete(i);self.steps.insert(j,s);self.steps.selection_set(j);self.summary()
    def remove(self):
        if s:=self.steps.curselection():self.steps.delete(s[0]);self.summary()
    def accept(self):
        try:
            b=seq(self.values(),int(self.gap.get()),self.guard.get());self.on_accept(b);self.window.destroy()
        except Exception as e:messagebox.showerror("シーケンスエラー",str(e),parent=self.window)

class App:
    def __init__(self,root):
        self.root=root;self.p=defaults();self.layer=0;self.button=0
        root.title("9BitDo Ultimate 2 | 入力レイヤー設定");root.geometry("960x720");root.minsize(850,600)
        f=ttk.Frame(root,padding=16);f.pack(fill="both",expand=True)
        ttk.Label(f,text="9BitDo Ultimate 2 Wireless",font=("TkDefaultFont",20)).pack(anchor="w")
        ttk.Label(f,text="本体保存には対応する実験版ファームが必要。ファーム書き換え機能はありません。").pack(anchor="w",pady=(4,9))
        controls=ttk.Frame(f);controls.pack(fill="x")
        self.tab=tk.StringVar(value=LAYERS[0])
        for l in LAYERS:ttk.Radiobutton(controls,text=l,variable=self.tab,value=l,command=self.switch).pack(side="left",padx=4)
        ttk.Button(controls,text="FF14 初期配置",command=lambda:self.preset(False)).pack(side="right")
        ttk.Button(controls,text="FF14 L3/R3拡張配置",command=lambda:self.preset(True)).pack(side="right",padx=5)
        body=ttk.Frame(f);body.pack(fill="both",expand=True,pady=10)
        listings=ttk.Frame(body);listings.pack(side="left",fill="y")
        self.list=tk.Listbox(listings,width=36,exportselection=False,font=("TkDefaultFont",11));self.list.pack(side="left",fill="y");self.list.bind("<<ListboxSelect>>",self.select)
        scroll=ttk.Scrollbar(listings,command=self.list.yview);scroll.pack(side="right",fill="y");self.list.configure(yscrollcommand=scroll.set)
        edit=ttk.Frame(body,padding=(16,0));edit.pack(side="left",fill="both",expand=True)
        self.title=ttk.Label(edit,text="",font=("TkDefaultFont",16));self.title.pack(anchor="w")
        self.kind=tk.StringVar();ttk.Label(edit,text="割り当ての種類").pack(anchor="w",pady=(12,2))
        ttk.Combobox(edit,textvariable=self.kind,values=KINDS,state="readonly").pack(fill="x")
        ttk.Label(edit,text="Pad: RT, LT / Keyboard: 1, F2 / Sequence: +RT, -RT, +RT").pack(anchor="w",pady=(12,2))
        self.codes=tk.StringVar();ttk.Entry(edit,textvariable=self.codes).pack(fill="x")
        ttk.Button(edit,text="入力シーケンスを編集…",command=self.sequence_dialog).pack(anchor="w",pady=6)
        ttk.Label(edit,text="押下間隔 (ms)  •  シーケンスの最短間隔10ms").pack(anchor="w",pady=(8,2))
        self.gap=tk.StringVar();ttk.Spinbox(edit,from_=1,to=255,textvariable=self.gap).pack(fill="x")
        ttk.Label(edit,text="キーボード修飾キー（Keyboard chord用）").pack(anchor="w",pady=(12,2))
        self.guard=tk.BooleanVar();ttk.Checkbutton(edit,text="シーケンス: XHB誤爆防止",variable=self.guard).pack(anchor="w")
        self.mods=[tk.BooleanVar() for _ in range(8)];row=ttk.Frame(edit);row.pack(fill="x")
        for i,n in enumerate(MOD_NAMES):ttk.Checkbutton(row,text=n,variable=self.mods[i]).grid(row=i//4,column=i%4,sticky="w")
        ttk.Button(edit,text="割り当てを確定",command=self.apply).pack(anchor="e",pady=12)
        self.info=ttk.Label(edit,text="",wraplength=500,justify="left");self.info.pack(anchor="w")
        foot=ttk.Frame(f);foot.pack(fill="x");ttk.Button(foot,text="JSONを開く",command=self.load).pack(side="left")
        ttk.Button(foot,text="JSON保存",command=self.save).pack(side="left",padx=5)
        ttk.Button(foot,text="バイナリ出力",command=self.export).pack(side="left")
        ttk.Button(foot,text="入力確認",command=self.monitor).pack(side="left",padx=5)
        ttk.Button(foot,text="本体保存",command=self.device_save).pack(side="right")
        ttk.Button(foot,text="本体読込",command=self.device_load).pack(side="right",padx=5)
        self.refresh()
    def desc(self,b):
        k=b["kind"]
        if k==2:return " → ".join(BUTTONS[c] for c in b["codes"])
        if k==3:return "+".join([n for i,n in enumerate(MOD_NAMES) if b["mods"]&(1<<i)]+[KEY_NAMES.get(c,str(c)) for c in b["codes"]])
        if k==SEQ:return " ".join(format_sequence(b["codes"]))+" [保持]"
        return KINDS[k]
    def refresh(self):
        self.list.delete(0,"end")
        for i,b in enumerate(self.p[self.layer]):self.list.insert("end",f"{BUTTONS[i]:<9} {self.desc(b)}")
        self.list.selection_set(self.button);self.list.see(self.button);self.load_binding()
    def switch(self):self.layer=LAYERS.index(self.tab.get());self.refresh()
    def select(self,_):
        s=self.list.curselection()
        if s:self.button=s[0];self.load_binding()
    def load_binding(self):
        b=self.p[self.layer][self.button];self.title.config(text=f"{LAYERS[self.layer]} / {BUTTONS[self.button]}");self.kind.set(KINDS[b["kind"]]);self.gap.set(b["gap"])
        self.codes.set(", ".join(format_sequence(b["codes"]) if b["kind"]==SEQ else [BUTTONS[c] if b["kind"]==2 else KEY_NAMES.get(c,str(c)) for c in b["codes"]]))
        for i,v in enumerate(self.mods):v.set(bool(b["mods"]&(1<<i)))
        self.guard.set(b["kind"]==SEQ and bool(b["mods"]&SEQ_GUARD_FACE))
        self.info.configure(text="FF14: PL=Ctrl、PR=Alt、PL+PR=Shift。ゲーム側でホットバー1〜8のキーを割り当て、ダイレクトチャットをOFF。L3/R3の通常機能が必要なら個別に再割り当て。")
    def assign(self,b):
        prev=self.p[self.layer][self.button];self.p[self.layer][self.button]=b
        try:validate(self.p)
        except Exception:self.p[self.layer][self.button]=prev;raise
        self.refresh()
    def apply(self):
        try:
            k=KINDS.index(self.kind.get());tokens=[x.strip() for x in self.codes.get().split(",") if x.strip()]
            codes=[BUTTONS.index(x) for x in tokens] if k==2 else [KEYS[x] if x in KEYS else int(x,0) for x in tokens] if k==3 else parse_sequence(tokens) if k==SEQ else []
            b={"kind":k,"codes":codes,"gap":int(self.gap.get()),"mods":sum(1<<i for i,v in enumerate(self.mods) if v.get()) if k==3 else SEQ_GUARD_FACE if k==SEQ and self.guard.get() else 0}
            self.assign(b)
        except Exception as e: messagebox.showerror("割り当てエラー",str(e))
    def sequence_dialog(self):
        try:
            b=self.p[self.layer][self.button];c=b["codes"] if b["kind"]==SEQ else []
            SequenceDialog(self.root,c,max(10,b["gap"]),self.guard.get(),self.assign)
        except Exception as e:messagebox.showerror("シーケンス編集",str(e))
    def preset(self,swap):
        if messagebox.askyesno("FF14プリセット","現在の編集内容をFF14向け初期配置に置き換えますか？"):
            self.p=ff14_preset(swap);self.refresh()
    def load(self):
        if f:=filedialog.askopenfilename(filetypes=[("JSON","*.json")]):
            try:self.p=validate(json.loads(Path(f).read_text()));self.refresh()
            except Exception as e:messagebox.showerror("読込エラー",str(e))
    def save(self):
        if f:=filedialog.asksaveasfilename(defaultextension=".json"):Path(f).write_text(json.dumps(self.p,indent=2))
    def monitor(self):
        try:
            from monitor import Monitor
            Monitor(self.root)
        except Exception as e:messagebox.showerror("入力確認",str(e))
    def device_load(self):
        try:
            from device import Device
            d=Device()
            try:self.p=d.read_profile();self.refresh()
            finally:d.close()
        except Exception as e:messagebox.showerror("本体の読込",str(e))
    def device_save(self):
        if not messagebox.askyesno("本体保存","実験版です。未使用の純正プロファイル3・マクロ4の領域に保存します。ファームウェアは書き換えません。保存前にバックアップします。続けますか？"):return
        f=filedialog.asksaveasfilename(defaultextension=".bin",initialfile=f"9bitdo-slot-backup-{datetime.now():%Y%m%d-%H%M%S}.bin")
        if not f:return
        try:
            from device import Device
            d=Device()
            try:d.save(self.p,Path(f))
            finally:d.close()
            messagebox.showinfo("本体保存","保存内容を読み直して一致を確認しました。")
        except Exception as e:messagebox.showerror("本体保存",str(e))
    def export(self):
        if f:=filedialog.asksaveasfilename(defaultextension=".u2wl"):Path(f).write_bytes(encode(self.p))
if __name__=="__main__":
    import argparse
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument("--self-test",action="store_true");ap.add_argument("--smoke-ui",action="store_true");a=ap.parse_args()
    if a.self_test:
        for swap in (False,True):
            p=ff14_preset(swap);assert decode(encode(p))==p
        print("9BitDo editor: FF14 presets, sequence codec OK")
    elif a.smoke_ui:
        root=tk.Tk()
        try:
            app=App(root);root.update()
            app.p=ff14_preset();app.button=BUTTONS.index("R3");app.refresh()
            root.update();assert app.kind.get()==KINDS[SEQ] and app.guard.get()
            d=SequenceDialog(root,app.p[0][app.button]["codes"],35,True,app.assign)
            root.update();d.replace(["+RT","-RT","+RT"]);d.accept();root.update()
            assert app.p[0][app.button]==seq(["+RT","-RT","+RT"],guard=True)
            app.tab.set("PL");app.switch();root.update()
            assert app.layer==1
        finally:root.destroy()
    else:
        root=tk.Tk();App(root);root.mainloop()
