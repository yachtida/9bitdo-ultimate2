import sys
from pathlib import Path
sys.path.insert(0,"config")
from profile import *
p=defaults()
p[0][18]={"kind":4,"codes":[],"gap":35,"mods":0}
p[1][0]={"kind":3,"codes":[30],"gap":35,"mods":2}
p[0][19]={"kind":2,"codes":[7,6],"gap":35,"mods":0}
r=encode(p)
assert decode(r)==p
try:decode(r[:-1]+bytes([r[-1]^1]))
except ValueError:pass
else:raise AssertionError("checksum accepted")
p[0][19]["codes"]=[6,6]
try:encode(p)
except ValueError:pass
else:raise AssertionError("duplicate accepted")
print("profile codec: round-trip, CRC rejection, invalid mapping rejection passed")
for swap in (False,True):
    q=ff14_preset(swap)
    assert len(encode(q))==1772 and decode(encode(q))==q
    trigger_sources=["L3","R3","L4","R4"]
    assert len([b for b in q[0] if b["kind"]==SEQ])==4
    assert sum(b["kind"]==3 for l in q[1:] for b in l)==24
    assert format_sequence(q[0][BUTTONS.index("L4" if swap else "L3")]["codes"])==["+LT","-LT","+LT"]
    for b in trigger_sources:assert q[0][BUTTONS.index(b)]["mods"]==SEQ_GUARD_FACE
sample=json.loads(Path("samples/FF14.json").read_text(encoding="utf-8"))
assert sample==ff14_preset(True)
assert decode(encode(sample))==sample
for name,trigger in (("L4","LT"),("R4","RT")):
    b=sample[0][BUTTONS.index(name)]
    assert b==seq(["+"+trigger,"-"+trigger,"+"+trigger],gap=10,guard=True)
for name,first,last in (("L3","LT","RT"),("R3","RT","LT")):
    assert sample[0][BUTTONS.index(name)]==seq(["+"+first,"+"+last],guard=True)
assert sample[0][BUTTONS.index("PL")]["kind"]==4
assert sample[0][BUTTONS.index("PR")]["kind"]==5
for layer,mods in ((1,1),(2,4),(3,2)):
    for i,name in enumerate(("A","B","X","Y","Up","Down","Left","Right"),1):
        assert sample[layer][BUTTONS.index(name)]=={"kind":3,"codes":[KEYS[str(i)]],"gap":35,"mods":mods}
tokens=["+M:LCtrl","+K:1","wait:50","-K:1","-M:LCtrl","+RT","-RT","+RT"]
assert format_sequence(parse_sequence(tokens))==tokens
q=defaults();q[0][BUTTONS.index("LB")]={"kind":4,"codes":[],"gap":35,"mods":0};validate(q)
for bad in [
    (["-RT"],35,False),(["+RT","+RT"],35,False),(["+RT","wait:50"],35,False),
    (["+RT","wait:1","-RT"],35,False),(["+K:1"],35,True),(["+RT"],9,False)
]:
    try:seq(bad[0],bad[1],bad[2])
    except ValueError:pass
    else:raise AssertionError(bad)
# Backward-compatible import of old profile, but never a new sequence under v1 header.
old=bytearray(encode(defaults()));old[4:6]=b"\x01\x00";assert decode(old)==defaults()
old=bytearray(encode(ff14_preset()));old[4:6]=b"\x01\x00"
try:decode(old)
except ValueError:pass
else:raise AssertionError("version mismatch")
print("sequence codec: presets, 72-slot maps, syntax, bounds and backwards compatibility passed")

