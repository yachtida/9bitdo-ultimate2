"""Experimental 9BitDo XInput configuration transport.
Only explicit save can write, and only after custom firmware probe + unused
stock macro slot checks. This module never flashes firmware.
"""
from __future__ import annotations
import struct,time,json,zlib
from pathlib import Path
from profile import encode,decode,validate,defaults,HEADER,RECORD,VERSION,SEQ
CID=0x9b00
SLOT=0x0302  # XInput mode 3, third stock profile
BASE=0x3000  # fourth macro, physical 0x6b000 verified from v1.10
AREA=4096
JOURNAL=1792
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
        while time.monotonic()<end:
            r=bytes(self.hid.read(64,max(1,int((end-time.monotonic())*1000))))
            if len(r)<18 or r[:2]!=b"\x02\x04" or struct.unpack_from("<HH",r,2)!=(4,cmd):continue
            if offset is not None and struct.unpack_from("<I",r,14)[0]!=offset:continue
            n=struct.unpack_from("<H",r,6)[0];return n,r[18:18+min(n,46)]
        raise TimeoutError(f"no matching reply for command {cmd:#06x}")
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
            n,d=self.t.request(frame(cmd,sub,total=size,offset=o,length=want),cmd,o)
            if n!=want or len(d)!=want:raise IOError("short config read")
            out+=d
        return bytes(out)
    def slot(self):return self.read_bytes(0x102,SLOT,BASE,AREA)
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
        return decode_with_journal(raw)
    def save(self,p,backup:Path):
        raw=encode(validate(p))
        self._guard()
        previous=self.slot()
        # Never erase an unknown existing macro, even if currently disabled.
        if previous!=b"\xff"*AREA:
            try:decode(previous[:HEADER.size+4*22*RECORD.size])
            except Exception as ex:raise RuntimeError("Reserved slot contains unknown data. No writes.") from ex
        with backup.open("xb") as f:f.write(previous)
        self._guard()  # recheck after backup, immediately before write
        self._set_reports(False)
        try:
            erase=(b"\x81\x04"+struct.pack("<HHIII",0x104,SLOT,AREA,0,BASE)).ljust(64,b"\0")
            self.t.request(erase,0x104,BASE,timeout=5)
            target=raw.ljust((len(raw)+31)//32*32,b"\xff")
            body=b"\xff"*HEADER.size+target[HEADER.size:]
            for off in range(0,len(body),32):
                self._write_chunk(BASE+off,body[off:off+32],BASE+len(body))
            # Commit header last: interruption leaves invalid/empty profile, not partial active maps.
            self._write_chunk(BASE,target[:32],BASE+len(body))
            expected=target.ljust(AREA,b"\xff")
            if self.slot()!=expected:raise IOError("Profile verification failed; previous slot backup saved.")
            status=self.probe(reload=True)
        finally:
            self._set_reports(True)
        if status["busy"]:raise RuntimeError("Saved and verified, but reload requires neutral controller or power cycle.")
        return status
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
