"""Verify the exact compiled whitelist extension and both original branches."""
import sys,struct
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from receiver_candidate import CANDIDATE
from receiver_candidate_v1 import CANDIDATE as V1
tail=bytes.fromhex(CANDIDATE["tail"])
old=bytes.fromhex(V1["tail"])
assert len(tail)==488 and len(old)==468 and tail.startswith(old)
assert {k:v for k,v in CANDIDATE["hooks"].items() if k!="hook_vendor"}==V1["hooks"]
assert CANDIDATE["hooks"]["hook_vendor"]["offset"]==0x731a
# Pinned objdump-verified code at c31a -> efd4. The ten 16-bit
# instructions compare 19 and 0x9b00 and return to c31e or c326.
assert CANDIDATE["hooks"]["hook_vendor"]["replacement"]=="02905b9e"
assert tail[len(old):]==bytes.fromhex("13ab06c09ba212f2930202c0720608b210077007")
# Interpret the actual 16-bit stub. Incoming r0/r1 arguments and r3 command
# are never modified. LR is the call's return PC.
code=struct.unpack("<10H",tail[len(old):])
def accepts(v):
    r2=0;r3=v;lr=0xc31e;pc=0;z=False
    while True:
        op=code[pc];pc+=1
        if op==0xab13:z=(r3==19)
        elif op&0xff00==0xc000:
            if z:pc+=1+(op&255)
        elif op==0xa29b:r2=0x9b
        elif op==0xf212:r2<<=8
        elif op==0x0293:z=(r3==r2)
        elif op==0x0672:r2=lr
        elif op==0xb208:r2+=8
        elif op==0x0710:return r2
        elif op==0x0770:return lr
        else:raise AssertionError(hex(op))
for cmd in range(65536):assert accepts(cmd)==(0xc31e if cmd in (19,0x9b00) else 0xc326)
print("Receiver vendor forwarding: previous code unchanged; 65,536 command IDs checked, only 0x9b00 newly accepted")
