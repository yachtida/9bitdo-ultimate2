"""Human-facing projections of the existing, unchanged firmware binding grammar."""
from profile import *

MODES=(
    ("normal","通常","ボタンをそのまま保持"),
    ("combo","同時押し","指定した順番で押し、両方を保持"),
    ("double","ダブルタップ","指定した入力を2回押す"),
    ("keyboard","キーボード","PCキーと修飾キーを保持"),
    ("layer","レイヤー","押している間だけ別レイヤー"),
    ("disabled","無効","入力を送信しない"),
    ("inherit","継承","通常レイヤーの設定を使用"),
    ("advanced","詳細設定","複雑な組み合わせを個別に編集"),
)
MODE_LABELS={m:label for m,label,_ in MODES}

def project(b):
    """Classify only exactly representable bindings; other bindings stay advanced."""
    k,c=b["kind"],b["codes"]
    if k in (0,1):return {"mode":"inherit" if k==0 else "disabled"}
    if k in (4,5):return {"mode":"layer","target":k}
    if k==2 and len(c)==1:return {"mode":"normal","target":("pad",c[0])}
    if k==2 and len(c)==2:return {"mode":"combo","target":("pad",c[0]),"second":c[1],"legacy":True}
    if k==3 and len(c)<=1:return {"mode":"keyboard","target":("key",c[0] if c else None)}
    if k==SEQ:
        if len(c)==2 and all(x in PAD for x in c) and c[0]!=c[1]:
            return {"mode":"combo","target":("pad",c[0]),"second":c[1]}
        if len(c) in (3,4) and c[0] in PAD and c==[c[0],PAD_UP+c[0],c[0]]+([PAD_UP+c[0]] if len(c)==4 else []):
            return {"mode":"double","target":("pad",c[0]),"hold":len(c)==3}
        if len(c) in (6,8) and c==[KEY_DOWN,c[1],KEY_UP,c[1],KEY_DOWN,c[1]]+([KEY_UP,c[1]] if len(c)==8 else []):
            return {"mode":"double","target":("key",c[1]),"hold":len(c)==6}
    return {"mode":"advanced"}

def compile_mode(mode,target=None,second=None,gap=35,mods=0,guard=False,legacy=False,hold=True):
    """Compile familiar modes to existing bytes, without introducing firmware modes."""
    if mode=="normal":
        if target[0]!="pad" or target[1] not in PAD:raise ValueError("出力ボタンを選択してください")
        return {"kind":2,"codes":[target[1]],"gap":gap,"mods":0}
    if mode=="combo":
        if target[0]!="pad" or target[1] not in PAD or second not in PAD or second==target[1]:
            raise ValueError("1番目と2番目には異なるボタンを選択してください")
        if legacy and not guard:
            return {"kind":2,"codes":[target[1],second],"gap":gap,"mods":0}
        return seq(["+"+BUTTONS[target[1]],"+"+BUTTONS[second]],gap,guard)
    if mode=="double":
        typ,key=target
        if typ=="pad":name=BUTTONS[key]
        else:name="K:"+KEY_NAMES.get(key,str(key))
        return seq(["+"+name,"-"+name,"+"+name]+([] if hold else ["-"+name]),gap,guard)
    if mode=="keyboard":
        if target[0]!="key":raise ValueError("キーを選択してください")
        if target[1] is None and not mods:raise ValueError("キーまたは修飾キーを選択してください")
        return {"kind":3,"codes":[] if target[1] is None else [target[1]],"gap":gap,"mods":mods}
    if mode in ("layer","inherit","disabled"):
        k=target if mode=="layer" else 0 if mode=="inherit" else 1
        return {"kind":k,"codes":[],"gap":gap,"mods":0}
    raise ValueError("詳細な割り当てを直接編集してください")

def output_name(target):
    typ,key=target
    if typ=="pad":return BUTTONS[key]
    return KEY_NAMES.get(key,str(key)) if key is not None else "修飾キーのみ"

def mode_summary(b):
    p=project(b);m=p["mode"]
    if m=="normal":return output_name(p["target"])
    if m=="combo":return f"{output_name(p['target'])} → {BUTTONS[p['second']]} 保持"
    if m=="double":return f"{output_name(p['target'])} ×2"+(" 保持" if p.get("hold",True) else "")
    return None
