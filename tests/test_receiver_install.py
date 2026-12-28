import contextlib,io,struct,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from receiver_install import *

class PowerLoss(IOError):pass
class Fake:
    def __init__(self,app,cut=None,corrupt=None):
        self.flash=bytearray(b"\x5a"*APP+app+b"\xa5"*(0x20000-ERASE_END))
        self.initial=bytes(self.flash);self.cut=cut;self.corrupt=corrupt
        self.mutations=[]
    def read(self,addr,n):return bytes(self.flash[addr:addr+n])
    def log(self,cmd,addr):
        assert any(a<=addr<a+SECTOR for a in ALLOWED_SECTORS)
        self.mutations.append((cmd,addr))
        if self.cut is not None and len(self.mutations)==self.cut:raise PowerLoss("simulated break after mutation")
    def erase(self,addr):
        assert addr in ALLOWED_SECTORS
        self.flash[addr:addr+SECTOR]=b"\xff"*SECTOR
        self.log("erase",addr)
    def program(self,addr,data):
        assert any(a<=addr<addr+len(data)<=a+SECTOR for a in ALLOWED_SECTORS)
        prev=self.flash[addr:addr+len(data)]
        assert all((a&b)==b for a,b in zip(prev,data))
        self.flash[addr:addr+len(data)]=data
        if self.corrupt==addr:self.flash[addr]^=1
        self.log("program",addr)
    def untouched(self):
        boundaries=[0,HOOK_SECTOR,HOOK_SECTOR+SECTOR,VENDOR_SECTOR,VENDOR_SECTOR+SECTOR,CHECK_SECTOR,CHECK_SECTOR+SECTOR,len(self.flash)]
        for a,b in zip(boundaries[::2],boundaries[1::2]):assert self.initial[a:b]==self.flash[a:b]

def quiet(fn,*args):
    with contextlib.redirect_stdout(io.StringIO()):return fn(*args)

# Synthetic data only, never vendor firmware in CI.
stock=bytes((i*29+91)%251 for i in range(ERASE_END-APP))
patch=bytearray(stock)
for addr in (HOOK_SECTOR+0x2c4,HOOK_SECTOR+0xcc2,VENDOR_SECTOR+0x31a,CHECK_SECTOR+0xd74,CHECK_SECTOR+0xe00):
    off=addr-APP;patch[off:off+4]=b"\x13\x37\x42\x69"
patch=bytes(patch)
assert dirty_sectors(stock,patch)==list(ALLOWED_SECTORS)
assert state(stock,stock,patch)=="STOCK" and state(patch,stock,patch)=="PATCHED"
f=Fake(stock);assert quiet(write_application,f,stock,patch)==[CHECK_SECTOR,HOOK_SECTOR,VENDOR_SECTOR]
assert f.mutations[0]==("erase",CHECK_SECTOR)
assert f.mutations[-1]==("program",CHECKSUM//WRITE_CHUNK*WRITE_CHUNK)
assert f.read(APP,len(patch))==patch;f.untouched()
n=len(f.mutations)
# Each possible completed flash mutation can be interrupted. Restore the exact
# stock app without permitting writes to any other sector, including boot/staging.
for cut in range(1,n+1):
    f=Fake(stock,cut)
    try:quiet(write_application,f,stock,patch)
    except PowerLoss:pass
    else:raise AssertionError("injected interruption not reached")
    cur=f.read(APP,len(stock));f.untouched()
    assert state(cur,stock,patch,True) in ("STOCK","PATCHED","INTERRUPTED")
    if cur not in (stock,patch):
        try:state(cur,stock,patch,False)
        except ValueError:pass
        else:raise AssertionError("unrecorded partial state accepted")
    f.cut=None;f.mutations=[]
    quiet(write_application,f,cur,stock);assert f.read(APP,len(stock))==stock;f.untouched()
# Same interruption proof in reverse direction.
f=Fake(patch);quiet(write_application,f,patch,stock);m=len(f.mutations)
for cut in range(1,m+1):
    f=Fake(patch,cut)
    try:quiet(write_application,f,patch,stock)
    except PowerLoss:pass
    else:raise AssertionError("restore interruption not reached")
    cur=f.read(APP,len(stock));f.cut=None;f.mutations=[]
    quiet(write_application,f,cur,stock);assert f.read(APP,len(stock))==stock;f.untouched()
# Unknown data outside the two intended sectors always fails, even with journal.
bad=bytearray(stock);bad[0]^=1
try:state(bytes(bad),stock,patch,True)
except ValueError:pass
else:raise AssertionError("foreign firmware accepted")
f=Fake(stock,corrupt=HOOK_SECTOR)
try:quiet(write_application,f,stock,patch)
except IOError:pass
else:raise AssertionError("corrupted write accepted")
assert ("program",CHECKSUM//WRITE_CHUNK*WRITE_CHUNK) not in f.mutations
f.untouched()
# Verify local recovery source can never be silently overwritten.
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp);b,j=verified_backup(root,b"abc")
    assert not known_transaction(j,b,b"abc")
    save_exact(j,txn_bytes());assert known_transaction(j,b,b"abc")
    try:save_exact(b,b"other")
    except ValueError:pass
    else:raise AssertionError("overwritten backup")
# Protocol framing, bounds, and CRC.
p=mutation_packet(WRITE,HOOK_SECTOR,b"1234")
assert len(p)==65 and p[:2]==b"\0\5"
assert struct.unpack_from("<HHHHII",p,2)==(3,0,4,crc16(b"1234"),4,HOOK_SECTOR)
assert p[18:22]==b"1234"
assert struct.unpack_from("<HHHHII",mutation_packet(ERASE,CHECK_SECTOR),2)==(4,0,0,0,4096,CHECK_SECTOR)
for addr in (0,0x5000,0x7000,0xf000,META,STAGING):
    for cmd,payload in ((ERASE,b""),(WRITE,b"x")):
        try:mutation_packet(cmd,addr,payload)
        except ValueError:pass
        else:raise AssertionError("forbidden command accepted")
try:mutation_packet(WRITE,HOOK_SECTOR+SECTOR-1,b"xx")
except ValueError:pass
else:raise AssertionError("cross-sector writes accepted")
self_test()
print("Receiver install/restore simulator:",n+m,"interruption cases; all verified; no physical flash")
