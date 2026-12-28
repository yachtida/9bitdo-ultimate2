"""Read-only diagnostic window. Keyboard events only while this window has focus.
No global keyboard hook, injection, settings write, or firmware operation."""
import ctypes as C
import os,time,tkinter as tk
from tkinter import ttk
class Gamepad(C.Structure):
    _fields_=[("buttons",C.c_uint16),("lt",C.c_uint8),("rt",C.c_uint8),
              ("lx",C.c_int16),("ly",C.c_int16),("rx",C.c_int16),("ry",C.c_int16)]
class State(C.Structure):
    _fields_=[("packet",C.c_uint32),("gamepad",Gamepad)]
BUTTONS=((1,"Up"),(2,"Down"),(4,"Left"),(8,"Right"),(16,"Start"),(32,"Select"),
         (64,"L3"),(128,"R3"),(256,"LB"),(512,"RB"),(4096,"A"),(8192,"B"),(16384,"X"),(32768,"Y"))
def snapshot(g):
    held=[name for bit,name in BUTTONS if g.buttons&bit]
    if g.lt>=30:held.append("LT")
    if g.rt>=30:held.append("RT")
    return tuple(held)
class Monitor:
    def __init__(self,parent):
        if os.name!="nt":raise RuntimeError("XInput入力確認はWindows専用です。")
        for name in ("xinput1_4","xinput9_1_0"):
            try:self.dll=C.WinDLL(name);break
            except OSError:pass
        else:raise RuntimeError("XInput DLLがありません")
        self.get=self.dll.XInputGetState
        self.get.argtypes=[C.c_uint32,C.POINTER(State)];self.get.restype=C.c_uint32
        self.window=tk.Toplevel(parent);self.window.title("入力確認（読み取り専用）")
        self.window.geometry("650x480");self.window.transient(parent)
        self.window.protocol("WM_DELETE_WINDOW",self.close)
        f=ttk.Frame(self.window,padding=12);f.pack(fill="both",expand=True)
        ttk.Label(f,text="入力確認 • FF14を閉じ、このウィンドウにフォーカス",font=("TkDefaultFont",13)).pack(anchor="w")
        row=ttk.Frame(f);row.pack(fill="x")
        ttk.Label(row,text="XInput Index").pack(side="left")
        self.index=tk.StringVar(value=str(next((i for i in range(4) if self.get(i,C.byref(State()))==0),0)))
        sel=ttk.Combobox(row,textvariable=self.index,values=("0","1","2","3"),state="readonly",width=3);sel.pack(side="left")
        sel.bind("<<ComboboxSelected>>",self.change)
        self.readout=ttk.Label(f,text="");self.readout.pack(anchor="w",pady=6)
        self.keyview=ttk.Label(f,text="Keyboard: —");self.keyview.pack(anchor="w")
        self.log=tk.Listbox(f,exportselection=False);self.log.pack(fill="both",expand=True,pady=6)
        ttk.Button(f,text="履歴クリア",command=lambda:self.log.delete(0,"end")).pack(anchor="e")
        ttk.Label(f,text="10ms目安の画面更新。正確なポーリング遅延測定ではありません。").pack(anchor="w")
        self.held=set();self.last=None;self.start=time.monotonic();self.timer=None
        self.window.bind("<KeyPress>",self.key_down);self.window.bind("<KeyRelease>",self.key_up)
        self.window.bind("<FocusOut>",self.focus_out)
        self.window.focus_set();self.poll()
    def emit(self,s):
        self.log.insert("end",f"{(time.monotonic()-self.start)*1000:8.1f} ms  {s}")
        if self.log.size()>200:self.log.delete(0)
        self.log.see("end")
    def change(self,_):self.last=None
    def key_down(self,e):
        if e.keysym not in self.held:self.held.add(e.keysym);self.emit("Keyboard +"+e.keysym)
        self.keyview.configure(text="Keyboard: "+", ".join(sorted(self.held)));return "break"
    def key_up(self,e):
        if e.keysym in self.held:self.held.remove(e.keysym);self.emit("Keyboard -"+e.keysym)
        self.keyview.configure(text="Keyboard: "+", ".join(sorted(self.held)));return "break"
    def focus_out(self,_):
        if self.held:self.held.clear();self.keyview.configure(text="Keyboard: (focus lost)");self.emit("Keyboard focus lost; no release assertion")
    def poll(self):
        s=State();err=self.get(int(self.index.get()),C.byref(s))
        if err:
            if self.last!="disconnected":self.emit("XInput disconnected")
            self.last="disconnected";self.readout.configure(text="XInput: 未接続")
        else:
            g=s.gamepad;held=snapshot(g)
            if held!=self.last:self.emit("XInput: "+(" + ".join(held) or "neutral"));self.last=held
            self.readout.configure(text=f"LT {g.lt:3} / RT {g.rt:3}  |  LS {g.lx:6},{g.ly:6}  RS {g.rx:6},{g.ry:6}")
        self.timer=self.window.after(10,self.poll)
    def close(self):
        if self.timer is not None:self.window.after_cancel(self.timer)
        self.window.destroy()
