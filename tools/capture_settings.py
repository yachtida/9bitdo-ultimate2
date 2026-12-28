"""Capture actual Tk windows on an isolated Windows runner; no controller access."""
import sys,time,ctypes as C,tkinter as tk
from pathlib import Path
from ctypes import wintypes as W
from PIL import ImageGrab
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"config"))
from editor import App,SequenceDialog
from profile import ff14_preset,BUTTONS
out=Path("screenshots");out.mkdir(exist_ok=True)
u=C.WinDLL("user32",use_last_error=True)
u.GetAncestor.argtypes=[W.HWND,W.UINT];u.GetAncestor.restype=W.HWND
def shot(w,name):
    w.update_idletasks();w.update();w.lift();w.update()
    time.sleep(.6)
    hwnd=u.GetAncestor(w.winfo_id(),2)
    img=ImageGrab.grab(window=hwnd)
    if img.width<200 or img.height<200 or min(img.convert("L").getextrema())==max(img.convert("L").getextrema()):
        x,y=w.winfo_rootx(),w.winfo_rooty()
        img=ImageGrab.grab(bbox=(x,y,x+w.winfo_width(),y+w.winfo_height()))
    if img.width<200 or img.height<200 or img.convert("L").getextrema()[0]==img.convert("L").getextrema()[1]:
        raise RuntimeError("window screenshot empty")
    img.save(out/name)
r=tk.Tk()
try:
    app=App(r);r.geometry("960x720+8+8");app.p=ff14_preset()
    app.button=BUTTONS.index("R3");app.refresh()
    shot(r,"9bitdo-normal.png")
    app.tab.set("PL");app.switch();app.button=BUTTONS.index("A");app.refresh()
    shot(r,"9bitdo-pl.png")
    app.tab.set("Normal");app.switch();app.button=BUTTONS.index("R3");app.refresh()
    b=app.p[0][app.button];d=SequenceDialog(r,b["codes"],b["gap"],True,app.assign)
    d.window.geometry("620x520+30+40")
    shot(d.window,"9bitdo-sequence.png")
finally:r.destroy()
