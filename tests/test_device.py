import sys,tempfile,struct
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,"config")
from device import *
from profile import defaults,ff14_preset,BUTTONS
class Fake:
    def __init__(self,probe=True):
        self.cap=probe;self.mem=bytearray(b"\xff"*AREA);self.cfg=bytearray(1592);self.writes=0;self.commands=[];self.reports=True
    def close(self):pass
    def request(self,p,cmd,offset=None,timeout=3):
        c,sub,n,crc,total,off=struct.unpack_from("<HHHHII",p,2)
        assert c==cmd
        self.commands.append((c,sub,off))
        if c==CID:
            if not self.cap:raise TimeoutError()
            try:decode(bytes(self.mem[:PROFILE_SIZE]));valid=1
            except (ValueError,struct.error):valid=0
            return 12,b"9B2W"+bytes([VERSION,1,valid,0,0,7,0,1])
        if c==2:return n,bytes(self.cfg[off:off+n])
        if c==0x102:
            assert sub==SLOT
            return n,bytes(self.mem[off-BASE:off-BASE+n])
        if c==0x104:
            assert sub==SLOT and off==BASE and n==AREA
            self.mem[:]=b"\xff"*AREA;self.writes+=1;return n,b""
        if c==0x103:
            assert sub==SLOT and BASE<=off<BASE+AREA and n==SLOT_CHUNK
            d=p[18:18+n];assert crc16(d)==crc
            for i,x in enumerate(d):
                self.mem[off-BASE+i]&=x
                assert self.mem[off-BASE+i]==x
            self.writes+=1;return n,b""
        if c==7:self.reports=bool(sub);return 0,b""
        raise AssertionError(c)
with tempfile.TemporaryDirectory() as d:
    p=ff14_preset()
    t=Fake();dev=Device(t);assert dev.read_profile()==defaults() and not t.writes
    path=Path(d)/"backup.bin";dev.save(p,path)
    assert path.read_bytes()==b"\xff"*AREA
    assert decode_with_journal(t.mem)==p
    assert (CID,1,0) in t.commands and t.commands[-1][:2]==(CID,0) and t.reports
    assert t.commands.index((7,1,0))<len(t.commands)-128
    # A normal save needs no caller-supplied path. Preserve each previous
    # profile, including a second save in the same second.
    automatic=Path(d)/"automatic"
    with patch("device.backup_directory",return_value=automatic):
        t=Fake();dev=Device(t)
        first=Path(dev.save(p)["backup_path"])
        assert first.parent==automatic and first.read_bytes()==b"\xff"*AREA
        previous=bytes(t.mem)
        second=Path(dev.save(defaults())["backup_path"])
        assert second!=first and second.read_bytes()==previous
        assert first.read_bytes()==b"\xff"*AREA and decode_with_journal(t.mem)==defaults()
    blocked=Path(d)/"not-a-directory";blocked.write_bytes(b"existing")
    with patch("device.backup_directory",return_value=blocked):
        t=Fake()
        try:Device(t).save(p)
        except RuntimeError as ex:assert "書き込みなし" in str(ex)
        else:raise AssertionError()
        assert not t.writes and blocked.read_bytes()==b"existing"
    with patch("device.backup_directory",return_value=automatic),patch("device.os.fsync",side_effect=OSError("disk failure")):
        t=Fake()
        try:Device(t).save(p)
        except RuntimeError as ex:assert "書き込みなし" in str(ex)
        else:raise AssertionError()
        assert not t.writes
    # Regression: actual diagnostic shape (known sample's intact header
    # and corrupt final bytes of 32-byte chunks). Only explicit repair,
    # stable read and verified prior local backup may erase that slot.
    oldsample=ff14_preset()
    for name in ("L4","R4"):oldsample[0][BUTTONS.index(name)]["gap"]=10
    clean=encode(oldsample).ljust(AREA,b"\xff")
    damage=bytearray(clean);damage[734]=1;damage[735]=0;damage[990]=1
    assert damaged_sample_match(bytes(damage))
    with patch("device.backup_directory",return_value=automatic):
        t=Fake();t.mem[:]=damage
        try:Device(t).save(p)
        except KnownSlotDamage:pass
        else:raise AssertionError("missing explicit repair confirmation")
        assert not t.writes
        result=Device(t).save(p,repair=True)
        assert Path(result["backup_path"]).read_bytes()==damage
        assert decode_with_journal(t.mem)==p and result["valid"]
        bad=bytearray(damage);bad[100]^=1
        t=Fake();t.mem[:]=bad
        try:Device(t).save(p,repair=True)
        except RuntimeError:pass
        else:raise AssertionError("unknown sector erased")
        assert not t.writes
    with patch("device.backup_directory",return_value=Path(d)/"missing-backups"):
        t=Fake();t.mem[:]=damage
        try:Device(t).save(p,repair=True)
        except RuntimeError:pass
        else:raise AssertionError("repaired without valid local backup")
        assert not t.writes
    # Non-custom firmware never reaches write.
    t=Fake(False)
    try:Device(t).save(p,Path(d)/"no.bin")
    except RuntimeError as ex:assert "書き込みなし" in str(ex)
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
    class Loss(Fake):
        def __init__(self,phase,permanent=False):
            super().__init__();self.phase=phase;self.permanent=permanent;self.lost=0
        def request(self,p,cmd,offset=None,timeout=3):
            active=(cmd==0x102 and offset==BASE+96 and (bool(self.writes)==(self.phase=="verify")))
            if active and (self.permanent or self.lost<2):
                self.lost+=1;raise TimeoutError(f"loss at {offset:#x}")
            return super().request(p,cmd,offset,timeout)
    for phase in ("backup","verify"):
        t=Loss(phase);Device(t).save(p,Path(d)/f"retry-{phase}.bin")
        assert t.lost==2 and t.reports and decode_with_journal(t.mem)==p
        t=Loss(phase,True)
        path=Path(d)/f"permanent-{phase}.bin"
        try:Device(t).save(p,path)
        except RuntimeError as ex:
            assert "3 attempts" in str(ex) and "0x3060" in str(ex)
            assert ("バックアップ読み取り" if phase=="backup" else "読み戻し照合") in str(ex)
        else:raise AssertionError()
        assert t.lost==3 and t.reports and path.exists()==(phase=="verify")
        assert bool(t.writes)==(phase=="verify")
    class LostWrite(Fake):
        def request(self,p,cmd,offset=None,timeout=3):
            result=super().request(p,cmd,offset,timeout)
            if cmd==0x103:raise TimeoutError("write ACK lost")
            return result
    t=LostWrite()
    try:Device(t).save(p,Path(d)/"lost-write.bin")
    except RuntimeError as ex:assert "設定の書き込み" in str(ex)
    else:raise AssertionError()
    assert t.reports and sum(c==0x103 for c,_,_ in t.commands)==1
    class LostDisable(Fake):
        def request(self,p,cmd,offset=None,timeout=3):
            result=super().request(p,cmd,offset,timeout)
            if cmd==7 and not self.reports:raise TimeoutError("disable ACK lost")
            return result
    t=LostDisable()
    try:Device(t).save(p,Path(d)/"lost-disable.bin")
    except RuntimeError as ex:assert "書き込みなし" in str(ex)
    else:raise AssertionError()
    assert t.reports and not t.writes
print("device simulator: capability/slot guard, backup, header-last save, full readback passed")



