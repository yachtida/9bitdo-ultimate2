"""Offline U2W profile editor codec. Development format, NOT stock config."""
import struct,zlib,json
BUTTONS="A B X Y LB RB LT RT L3 R3 Select Start Square Home Up Down Left Right PL PR L4 R4".split()
LAYERS=("Normal","PL","PR","PL+PR")
KINDS=("Inherit","Disabled","Pad chord","Keyboard chord","Layer PL","Layer PR","Hold sequence")
HEADER=struct.Struct("<4sHHI")
RECORD=struct.Struct("<BBBB16B")
MAGIC=b"U2WL"
PAD=set(range(18))-{12,13}
VERSION=2
SEQ=6
SEQ_GUARD_FACE=1
PAD_UP=0x20
KEY_DOWN,KEY_UP,MOD_DOWN,MOD_UP,WAIT=range(0x40,0x45)
KEYS={**{chr(65+i):4+i for i in range(26)},**{str((i+1)%10):30+i for i in range(10)},**{f"F{i+1}":58+i for i in range(12)},"Enter":40,"Escape":41,"Backspace":42,"Tab":43,"Space":44,"Minus":45,"Equal":46,"LeftBracket":47,"RightBracket":48,"Backslash":49,"Semicolon":51,"Quote":52,"Grave":53,"Comma":54,"Period":55,"Slash":56,"Right":79,"Left":80,"Down":81,"Up":82}
KEY_NAMES={v:k for k,v in KEYS.items()}
MOD_NAMES=("LCtrl","LShift","LAlt","LWin","RCtrl","RShift","RAlt","RWin")
def sequence_steps(c):
    i=0
    while i<len(c):
        op=c[i]
        if op<64:
            yield op,None
            i+=1
        elif op<=WAIT and i+1<len(c):
            yield op,c[i+1]
            i+=2
        else:raise ValueError("Invalid sequence instruction")
def validate_sequence(c,g,m):
    if not 1<=len(c)<=16 or g<10 or m&~SEQ_GUARD_FACE or any(not 0<=x<=255 for x in c):raise ValueError("Sequence requires 1–16 bytes and 10–255 ms gap")
    pad=set();keys=set();mods=0;action=False;wait=False
    for op,arg in sequence_steps(c):
        if m&SEQ_GUARD_FACE and op not in (WAIT,6,7,PAD_UP+6,PAD_UP+7):raise ValueError("Guard is restricted to LT/RT sequences")
        if op==WAIT:
            if not action or wait or arg<10:raise ValueError("Wait must be between actions (10–255 ms)")
            wait=True;continue
        if op<32:
            if op not in PAD or op in pad:raise ValueError("Invalid pad press")
            pad.add(op)
        elif op<64:
            key=op-PAD_UP
            if key not in pad:raise ValueError("Cannot release unheld pad button")
            pad.remove(key)
        elif op==KEY_DOWN:
            if not 4<=arg<=0xa4 or arg in keys or len(keys)==6:raise ValueError("Invalid key press / 6KRO")
            keys.add(arg)
        elif op==KEY_UP:
            if arg not in keys:raise ValueError("Cannot release unheld key")
            keys.remove(arg)
        elif op==MOD_DOWN:
            if not arg or mods&arg:raise ValueError("Invalid modifier press")
            mods|=arg
        elif op==MOD_UP:
            if not arg or mods&arg!=arg:raise ValueError("Cannot release unheld modifier")
            mods&=~arg
        else:raise ValueError("Invalid sequence instruction")
        wait=False;action=True
    if not action or wait:raise ValueError("Sequence must end with an input transition")
def parse_sequence(tokens):
    result=[]
    for token in tokens:
        t=token.strip()
        if not t:continue
        if t.lower().startswith("wait:"):
            result.extend((WAIT,int(t.split(":",1)[1])));continue
        if t[0] not in "+-":raise ValueError("Use +RT, -RT, +RT or +K:1, +M:LCtrl")
        down=t[0]=="+";name=t[1:]
        if name.startswith("K:"):
            key=name[2:];result.extend((KEY_DOWN if down else KEY_UP,KEYS[key] if key in KEYS else int(key,0)))
        elif name.startswith("M:"):
            names=name[2:].split("+");mask=0
            for n in names:mask|=1<<MOD_NAMES.index(n)
            result.extend((MOD_DOWN if down else MOD_UP,mask))
        else:
            k=BUTTONS.index(name)
            if k not in PAD:raise ValueError("Unsupported pad output")
            result.append(k if down else k+PAD_UP)
    return result
