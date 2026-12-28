import sys,tempfile,struct
from pathlib import Path
sys.path.insert(0,"config")
from device import *
from profile import defaults,ff14_preset
class Fake:
    def __init__(self,probe=True):
        self.cap=probe;self.mem=bytearray(b"\xff"*AREA);self.cfg=bytearray(1592);self.writes=0;self.commands=[]
    def close(self):pass
    def request(self,p,cmd,offset=None,timeout=3):
        c,sub,n,crc,total,off=struct.unpack_from("<HHHHII",p,2)
        assert c==cmd
        self.commands.append((c,sub,off))
        if c==CID:
            if not self.cap:raise TimeoutError()
            return 12,b"9B2W"+bytes([VERSION,1,int(self.mem[:4]==b"U2WL"),0,0,7,0,1])
        if c==2:return n,bytes(self.cfg[off:off+n])
        if c==0x102:
            assert sub==SLOT
            return n,bytes(self.mem[off-BASE:off-BASE+n])
        if c==0x104:
            assert sub==SLOT and off==BASE and n==AREA
            self.mem[:]=b"\xff"*AREA;self.writes+=1;return n,b""
        if c==0x103:
            assert sub==SLOT and BASE<=off<BASE+AREA
            d=p[18:18+n];assert crc16(d)==crc
            for i,x in enumerate(d):
                self.mem[off-BASE+i]&=x
                assert self.mem[off-BASE+i]==x
            self.writes+=1;return n,b""
        if c==7:return 0,b""
        raise AssertionError(c)
with tempfile.TemporaryDirectory() as d:
    p=ff14_preset()
    t=Fake();dev=Device(t);assert dev.read_profile()==defaults() and not t.writes
    path=Path(d)/"backup.bin";dev.save(p,path)
    assert path.read_bytes()==b"\xff"*AREA
    assert decode_with_journal(t.mem)==p
    assert t.commands[-2][:2]==(CID,1) and t.commands[-1][:2]==(7,1)
    # Non-custom firmware never reaches write.
    t=Fake(False)
    try:Device(t).save(p,Path(d)/"no.bin")
    except TimeoutError:pass
    else:raise AssertionError()
    assert not t.writes
    # Active or unknown macro sector cannot be erased.
    t=Fake();struct.pack_into("<I",t.cfg,932,0x20200911);t.cfg[936]=4
    try:Device(t).save(p,Path(d)/"active.bin")
    except RuntimeError:pass
    else:raise AssertionError()
    assert not t.writes
    t=Fake();t.mem[10]=3
    try:Device(t).save(p,Path(d)/"unknown.bin")
    except RuntimeError:pass
    else:raise AssertionError()
    assert not t.writes
print("device simulator: capability/slot guard, backup, header-last save, full readback passed")
