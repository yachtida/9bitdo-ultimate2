"""Offline configuration UI. No device connection, flashing or live key injection."""
import json,tkinter as tk
from datetime import datetime
from tkinter import ttk,filedialog,messagebox
from pathlib import Path
from profile import *
KEYS={**{chr(65+i):4+i for i in range(26)},**{str((i+1)%10):30+i for i in range(10)},**{f"F{i+1}":58+i for i in range(12)},"Enter":40,"Escape":41,"Backspace":42,"Tab":43,"Space":44,"Minus":45,"Equal":46,"LeftBracket":47,"RightBracket":48,"Backslash":49,"Semicolon":51,"Quote":52,"Grave":53,"Comma":54,"Period":55,"Slash":56,"Right":79,"Left":80,"Down":81,"Up":82}
KEY_NAMES={v:k for k,v in KEYS.items()}
class App:
    def __init__(self,root):
        self.root=root;self.p=defaults();self.layer=0;self.button=0
        root.title("U2W Lab | オフライン設定");root.geometry("870x580")
        f=ttk.Frame(root,padding=16);f.pack(fill="both",expand=True)
        ttk.Label(f,text="Ultimate 2 Wireless   •   入力レイヤー設定",font=("TkDefaultFont",19)).pack(anchor="w")
        ttk.Label(f,text="実験版：書き込みは両カスタムFWと未使用の予約領域が必要です。").pack(anchor="w",pady=(4,12))
        controls=ttk.Frame(f);controls.pack(fill="x")
        self.tab=tk.StringVar(value=LAYERS[0])
        for l in LAYERS:ttk.Radiobutton(controls,text=l,variable=self.tab,value=l,command=self.switch).pack(side="left",padx=4)
        body=ttk.Frame(f);body.pack(fill="both",expand=True,pady=12)
        self.list=tk.Listbox(body,width=32,exportselection=False,font=("TkDefaultFont",11));self.list.pack(side="left",fill="y");self.list.bind("<<ListboxSelect>>",self.select)
        edit=ttk.Frame(body,padding=(16,0));edit.pack(side="left",fill="both",expand=True)
        self.title=ttk.Label(edit,text="",font=("TkDefaultFont",16));self.title.pack(anchor="w")
        self.kind=tk.StringVar();ttk.Label(edit,text="割り当ての種類").pack(anchor="w",pady=(12,2))
        ttk.Combobox(edit,textvariable=self.kind,values=KINDS,state="readonly").pack(fill="x")
        ttk.Label(edit,text="順番通り入力（Pad: RT, LT / Keyboard: 1, F2）").pack(anchor="w",pady=(12,2))
        self.codes=tk.StringVar();ttk.Entry(edit,textvariable=self.codes).pack(fill="x")
        ttk.Label(edit,text="押下間隔 (ms) — 複数Pad入力").pack(anchor="w",pady=(12,2))
        self.gap=tk.StringVar();ttk.Spinbox(edit,from_=1,to=255,textvariable=self.gap).pack(fill="x")
        ttk.Label(edit,text="キーボード修飾キー").pack(anchor="w",pady=(12,2))
        self.mods=[tk.BooleanVar() for _ in range(8)];row=ttk.Frame(edit);row.pack(fill="x")
        for i,n in enumerate(("LCtrl","LShift","LAlt","LWin","RCtrl","RShift","RAlt","RWin")):ttk.Checkbutton(row,text=n,variable=self.mods[i]).grid(row=i//4,column=i%4,sticky="w")
        ttk.Button(edit,text="割り当てを確定",command=self.apply).pack(anchor="e",pady=16)
        foot=ttk.Frame(f);foot.pack(fill="x");ttk.Button(foot,text="JSONを開く",command=self.load).pack(side="left")
        ttk.Button(foot,text="JSON保存",command=self.save).pack(side="left",padx=5)
        ttk.Button(foot,text="バイナリ出力",command=self.export).pack(side="left")
        ttk.Button(foot,text="本体保存",command=self.device_save).pack(side="right")
        ttk.Button(foot,text="本体読込",command=self.device_load).pack(side="right",padx=5)
        self.refresh()
    def desc(self,b):
        k=b["kind"];return " → ".join(BUTTONS[c] for c in b["codes"]) if k==2 else "+".join(KEY_NAMES.get(c,str(c)) for c in b["codes"]) if k==3 else KINDS[k]
    def refresh(self):
        self.list.delete(0,"end")
        for i,b in enumerate(self.p[self.layer]):self.list.insert("end",f"{BUTTONS[i]:<9} {self.desc(b)}")
        self.list.selection_set(self.button);self.load_binding()
    def switch(self):self.layer=LAYERS.index(self.tab.get());self.refresh()
    def select(self,_):
        s=self.list.curselection()
        if s:self.button=s[0];self.load_binding()
    def load_binding(self):
        b=self.p[self.layer][self.button];self.title.config(text=f"{LAYERS[self.layer]} / {BUTTONS[self.button]}");self.kind.set(KINDS[b["kind"]]);self.gap.set(b["gap"])
        self.codes.set(", ".join(BUTTONS[c] if b["kind"]==2 else KEY_NAMES.get(c,str(c)) for c in b["codes"]))
        for i,v in enumerate(self.mods):v.set(bool(b["mods"]&(1<<i)))
    def apply(self):
        try:
            k=KINDS.index(self.kind.get());tokens=[x.strip() for x in self.codes.get().split(",") if x.strip()]
            codes=[BUTTONS.index(x) for x in tokens] if k==2 else [KEYS[x] if x in KEYS else int(x,0) for x in tokens] if k==3 else []
            b={"kind":k,"codes":codes,"gap":int(self.gap.get()),"mods":sum(1<<i for i,v in enumerate(self.mods) if v.get()) if k==3 else 0}
            prev=self.p[self.layer][self.button];self.p[self.layer][self.button]=b
            try:validate(self.p)
            except Exception:self.p[self.layer][self.button]=prev;raise
            self.refresh()
        except Exception as e: messagebox.showerror("割り当てエラー",str(e))
    def load(self):
        if f:=filedialog.askopenfilename(filetypes=[("JSON","*.json")]):
            try:self.p=validate(json.loads(Path(f).read_text()));self.refresh()
            except Exception as e:messagebox.showerror("読込エラー",str(e))
    def save(self):
        if f:=filedialog.asksaveasfilename(defaultextension=".json"):Path(f).write_text(json.dumps(self.p,indent=2))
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
    root=tk.Tk();App(root);root.mainloop()
