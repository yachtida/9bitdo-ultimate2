"""Read-only hardware preflight for 9BitDo. No erase/write commands exist here.
Controller: turn off, hold LB+RB while plugging in USB.
Receiver: turn controller off, unplug other 8BitDo devices; optionally use
--enter-receiver-boot to switch the verified idle receiver into boot mode.
Close official Ultimate Software before use. Replug/power cycle to leave boot.
"""
from __future__ import annotations
import argparse,hashlib,struct,time
from pathlib import Path
TARGET={
 "controller":(0x6012,0x23800,"faab5fff75e88556749d15980f84926592fc04329da2866e9af36919af529fa5","43d8cd222586f8a118d867cb60b0711dee504aed1354d548958d0e985dac30e7",0x31000),
 "receiver":(0x6013,0x9e00,"20b9904986708ffae77491630faa24a5fb98ef073cdb557488a82be05e9ce5e7","e5bc101ea9b9f1c970a7fbffe4a92261400ad49cbdb58d4190d08a6fd404b3fe",0x12000)}
VID=0x2dc8;BOOT=0x3208;IDENT=8;READ=5
def digest(b):return hashlib.sha256(b).hexdigest()
def crc16(data):
 c=0xffff
 for b in data:
  c^=b
  for _ in range(8):c=(c>>1)^(0xa001 if c&1 else 0)
 return c
def packet(cmd,addr=0,length=0,report_id=0):
 if cmd not in (IDENT,READ) or not 0<=length<=46:raise ValueError("read-only tool")
 return (bytes((report_id,5))+struct.pack("<HHHHII",cmd,0,length,0,length,addr)).ljust(65 if report_id==0 else 64,b"\0")
def parse_reply(r,cmd,addr=0,length=0):
 expect=2 if cmd==IDENT else length
 if len(r)<18+expect or r[:2]!=b"\0\x05" or struct.unpack_from("<HH",r,2)!=(0,cmd):raise ValueError("wrong boot reply")
 if cmd==READ and (int.from_bytes(r[14:18],"little"),int.from_bytes(r[6:8],"little"))!=(addr,length):raise ValueError("wrong read offset/length")
 return r[18:18+expect]
def open_hid(hid,entry):
 if hasattr(hid,"device"):
  d=hid.device();d.open_path(entry["path"]);return d
 return hid.Device(path=entry["path"])
def unique(hid,pid):
 hits=[d for d in hid.enumerate(VID,pid) if d["product_id"]==pid]
 if len(hits)!=1:raise RuntimeError(f"Expected exactly one {VID:04x}:{pid:04x}; found {len(hits)}")
 return hits[0]
class ReadOnlyBoot:
 def __init__(self,d):self.d=d
 def query(self,cmd,addr=0,length=0):
  p=packet(cmd,addr,length)
  for _ in range(3):
   if self.d.write(p)!=len(p):continue
   end=time.monotonic()+2
   while time.monotonic()<end:
    r=bytes(self.d.read(64,50))
    if not r:continue
    try:return parse_reply(r,cmd,addr,length)
    except ValueError:continue
  raise IOError("bootloader query failed")
 def pid(self):return int.from_bytes(self.query(IDENT,length=4),"little")
 def read(self,start,length):
  out=bytearray()
  while len(out)<length:
   n=min(46,length-len(out));out+=self.query(READ,start+len(out),n)
  return bytes(out)
def enter_receiver(hid):
 if hid.enumerate(VID,BOOT):return
 d=open_hid(hid,unique(hid,0x6013))
 try:
  p=(b"\x81"+struct.pack("<BHHHHII",5,8,0,0,0,0,0).ljust(63,b"\0"))
  d.write(p);r=bytes(d.read(64,2000))
  if len(r)<20 or r[:2]!=b"\x02\x05" or int.from_bytes(r[18:20],"little")!=0x6013:raise RuntimeError("Receiver identity not verified; no reboot.")
  d.write(b"\x81\x05\x00\x51\x00".ljust(64,b"\0"))
 finally:d.close()
 for _ in range(60):
  time.sleep(.15)
  if hid.enumerate(VID,BOOT):return
 raise RuntimeError("receiver boot mode not found; replug receiver")
def check(d,target,backup=None):
 pid,size,boot_sha,app_sha,meta=TARGET[target]
 b=ReadOnlyBoot(d)
 if b.pid()!=pid:raise RuntimeError("wrong logical device")
 if digest(b.read(0,0x5000))!=boot_sha:raise RuntimeError("bootloader mismatch")
 m=b.read(meta,0x34)
 if m!=b"\xff"*0x34:
  if crc16(m[:0x30])!=int.from_bytes(m[0x30:0x32],"little") or int.from_bytes(m[0x18:0x1c],"little")==0xaeb14d6c:raise RuntimeError("update metadata invalid or pending")
 app=b.read(0x5000,size)
 if digest(app)!=app_sha:raise RuntimeError("app is not verified stock version")
 tail_size=(-size)%4096
 if tail_size and b.read(0x5000+size,tail_size)!=b"\xff"*tail_size:raise RuntimeError("stock application tail not erased")
 if target=="receiver" and digest(b.read(0x13000,size))!=app_sha:raise RuntimeError("receiver recovery staging copy not verified")
 if backup:
  with backup.open("xb") as f:f.write(app)
 print(f"{target}: stock app and bootloader verified; no writes. SHA256 {app_sha}")
def main():
 a=argparse.ArgumentParser(description=__doc__);a.add_argument("target",choices=TARGET);a.add_argument("--enter-receiver-boot",action="store_true");a.add_argument("--backup",type=Path);args=a.parse_args()
 import hid
 if args.enter_receiver_boot:
  if args.target!="receiver":raise ValueError("receiver-only option")
  enter_receiver(hid)
 d=open_hid(hid,unique(hid,BOOT))
 try:check(d,args.target,args.backup)
 finally:d.close()
def interactive():
 print("9BitDo 事前確認（読み取り専用）\n本体・受信機を一つずつ検査します。ファームの書き込みはしません。")
 import sys
 print("1: 本体 v1.10 / 2: 受信機 v1.06")
 choice=input("番号を選択: ").strip()
 if choice=="1":
  input("受信機を外し、本体の電源OFF→LB+RBを押しながらUSB接続してEnter: ");sys.argv += ["controller"]
 elif choice=="2":
  input("本体をOFF、USB接続を外し、受信機だけを挿したらEnter: ");sys.argv += ["receiver","--enter-receiver-boot"]
 else:raise ValueError("1または2を選択してください")
 try:main();print("\nPASS: 読み取りチェック成功。USBを抜いて通常接続に戻せます。")
 except BaseException as e:print(f"\nFAIL: {e}\n書き込みはしていません。USBを抜き差ししてください。")
 input("Enterで終了: ")
if __name__=="__main__":
 import sys
 if len(sys.argv)==1:interactive()
 else:main()

