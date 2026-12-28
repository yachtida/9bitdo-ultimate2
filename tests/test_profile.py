import sys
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
