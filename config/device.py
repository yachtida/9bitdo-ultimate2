"""Experimental 9BitDo XInput configuration transport.
Only explicit save can write, and only after custom firmware probe + unused
stock macro slot checks. This module never flashes firmware.
"""
from __future__ import annotations
import struct,time,json,zlib,os,uuid
from datetime import datetime
from pathlib import Path
from profile import encode,decode,validate,defaults,ff14_preset,BUTTONS,HEADER,RECORD,VERSION,SEQ
CID=0x9b00
SLOT=0x0302  # XInput mode 3, third stock profile
BASE=0x3000  # fourth macro, physical 0x6b000 verified from v1.10
AREA=4096
JOURNAL=1792
READ_ATTEMPTS=3
SLOT_CHUNK=16  # leave headroom in wireless vendor frames
PROFILE_SIZE=HEADER.size+4*22*RECORD.size
def backup_directory():
    # Keep recovery copies local to the current OS user, independent of the
    # download/extraction folder. No network path or portable-app dependency.
    if os.name=="nt":
        root=Path(os.environ.get("LOCALAPPDATA") or Path.home()/"AppData"/"Local")
    else:
        root=Path(os.environ.get("XDG_DATA_HOME") or Path.home()/".local"/"share")
    return root/"9BitDo Studio"/"backups"

def automatic_backup_path():
    directory=backup_directory()
    directory.mkdir(parents=True,exist_ok=True)
    return directory/f"9bitdo-slot-backup-{datetime.now():%Y%m%d-%H%M%S-%f}-{uuid.uuid4().hex[:8]}.bin"

class KnownSlotDamage(RuntimeError):
    """Recognized damaged custom profile; requires an explicit repair action."""

def damaged_sample_match(previous):
    # The observed damaged 10 ms sample had a correct U2WL header, its
    # original CRC, and only a few corrupted 32-byte frame-tail bytes.
    # Reconstruct the known original sample; never accept arbitrary unknown
    # stock data or an invalid/partially erased header.
    if len(previous)!=AREA:return False
    for gap in (10,15):
        sample=ff14_preset()
        for name in ("L4","R4"):sample[0][BUTTONS.index(name)]["gap"]=gap
        target=encode(sample).ljust(AREA,b"\xff")
        if previous[:HEADER.size]!=target[:HEADER.size]:continue
        diff=[i for i,(a,b) in enumerate(zip(previous,target)) if a!=b]
        if 0<len(diff)<=32 and all(HEADER.size<=i<PROFILE_SIZE and i%16 in (14,15) for i in diff):
            return True
    return False

def has_valid_automatic_backup():
    for p in backup_directory().glob("9bitdo-slot-backup-*.bin"):
        try:
            if p.stat().st_size!=AREA:continue
            raw=p.read_bytes()
            if raw==b"\xff"*AREA:return True
            decode(raw[:PROFILE_SIZE])
            return True
        except (OSError,ValueError,struct.error):continue
    return False

def crc16(data):
    c=0xffff
    for b in data:
        c^=b
        for _ in range(8):c=(c>>1)^(0xa001 if c&1 else 0)
    return c
def frame(cmd,sub=0,data=b"",total=0,offset=0,length=None):
    n=len(data) if length is None else length
    d=data.ljust(n,b"\0")
    if len(d)>45:raise ValueError("HID chunk too large")
    return (b"\x81\x04"+struct.pack("<HHHHII",cmd,sub,n,crc16(d) if d else 0,total,offset)+d).ljust(64,b"\0")
class Transport:
    def __init__(self):
        import hid
        hits=[d for d in hid.enumerate(0x2dc8,0x310b) if d.get("usage_page")==0xff7a]
        if len(hits)!=1:raise RuntimeError("Connect exactly one Ultimate 2 XInput vendor interface; close official software.")
        self.hid=hid.device();self.hid.open_path(hits[0]["path"])
    def close(self):self.hid.close()
    def request(self,packet,cmd,offset=None,timeout=3):
        if self.hid.write(packet)<len(packet):raise IOError("short HID write")
        end=time.monotonic()+timeout
        mismatches=0;last=None
        while time.monotonic()<end:
            r=bytes(self.hid.read(64,max(1,int((end-time.monotonic())*1000))))
            if not r:continue
            if len(r)<18 or r[:2]!=b"\x02\x04" or struct.unpack_from("<HH",r,2)!=(4,cmd) or (offset is not None and struct.unpack_from("<I",r,14)[0]!=offset):
                mismatches+=1;last=r[:18].hex();continue
            n=struct.unpack_from("<H",r,6)[0];return n,r[18:18+min(n,46)]
        where="" if offset is None else f", offset={offset:#06x}"
        raise TimeoutError(f"no matching reply for command {cmd:#06x}{where}, unmatched={mismatches}, last={last or 'none'}")
