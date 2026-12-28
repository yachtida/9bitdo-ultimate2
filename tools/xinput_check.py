"""Windows XInput read-only controller diagnostics. No key injection, no settings writes."""
from __future__ import annotations
import ctypes as C
from ctypes import wintypes as W
import csv,time,statistics,os
from pathlib import Path

class Gamepad(C.Structure):
    _fields_=[("buttons",W.WORD),("lt",W.BYTE),("rt",W.BYTE),("lx",C.c_int16),("ly",C.c_int16),("rx",C.c_int16),("ry",C.c_int16)]
class State(C.Structure):
    _fields_=[("packet",W.DWORD),("gamepad",Gamepad)]
def sampler(index,duration,get_state,clock=time.perf_counter,sleep=time.sleep):
    start=clock();rows=[]
    while clock()-start<duration:
        s=State();error=get_state(index,C.byref(s))
        now=clock()
        if error:raise RuntimeError(f"controller disconnected ({error})")
        g=s.gamepad
        rows.append((round((now-start)*1000,3),s.packet,g.buttons,g.lt,g.rt,g.lx,g.ly,g.rx,g.ry))
        sleep(.001)
    return rows
def stats(rows):
    if len(rows)<2:return {}
    gaps=[b[0]-a[0] for a,b in zip(rows,rows[1:])]
    out={"samples":len(rows),"median_sample_ms":round(statistics.median(gaps),2),"max_sample_ms":round(max(gaps),2)}
    for idx,name in ((3,"LT"),(4,"RT")):
        levels=[r[idx] for r in rows]
        edges=[(r[0],r[idx]>=30) for last,r in zip(rows,rows[1:]) if (last[idx]>=30)!=(r[idx]>=30)]
        rises=[t for t,v in edges if v];falls=[t for t,v in edges if not v]
        periods=[b-a for a,b in zip(rises,rises[1:])]
        out[name]={"min":min(levels),"max":max(levels),"rises":len(rises),"falls":len(falls),"hz_median":round(1000/statistics.median(periods),2) if periods and statistics.median(periods)>0 else None,"first_rise_ms":rises[0] if rises else None,"last_value":levels[-1]}
    # Unchanged stick samples can be ordinary hand pauses; do not call them a firmware freeze.
    for start,name in ((5,"LS"),(7,"RS")):
        longest=0;begin=0
        for i in range(1,len(rows)):
            if rows[i][start:start+2]!=rows[i-1][start:start+2]:begin=i
            elif abs(rows[i][start])+abs(rows[i][start+1])>5000:longest=max(longest,rows[i][0]-rows[begin][0])
        out[name+"_max_unchanged_noncenter_ms"]=round(longest,2)
    return out
def main():
    if os.name!="nt":raise RuntimeError("Windows only")
    dll=None
    for name in ("xinput1_4","xinput9_1_0"):
        try:dll=C.WinDLL(name);break
        except OSError:pass
    if not dll:raise RuntimeError("XInput DLL not found")
    get=dll.XInputGetState;get.argtypes=[W.DWORD,C.POINTER(State)];get.restype=W.DWORD
    connected=[i for i in range(4) if get(i,C.byref(State()))==0]
    if not connected:raise RuntimeError("XInputコントローラーが見つかりません")
    if len(connected)>1:
        print(f"接続中 Index: {connected}");i=int(input("検査対象の番号: "))
        if i not in connected:raise RuntimeError("無効な番号")
    else:i=connected[0]
    print(f"XInput {i} / 読み取り専用。設定は変えません。FF14を閉じて検査してください。")
    steps=[
        ("LT_TURBO","純正設定でLT連射を有効にし、開始後LTを3秒ほど押し続け、終了前に離す。"),
        ("RT_TURBO","LT連射を解除しRT連射を有効に。開始後RTを3秒ほど押し続け、終了前に離す。"),
        ("LT_RT","連射を両方解除。LTを押して保持、続けてRTを押して保持、最後に両方離す。"),
        ("RT_LT","RTを押して保持、続けてLTを押して保持、最後に両方離す。"),
        ("STICKS","左右のスティックを両方向へ一定速度で回してから離す。")
    ]
    data=[];summary=[]
    # Improve software sampling, and always restore timer resolution.
    timer=C.WinDLL("winmm");timer.timeBeginPeriod(1)
    try:
        for tag,desc in steps:
            print("\n"+desc);choice=input("Enterで5秒測定、sでスキップ: ").strip().lower()
            if choice=="s":continue
            print("測定中…");rows=sampler(i,5,get)
            d=stats(rows);data.extend((tag,*r) for r in rows)
            summary.append(f"{tag}: {d}");print(f"LT {d['LT']}\nRT {d['RT']}")
    finally:timer.timeEndPeriod(1)
    name=Path.cwd()/f"xinput-check-{time.strftime('%Y%m%d-%H%M%S')}"
    with name.with_suffix(".csv").open("x",newline="") as f:
        w=csv.writer(f);w.writerow(["test","time_ms","packet","buttons","LT","RT","LX","LY","RX","RY"]);w.writerows(data)
    name.with_suffix(".txt").write_text("\n".join(summary),encoding="utf-8")
    print(f"測定結果: {name.name}.txt / .csv\nXInputの観測値のみ。時間差やスティック静止だけで故障とは判断しません。")
if __name__=="__main__":
    try:main()
    except Exception as e:print(f"ERROR: {e}")
    input("Enterで終了: ")