def format_sequence(c):
    steps=[]
    for op,arg in sequence_steps(c):
        if op<32:steps.append("+"+BUTTONS[op])
        elif op<64:steps.append("-"+BUTTONS[op-PAD_UP])
        elif op in (KEY_DOWN,KEY_UP):steps.append(("+" if op==KEY_DOWN else "-")+"K:"+KEY_NAMES.get(arg,str(arg)))
        elif op in (MOD_DOWN,MOD_UP):steps.append(("+" if op==MOD_DOWN else "-")+"M:"+"+".join(n for i,n in enumerate(MOD_NAMES) if arg&(1<<i)))
        elif op==WAIT:steps.append("wait:"+str(arg))
    return steps
def seq(tokens,gap=35,guard=False):
    c=parse_sequence(tokens);m=SEQ_GUARD_FACE if guard else 0;validate_sequence(c,gap,m)
    return {"kind":SEQ,"codes":c,"gap":gap,"mods":m}
def ff14_preset(swap=False):
    p=defaults()
    def b(name):return BUTTONS.index(name)
    p[0][b("PL")]["kind"]=4;p[0][b("PR")]["kind"]=5
    expanded=("L3","R3") if swap else ("L4","R4")
    double=("L4","R4") if swap else ("L3","R3")
    p[0][b(expanded[0])]=seq(["+LT","+RT"],guard=True)
    p[0][b(expanded[1])]=seq(["+RT","+LT"],guard=True)
    p[0][b(double[0])]=seq(["+LT","-LT","+LT"],gap=10,guard=True)
    p[0][b(double[1])]=seq(["+RT","-RT","+RT"],gap=10,guard=True)
    # Left stick / right stick remain analog. Regular pad actions remain native
    # except the explicit shifted bindings, which emit keyboard chords only.
    for layer,mod in ((1,1),(2,4),(3,2)):
        for i,name in enumerate(("A","B","X","Y","Up","Down","Left","Right"),1):
            p[layer][b(name)]={"kind":3,"codes":[KEYS[str(i)]],"gap":35,"mods":mod}
    return validate(p)
def defaults():
    return [[{"kind":2,"codes":[i],"gap":35,"mods":0} if l==0 and i in PAD else {"kind":1 if l==0 else 0,"codes":[],"gap":35,"mods":0} for i in range(22)] for l in range(4)]
def validate(p):
    if len(p)!=4 or any(len(l)!=22 for l in p): raise ValueError("4 layers × 22 buttons required")
    for l,layer in enumerate(p):
        for i,b in enumerate(layer):
            k=b["kind"]; c=b["codes"]; g=b["gap"]; m=b["mods"]
            if not all(type(x) is int for x in [k,g,m,*c]) or k not in range(7) or not 0<=g<=255 or not 0<=m<=255: raise ValueError("Invalid numeric value")
            if (l==0 and k==0) or (i in (12,13) and (k not in (0,1) or l==0 and k!=1)): raise ValueError("Reserved Square/Home or base layer mapping")
            if k==2:
                if not 1<=len(c)<=16 or len(set(c))!=len(c) or any(x not in PAD for x in c) or m or (len(c)>1 and not g): raise ValueError("Invalid ordered pad chord")
            elif k==3:
                if len(c)>6 or (not c and not m) or len(set(c))!=len(c) or any(not 4<=x<=0xa4 for x in c): raise ValueError("Invalid keyboard chord")
            elif k==SEQ:validate_sequence(c,g,m)
            elif c or m or (k>=4 and (l or i in (12,13))): raise ValueError("Invalid special mapping")
    return p
def encode(p):
    validate(p)
    body=b"".join(RECORD.pack(b["kind"],len(b["codes"]),b["gap"],b["mods"],*(b["codes"]+[0]*(16-len(b["codes"])))) for l in p for b in l)
    return HEADER.pack(MAGIC,VERSION,len(body),zlib.crc32(body))+body
def decode(raw):
    magic,ver,n,crc=HEADER.unpack_from(raw)
    body=raw[HEADER.size:]
    if magic!=MAGIC or ver not in (1,VERSION) or n!=4*22*RECORD.size or len(body)!=n or zlib.crc32(body)!=crc: raise ValueError("Invalid profile")
    p=defaults()
    for i,(k,num,g,m,*c) in enumerate(RECORD.iter_unpack(body)):
        if num>16 or any(c[num:]) or (ver==1 and k==SEQ): raise ValueError("Invalid record")
        p[i//22][i%22]={"kind":k,"codes":c[:num],"gap":g,"mods":m}
    return validate(p)

