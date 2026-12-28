"""Offline U2W profile editor codec. Development format, NOT stock config."""
import struct,zlib,json
BUTTONS="A B X Y LB RB LT RT L3 R3 Select Start Square Home Up Down Left Right PL PR L4 R4".split()
LAYERS=("Normal","PL","PR","PL+PR")
KINDS=("Inherit","Disabled","Pad chord","Keyboard chord","Layer PL","Layer PR")
HEADER=struct.Struct("<4sHHI")
RECORD=struct.Struct("<BBBB16B")
MAGIC=b"U2WL"
PAD=set(range(18))-{12,13}
def defaults():
    return [[{"kind":2,"codes":[i],"gap":35,"mods":0} if l==0 and i in PAD else {"kind":1 if l==0 else 0,"codes":[],"gap":35,"mods":0} for i in range(22)] for l in range(4)]
def validate(p):
    if len(p)!=4 or any(len(l)!=22 for l in p): raise ValueError("4 layers × 22 buttons required")
    for l,layer in enumerate(p):
        for i,b in enumerate(layer):
            k=b["kind"]; c=b["codes"]; g=b["gap"]; m=b["mods"]
            if not all(type(x) is int for x in [k,g,m,*c]) or k not in range(6) or not 0<=g<=255 or not 0<=m<=255: raise ValueError("Invalid numeric value")
            if (l==0 and k==0) or (i in (12,13) and (k not in (0,1) or l==0 and k!=1)): raise ValueError("Reserved Square/Home or base layer mapping")
            if k==2:
                if not 1<=len(c)<=16 or len(set(c))!=len(c) or any(x not in PAD for x in c) or m or (len(c)>1 and not g): raise ValueError("Invalid ordered pad chord")
            elif k==3:
                if len(c)>6 or (not c and not m) or len(set(c))!=len(c) or any(not 4<=x<=0xa4 for x in c): raise ValueError("Invalid keyboard chord")
            elif c or m or (k>=4 and (l or i<18)): raise ValueError("Invalid special mapping")
    return p
def encode(p):
    validate(p)
    body=b"".join(RECORD.pack(b["kind"],len(b["codes"]),b["gap"],b["mods"],*(b["codes"]+[0]*(16-len(b["codes"])))) for l in p for b in l)
    return HEADER.pack(MAGIC,1,len(body),zlib.crc32(body))+body
def decode(raw):
    magic,ver,n,crc=HEADER.unpack_from(raw)
    body=raw[HEADER.size:]
    if (magic,ver,n)!=(MAGIC,1,4*22*RECORD.size) or len(body)!=n or zlib.crc32(body)!=crc: raise ValueError("Invalid profile")
    p=defaults()
    for i,(k,num,g,m,*c) in enumerate(RECORD.iter_unpack(body)):
        if num>16 or any(c[num:]): raise ValueError("Invalid record")
        p[i//22][i%22]={"kind":k,"codes":c[:num],"gap":g,"mods":m}
    return validate(p)
