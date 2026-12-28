import sys
sys.path.insert(0,"tools")
from preflight import *
p=packet(READ,0x5000,46)
assert len(p)==65 and p[:4]==b"\0\5\5\0"
try:packet(4)
except ValueError:pass
else:raise AssertionError("erase allowed")
try:packet(3)
except ValueError:pass
else:raise AssertionError("write allowed")
r=bytearray(64);r[1]=5;struct.pack_into("<HH",r,2,0,READ);struct.pack_into("<H",r,6,46);struct.pack_into("<I",r,14,0x5000);r[18:]=bytes(range(46))
assert parse_reply(r,READ,0x5000,46)==bytes(range(46))
try:parse_reply(r,READ,0x6000,46)
except ValueError:pass
else:raise AssertionError("wrong offset accepted")
print("preflight: read/identify only, response correlation passed")