class Device:
    def __init__(self,transport=None):self.t=transport or Transport()
    def close(self):self.t.close()
    def probe(self,reload=False):
        n,d=self.t.request(frame(CID,int(reload)),CID)
        if n!=12 or len(d)!=12 or d[:4]!=b"9B2W" or d[4]!=VERSION:raise RuntimeError("9BitDo firmware capability not found. No writes performed.")
        return {"unused":bool(d[5]),"valid":bool(d[6]),"busy":bool(d[7]),"next":int.from_bytes(d[8:10],"little"),"journal_mask":d[10],"receiver_cap":bool(d[11])}
    def read_bytes(self,cmd,sub,base,size,chunk=32):
        out=bytearray()
        while len(out)<size:
            o=base+len(out);want=min(chunk,size-len(out))
            packet=frame(cmd,sub,total=size,offset=o,length=want)
            # A lost RF response must not abort a long, read-only transfer.
            # Retry only the same read; never automatically retry flash writes.
            for attempt in range(READ_ATTEMPTS):
                try:
                    n,d=self.t.request(packet,cmd,o)
                    if n!=want or len(d)!=want:raise IOError(f"short config read {cmd:#06x} offset={o:#06x}: {n}/{want}")
                    break
                except (TimeoutError,IOError) as ex:
                    if attempt+1==READ_ATTEMPTS:raise IOError(f"read failed after {READ_ATTEMPTS} attempts: {ex}") from ex
                    time.sleep(0.05)
            out+=d
        return bytes(out)
    def slot(self):return self.read_bytes(0x102,SLOT,BASE,AREA,SLOT_CHUNK)
    def config(self):return self.read_bytes(2,0,0,1592,45)
    def _set_reports(self,on):
        self.t.request(frame(7,int(on)),7)
    def _guard(self):
        status=self.probe()
        if not status["unused"] or not status["receiver_cap"] or status["busy"]:
            raise RuntimeError("Requires both custom firmwares, neutral controller, and unused profile 3 / macro 4.")
        cfg=self.config()
        if struct.unpack_from("<I",cfg,932)[0]==0x20200911 and cfg[936]>=4:
            raise RuntimeError("Reserved slot is in use by stock macros. No writes.")
        return status
    def read_profile(self):
        status=self.probe()
        raw=self.slot()
        # A newly installed default-profile firmware has not provisioned the
        # reserved sector yet. An erased slot means the embedded standard map.
        # Unknown or occupied stock macro data must still refuse to decode.
        if raw==b"\xff"*AREA and not status["valid"]:return defaults()
        try:return decode_with_journal(raw)
        except (ValueError,struct.error) as ex:
            if not status["valid"] and damaged_sample_match(raw) and has_valid_automatic_backup():
                raise KnownSlotDamage("既知の設定データ破損を検出しました。復旧ツールで確認してから保存してください。") from ex
            raise
    def save(self,p,backup:Path|None=None,*,repair=False):
        raw=encode(validate(p))
        stage="保存前の安全確認（書き込みなし）"
        try:
            initial=self._guard()
            stage="保存前のバックアップ読み取り（書き込みなし）"
            previous=self.slot()
            # Never erase an unknown existing macro, even if currently disabled.
            damaged=False
            if previous!=b"\xff"*AREA:
                try:decode(previous[:PROFILE_SIZE])
                except (ValueError,struct.error) as ex:
                    damaged=(not initial["valid"] and damaged_sample_match(previous) and has_valid_automatic_backup())
                    if not damaged:raise RuntimeError("Reserved slot contains unknown data. No writes.") from ex
                    if not repair:raise KnownSlotDamage("既知の設定破損を検出しました。明示的な復旧のみ可能です。書き込みなし。") from ex
            if repair:
                if not damaged or self.slot()!=previous:raise RuntimeError("Known damaged slot or stable read no longer confirmed. No writes.")
            stage="保存前の自動バックアップ（書き込みなし）"
            if backup is None:backup=automatic_backup_path()
            # Exclusive creation: never overwrite a recovery copy. Ensure the
            # previous bytes reach disk before sending any erase command.
            with backup.open("xb") as f:
                f.write(previous)
                f.flush()
                os.fsync(f.fileno())
            stage="書き込み直前の安全確認（書き込みなし）"
            status=self._guard()
            if repair and (status["valid"] or self.slot()!=previous):raise RuntimeError("Damaged slot changed before erase. No writes.")
            stage="入力レポート停止（書き込みなし）"
            write_error=None
            try:
                self._set_reports(False)
                stage="保存領域の消去（バックアップ済み、再保存せず確認）"
                erase=(b"\x81\x04"+struct.pack("<HHIII",0x104,SLOT,AREA,0,BASE)).ljust(64,b"\0")
                self.t.request(erase,0x104,BASE,timeout=5)
                stage="設定の書き込み（バックアップ済み、再保存せず確認）"
                target=raw.ljust((len(raw)+31)//32*32,b"\xff")
                body=b"\xff"*HEADER.size+target[HEADER.size:]
                for off in range(0,len(body),SLOT_CHUNK):
                    self._write_chunk(BASE+off,body[off:off+SLOT_CHUNK],BASE+len(body))
                # Commit header last: interruption leaves invalid/empty profile, not partial active maps.
                self._write_chunk(BASE,target[:SLOT_CHUNK],BASE+len(body))
            except Exception as ex:
                write_error=ex
                raise
            finally:
                # Even a lost report-disable ACK may have stopped reports.
                # Always attempt to re-enable; don't hide the original error.
                try:self._set_reports(True)
                except Exception as ex:
                    if write_error is None:
                        stage="入力レポート再開（バックアップ済み、再保存せず確認）"
                        raise
                    raise RuntimeError(f"{write_error}; 入力レポート再開も失敗: {ex}") from write_error
            stage="保存後の読み戻し照合（書き込み済み、再保存せず確認）"
            expected=target.ljust(AREA,b"\xff")
            if self.slot()!=expected:raise IOError("Profile verification failed; previous slot backup saved.")
            stage="保存内容一致・本体への反映確認"
            status=self.probe(reload=True)
            if status["busy"]:raise RuntimeError("Saved and verified, but reload requires neutral controller or power cycle.")
            # The reload request clears the firmware's cached store. Wait for
            # the next neutral scan to validate the flash profile itself.
            for _ in range(10):
                status=self.probe()
                if status["valid"]:break
                time.sleep(0.15)
            else:raise RuntimeError("保存内容は一致しましたが、本体側の検証が未完了です。電源再投入後に読み込みを確認してください。")
            status["backup_path"]=str(backup)
            return status
        except KnownSlotDamage:
            raise
        except Exception as ex:
            raise RuntimeError(f"{stage}: {ex}") from ex
    def _write_chunk(self,offset,data,total):
        n,_=self.t.request(frame(0x103,SLOT,data,total,offset),0x103,offset)
        if n!=len(data):raise IOError("short macro write")
def decode_with_journal(raw):
    p=decode(raw[:HEADER.size+4*22*RECORD.size])
    for o in range(JOURNAL,AREA,32):
        r=raw[o:o+32]
        if len(r)!=32 or r[:4]!=b"9BJ1" or not 18<=r[4]<22 or r[5:8]!=b"\0"*3 or zlib.crc32(r[:28])!=int.from_bytes(r[28:32],"little"):continue
        k,n,g,m,*c=RECORD.unpack(r[8:28])
        if k not in (2,SEQ) or not 1<=n<=16:continue
        candidate={"kind":k,"codes":c[:n],"gap":g,"mods":m}
        old=p[0][r[4]];p[0][r[4]]=candidate
        try:validate(p)
        except ValueError:p[0][r[4]]=old
    return p



