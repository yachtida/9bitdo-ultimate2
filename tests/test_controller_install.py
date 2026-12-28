import contextlib,io,struct,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from controller_install import *
class PowerLoss(IOError):pass
class Fake:
    def __init__(self,app,cut=None,corrupt=None):
        self.flash=bytearray(b"\x5a"*APP+app+b"\xa5"*0x5000);self.initial=bytes(self.flash)
        self.cut=cut;self.corrupt=corrupt;self.mutations=[]
    def read(self,addr,n):return bytes(self.flash[addr:addr+n])
    def log(self,cmd,addr):
        assert any(a<=addr<a+SECTOR for a in ALLOWED)
        self.mutations.append((cmd,addr))
        if self.cut is not None and len(self.mutations)==self.cut:raise PowerLoss("simulated interruption after mutation")
    def erase(self,addr):
        assert addr in ALLOWED;self.flash[addr:addr+SECTOR]=b"\xff"*SECTOR;self.log("erase",addr)
    def program(self,addr,data):
        assert any(a<=addr<addr+len(data)<=a+SECTOR for a in ALLOWED)
        prev=self.flash[addr:addr+len(data)]
        assert prev==b"\xff"*len(data)
        self.flash[addr:addr+len(data)]=data
        if self.corrupt==addr:self.flash[addr]^=1
        self.log("program",addr)
    def untouched(self):
        p=0
        for a in ALLOWED:
            assert self.flash[p:a]==self.initial[p:a];p=a+SECTOR
        assert self.flash[p:]==self.initial[p:]
def quiet(fn,*args):
    with contextlib.redirect_stdout(io.StringIO()):return fn(*args)
# Dense constructed app (not vendor firmware). Change each exact allowed sector.
stock=bytes((i*43+67)%251 for i in range(ERASE_END-APP))
patch=bytearray(stock)
for addr in ALLOWED:
    for off in (0,0x328,0x7f4):
        n=addr+off-APP;patch[n:n+4]=b"\x13\x37\x42\x69"
off=CHECKSUM-APP;patch[off:off+4]=b"\x11\x22\x33\x44"
patch=bytes(patch)
assert dirty_sectors(stock,patch)==list(ALLOWED)
f=Fake(stock);order=quiet(write_application,f,stock,patch)
assert order[0]==CHECK_SECTOR and order[-1]==APP
assert f.mutations[0]==("erase",CHECK_SECTOR) and f.mutations[-1]==("program",COMMIT_ADDR)
assert [a for cmd,a in f.mutations if cmd=="erase"][-1]==APP
assert f.read(APP,len(patch))==patch;f.untouched()
n=len(f.mutations)
f=Fake(patch);quiet(write_application,f,patch,stock);m=len(f.mutations)
# Exhaustive interruption/restore at each completed mutation in both directions.
for base,target,count in ((stock,patch,n),(patch,stock,m)):
    for cut in range(1,count+1):
        f=Fake(base,cut)
        try:quiet(write_application,f,base,target)
        except PowerLoss:pass
        else:raise AssertionError("interruption missed")
        cur=f.read(APP,len(stock));f.untouched()
        assert state(cur,stock,patch,True) in ("STOCK","PATCHED","INTERRUPTED")
        if cur not in (stock,patch):
            try:state(cur,stock,patch)
            except ValueError:pass
            else:raise AssertionError("partial firmware without journal accepted")
        f.cut=None;f.mutations=[]
        quiet(write_application,f,cur,stock);assert f.read(APP,len(stock))==stock;f.untouched()
bad=bytearray(stock);bad[0x6000-APP]^=1
try:state(bytes(bad),stock,patch,True)
except ValueError:pass
else:raise AssertionError("foreign firmware accepted")
f=Fake(stock,corrupt=0xa000)
try:quiet(write_application,f,stock,patch)
except IOError:pass
else:raise AssertionError("corrupt flash accepted")
assert ("program",COMMIT_ADDR) not in f.mutations
f.untouched()
# Packet framing and CRC.
p=mutation_packet(WRITE,APP,b"abc")
assert len(p)==65 and struct.unpack_from("<HHHHII",p,2)==(3,0,3,crc16(b"abc"),3,APP)
assert p[18:21]==b"abc"
assert struct.unpack_from("<HHHHII",mutation_packet(ERASE,CHECK_SECTOR),2)==(4,0,0,0,4096,CHECK_SECTOR)
for addr in (0,0x6000,0x1d000,META,0x6b000):
    for cmd,data in ((ERASE,b""),(WRITE,b"x")):
        try:mutation_packet(cmd,addr,data)
        except ValueError:pass
        else:raise AssertionError("forbidden mutation")
try:mutation_packet(WRITE,APP+SECTOR-1,b"ab")
except ValueError:pass
else:raise AssertionError("cross-sector program")
self_test()
print("Controller install/restore simulator:",n+m,"interruption cases; full app and protected sectors verified")
