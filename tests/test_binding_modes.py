import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"config"))
from profile import *
from binding_modes import *

def roundtrip(b):
    p=defaults();p[0][9]=b
    assert decode(encode(p))==p
    opts=project(b)
    m=opts.pop("mode")
    if m!="advanced":
        assert compile_mode(m,gap=b["gap"],mods=b["mods"] if b["kind"]==3 else 0,
                            guard=b["kind"]==SEQ and bool(b["mods"]&SEQ_GUARD_FACE),**opts)==b
for i in sorted(PAD):
    roundtrip(compile_mode("normal",("pad",i)))
    for j in sorted(PAD-{i}):
        roundtrip(compile_mode("combo",("pad",i),j))
        roundtrip(compile_mode("combo",("pad",i),j,1,legacy=True))
    for hold in (True,False):
        roundtrip(compile_mode("double",("pad",i),hold=hold))
        roundtrip(compile_mode("double",("pad",i),gap=100,hold=hold,guard=i in (6,7)))
for key in (4,58,164):
    roundtrip(compile_mode("keyboard",("key",key),mods=1))
    for hold in (True,False):roundtrip(compile_mode("double",("key",key),hold=hold))
roundtrip(compile_mode("keyboard",("key",None),mods=2))
for layer in (4,5):roundtrip(compile_mode("layer",layer))
roundtrip(compile_mode("disabled"))
for profile in (defaults(),ff14_preset()):
    for layer in profile:
        for b in layer:
            p=project(b)
            if p["mode"] not in ("inherit","advanced"):
                roundtrip(b)
assert project(seq(["+RT","wait:50","-RT","+RT"]))["mode"]=="advanced"
assert project({"kind":3,"codes":[4,5],"gap":35,"mods":0})["mode"]=="advanced"
try:compile_mode("combo",("pad",6),6);raise AssertionError("duplicate button accepted")
except ValueError:pass
print("Mode projections: exact firmware binding roundtrip, ordered hold, double-tap and release passed")

