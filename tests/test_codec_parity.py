"""Property-style C/Python compatibility checks, no device access."""
import ctypes as C,random,subprocess,sys,tempfile
from pathlib import Path
sys.path.insert(0,"config")
from profile import *
class B(C.Structure):
    _fields_=[("kind",C.c_uint8),("length",C.c_uint8),("gap",C.c_uint8),("mods",C.c_uint8),("codes",C.c_uint8*16)]
assert C.sizeof(B)==20
r=random.Random(93072)
with tempfile.TemporaryDirectory() as d:
    lib=Path(d)/"remap.so"
    subprocess.run(["gcc","-std=c11","-Wall","-Wextra","-Werror","-shared","-fPIC","core/remap.c","-o",str(lib)],check=True)
    v=C.CDLL(str(lib)).binding_valid;v.argtypes=[C.POINTER(B),C.c_uint8,C.c_uint8];v.restype=C.c_bool
    cases=[]
    ordered=defaults()
    ordered[0][BUTTONS.index("R3")]=seq(["+RT","+LT"],guard=True)
    ordered[0][BUTTONS.index("L3")]=seq(["+LT","+RT"],guard=True)
    for p in (defaults(),ff14_preset(),ordered):
        for l,row in enumerate(p):
            for i,b in enumerate(row):cases.append((l,i,b))
    ops=list(PAD)+[PAD_UP+k for k in PAD]+list(range(KEY_DOWN,WAIT+1))
    for _ in range(5000):
        l=r.randrange(4);i=r.randrange(22);k=r.choice([2,3,4,5,6,6,6,6,7])
        c=[r.choice(ops) for _ in range(r.randrange(17))]
        cases.append((l,i,{"kind":k,"codes":c,"gap":r.randrange(256),"mods":r.choice([0,1,2,4,255])}))
    for l,i,b in cases:
        c=b["codes"];bb=B(b["kind"],len(c),b["gap"],b["mods"],(C.c_uint8*16)(*c))
        p=defaults();p[l][i]=b
        try:validate(p);py=True
        except ValueError:py=False
        assert bool(v(C.byref(bb),l,i))==py,(l,i,b,py)
print(f"C/Python codec parity: {len(cases)} matching validation cases")

