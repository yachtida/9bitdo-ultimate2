"""Stage-one receiver qualification utility for the exact 8BitDo Ultimate 2 v1.06.
Only the receiver application sectors containing our three hooks and tail can change.
No controller, bootloader, recovery staging, calibration or pairing writes.
Boot protocol fields and sector strategy are based on the MIT upstream project
(ClosetPie107/8bitdo-ultimate2-custom-firmware, pinned c3672c832).
"""
from __future__ import annotations
import hashlib,json,os,struct,sys,time,zlib
from pathlib import Path

from preflight import ReadOnlyBoot,enter_receiver,open_hid,unique,TARGET,BOOT,crc16,digest
from receiver_candidate import CANDIDATE
from receiver_candidate_v1 import CANDIDATE as CANDIDATE_V1

PID,APP_SIZE,BOOT_SHA,STOCK_SHA,META=TARGET["receiver"]
APP=0x5000
SECTOR=0x1000
APP_END=0xee00
ERASE_END=0xf000
STAGING=0x13000
CHECKSUM=APP+0x9d74
CRC=CHECKSUM-4
HOOKS={"hook_rx":(0x12c4,bytes.fromhex("ff97ce9c")),
       "hook_poll":(0x1cc2,bytes.fromhex("ff97599f")),
       "hook_vendor":(0x731a,bytes.fromhex("13ab03c1"))}
HOOK_SECTOR=0x6000
VENDOR_SECTOR=0xc000
CHECK_SECTOR=0xe000
ALLOWED_SECTORS=(HOOK_SECTOR,VENDOR_SECTOR,CHECK_SECTOR)
ERASE=4
WRITE=3
WRITE_CHUNK=32
PATCH_SHA_V1="33cb0236653ed9ccd1001b39efae1869740135288df29978122cda36bff7a0d5"
PATCH_SHA="da4ce95d753e5ae08afcd9430a5cdec3869107ea49ee0be9b87cbb7755ac0f4e"
TXN={"target":"Ultimate 2 Wireless receiver v1.06","stock":STOCK_SHA,"patch":PATCH_SHA,
     "sectors":list(ALLOWED_SECTORS)}

def pad_image(app):
    if len(app)>ERASE_END-APP:raise ValueError("application too long")
    return app.ljust(ERASE_END-APP,b"\xff")

def candidate_image(stock,legacy=False):
    """Apply only the pinned hooks and our code tail; validate full digest."""
    if len(stock)!=APP_SIZE or digest(stock)!=STOCK_SHA:raise ValueError("stock receiver SHA256 mismatch")
    d=CANDIDATE_V1 if legacy else CANDIDATE
    patch_sha=PATCH_SHA_V1 if legacy else PATCH_SHA
    hooks={n:v for n,v in HOOKS.items() if not legacy or n!="hook_vendor"}
    if (d["format"]!="9bitdo-receiver-experimental-v1" or d["base_sha256"]!=STOCK_SHA
            or d["patched_sha256"]!=patch_sha or d["tail_address"]!=APP_END or set(d["hooks"])!=set(hooks)):
        raise ValueError("candidate manifest mismatch")
    b=bytearray(stock)
    for name,(offset,expected) in hooks.items():
        entry=d["hooks"][name]
        new=bytes.fromhex(entry["replacement"])
        if entry["offset"]!=offset or len(new)!=4 or stock[offset:offset+4]!=expected:
            raise ValueError("hook does not match stock")
        b[offset:offset+4]=new
    size=struct.unpack_from("<I",b,0x18)[0]
    if size!=0x9d74 or b[8:12]!=b"KNLT" or int.from_bytes(b[0x1c:0x1e],"little")!=PID:
        raise ValueError("receiver image header mismatch")
    struct.pack_into("<II",b,size-4,zlib.crc32(b[:size-4])^0xffffffff,sum(b[:size-4])&0xffffffff)
    tail=bytes.fromhex(d["tail"])
    if len(tail)!=(468 if legacy else 488) or digest(b+tail)!=patch_sha:raise ValueError("candidate image SHA256 mismatch")
    old,new=pad_image(stock),pad_image(bytes(b)+tail)
    if set(dirty_sectors(old,new))!=(set(ALLOWED_SECTORS)-({VENDOR_SECTOR} if legacy else set())):raise ValueError("unexpected changed sectors")
    if new[:SECTOR]!=old[:SECTOR]:raise ValueError("boot recovery header changed")
    return new

def slice_sector(image,addr):
    if addr%SECTOR or not APP<=addr<ERASE_END:raise ValueError("invalid sector")
    off=addr-APP
    return image[off:off+SECTOR]

def dirty_sectors(current,want):
    if len(current)!=ERASE_END-APP or len(want)!=len(current):raise ValueError("invalid full image size")
    return [a for a in range(APP,ERASE_END,SECTOR) if slice_sector(current,a)!=slice_sector(want,a)]

def state(current,stock,patched,interrupted=False,previous=None):
    if current==stock:return "STOCK"
    if current==patched:return "PATCHED"
    if previous is not None and current==previous:return "PATCHED_V1"
    if interrupted and set(dirty_sectors(current,stock))<=set(ALLOWED_SECTORS):
        # A local transaction record is required. No general-purpose force mode.
        return "INTERRUPTED"
    raise ValueError("unknown receiver image: refused (no force option)")

def mutation_packet(cmd,addr,payload=b""):
    if cmd==ERASE:
        if addr not in ALLOWED_SECTORS or payload:raise ValueError("forbidden erase")
        length,total,crc=0,SECTOR,0
    elif cmd==WRITE:
        if not 1<=len(payload)<=WRITE_CHUNK or not any(a<=addr<addr+len(payload)<=a+SECTOR for a in ALLOWED_SECTORS):
            raise ValueError("forbidden write")
        length=total=len(payload);crc=crc16(payload)
    else:raise ValueError("forbidden command")
    # 64-byte boot report + report ID, same framing as verified upstream.
    return (bytes((0,5))+struct.pack("<HHHHII",cmd,0,length,crc,total,addr)+payload).ljust(65,b"\0")

class ReceiverBoot(ReadOnlyBoot):
    def mutate(self,cmd,addr,payload=b""):
        p=mutation_packet(cmd,addr,payload)
        # Never retry an uncertain flash mutation. A fresh verified restore can
        # repair a partial transaction; repeated blind writes are not safe.
        for _ in range(64):
            if not self.d.read(64,1):break
        else:raise IOError("unexpected queued HID traffic")
        if self.d.write(p)!=len(p):raise IOError(f"HID short write at {addr:#x}")
        deadline=time.monotonic()+(10 if cmd==ERASE else 2)
        while time.monotonic()<deadline:
            r=bytes(self.d.read(64,50))
            if not r:continue
            if len(r)<18 or r[:2]!=b"\x00\x05" or int.from_bytes(r[4:6],"little")!=cmd:
                raise IOError("unexpected flash response")
            if int.from_bytes(r[2:4],"little")!=0:raise IOError("flash response reports failure")
            return
        raise IOError(f"flash acknowledgement timed out at {addr:#x}")

    def erase(self,addr):self.mutate(ERASE,addr)
    def program(self,addr,data):self.mutate(WRITE,addr,data)

def read_progress(boot,start,size,label):
    data=bytearray()
    while len(data)<size:
        n=min(SECTOR,size-len(data));data+=boot.read(start+len(data),n)
        print(f"\r{label}: {len(data)}/{size} bytes",end="",flush=True)
    print()
    return bytes(data)

def verify_perimeter(boot):
    if boot.pid()!=PID:raise ValueError("wrong logical PID: receiver only")
    if digest(read_progress(boot,0,APP,"ブートローダー"))!=BOOT_SHA:raise ValueError("bootloader SHA256 mismatch")
    meta=boot.read(META,0x34)
    if meta!=b"\xff"*0x34 and (crc16(meta[:0x30])!=int.from_bytes(meta[0x30:0x32],"little") or
              int.from_bytes(meta[0x18:0x1c],"little")!=0):
        raise ValueError("update metadata not verified idle")
    stock=read_progress(boot,STAGING,APP_SIZE,"純正復旧用コピー")
    if digest(stock)!=STOCK_SHA:raise ValueError("stock recovery staging SHA256 mismatch")
    return stock

def save_exact(path,data):
    """Persist a recovery copy before flash mutation; never overwrite other data."""
    if path.exists():
        if not path.is_file() or path.read_bytes()!=data:raise ValueError(f"backup differs: {path}")
    else:
        with path.open("xb") as f:
            f.write(data);f.flush();os.fsync(f.fileno())
    if path.read_bytes()!=data:raise IOError("backup readback failed")

def txn_bytes():return (json.dumps(TXN,sort_keys=True)+"\n").encode()

def backup_paths(root):
    root.mkdir(parents=True,exist_ok=True)
    return root/"receiver-stock-v1.06.bin",root/"receiver-install-transaction.json"

def verified_backup(root,stock):
    b,j=backup_paths(root)
    save_exact(b,stock)
    print(f"純正バックアップ照合済み: {b}")
    return b,j

def known_transaction(j,b,stock):
    return j.is_file() and b.is_file() and j.read_bytes()==txn_bytes() and b.read_bytes()==stock

def write_application(boot,current,want):
    changed=set(dirty_sectors(current,want))
    if not changed:return []
    if not changed<=set(ALLOWED_SECTORS):raise ValueError("attempt to change forbidden sector")
    # Invalidate the checksum sector first. Never erase the header sector.
    # This prevents a partial hook update booting against an old valid checksum.
    order=[CHECK_SECTOR]+sorted(changed-{CHECK_SECTOR})
    for addr in order:
        print(f"消去 0x{addr:05x}",flush=True);boot.erase(addr)
        if boot.read(addr,SECTOR)!=b"\xff"*SECTOR:raise IOError("erase readback mismatch")
    # Write hook changes first and checksum sector second; CRC/sum share the
    # same 32-byte chunk. It must be the last programmed chunk.
    for addr in sorted(changed-{CHECK_SECTOR})+[CHECK_SECTOR]:
        data=slice_sector(want,addr);offsets=list(range(0,SECTOR,WRITE_CHUNK))
        offsets.sort(key=lambda off: addr+off<=CHECKSUM<addr+off+WRITE_CHUNK)
        for off in offsets:
            chunk=data[off:off+WRITE_CHUNK]
            if chunk!=b"\xff"*len(chunk):boot.program(addr+off,chunk)
        if boot.read(addr,SECTOR)!=data:raise IOError(f"sector readback failed at 0x{addr:05x}")
        print(f"書込み・照合 OK 0x{addr:05x}",flush=True)
    if read_progress(boot,APP,ERASE_END-APP,"全アプリ照合")!=want:raise IOError("full application readback mismatch")
    return order

def inspect_receiver(boot,root):
    stock=verify_perimeter(boot)
    want_stock=pad_image(stock);want_patch=candidate_image(stock)
    b,j=verified_backup(root,stock)
    current=read_progress(boot,APP,ERASE_END-APP,"現在のアプリと末尾")
    current_state=state(current,want_stock,want_patch,known_transaction(j,b,stock),candidate_image(stock,True))
    return current_state,current,want_stock,want_patch,b,j,stock

def run(mode,root,confirm=input,hid_module=None):
    if hid_module is None:import hid as hid_module
    enter_receiver(hid_module)
    dev=open_hid(hid_module,unique(hid_module,BOOT));boot=ReceiverBoot(dev)
    started=False
    try:
        cur,current,old,new,b,j,stock=inspect_receiver(boot,root)
        print(f"現在の状態: {cur}\n受信機 v1.06 / ブートローダー・復旧コピー一致")
        print("変更可能な範囲: 0x6000 / 0xc000 / 0xe000（実際に異なるセクタのみ）")
        if mode=="inspect":
            print("PASS: 読み取りと純正バックアップ完了。デバイス書込みなし。");return 0
        if mode=="install":
            if cur=="PATCHED":print("すでに候補と一致。書込みなし。");return 0
            if cur not in ("STOCK","PATCHED_V1"):raise ValueError("途中状態です。先に純正へ復旧してください")
            target=new;phrase="INSTALL RECEIVER"
        elif mode=="restore":
            if cur=="STOCK":print("すでに純正と一致。書込みなし。");return 0
            target=old;phrase="RESTORE RECEIVER"
        else:raise ValueError("unknown operation")
        print("限られた実機で検証した開発版です。自己責任で実行してください。動作不能になる可能性・復旧できない可能性があります。")
        print("AC電源接続を確認し、純正ソフトを終了。本体はOFF・USBを外したまま。受信機を抜かないでください。")
        if confirm(f"本当に受信機だけ変更するなら {phrase} と入力: ").strip()!=phrase:
            print("キャンセル。書込みなし。");return 0
        if read_progress(boot,APP,ERASE_END-APP,"実行直前の再照合")!=current:
            raise ValueError("device state changed after confirmation")
        if verify_perimeter(boot)!=stock:raise ValueError("recovery source changed")
        save_exact(j,txn_bytes())
        started=True
        write_application(boot,current,target)
        if verify_perimeter(boot)!=stock:raise IOError("post-program perimeter verification failed")
        try:j.unlink()
        except OSError:print("注意: 完了済みの取引記録を削除できませんでした。")
        print("PASS: 全アプリ・純正復旧コピー・ブートローダー照合済み。")
        print("受信機を抜き差しして通常動作を実機確認してください。")
        return 0
    except BaseException as e:
        print(f"FAIL: {e}")
        if started:
            print("書込み途中の可能性があります。受信機を挿したまま、PCをスリープさせず、スクショを送ってください。")
            print("通常動作が確認できるまでは本体ファームを書き換えないでください。")
            print("同じツールの純正復旧モードは、確認された復旧コピーとローカルの取引記録に限定します。")
        else:print("書込みは開始していません。")
        return 1
    finally:dev.close()

def self_test():
    assert len(mutation_packet(ERASE,HOOK_SECTOR))==65
    assert len(mutation_packet(WRITE,CHECK_SECTOR,b"\x00"*32))==65
    for addr in (0,APP,0x7000,META,STAGING):
        try:mutation_packet(ERASE,addr)
        except ValueError:pass
        else:raise AssertionError("forbidden sector accepted")
    assert CANDIDATE["patched_sha256"]==PATCH_SHA
    assert len(bytes.fromhex(CANDIDATE["tail"]))==488
    assert bytes.fromhex(CANDIDATE["tail"]).startswith(bytes.fromhex(CANDIDATE_V1["tail"]))
    print("9BitDo receiver installer: pinned manifest and mutation boundaries OK")

def main():
    if "--self-test" in sys.argv:
        self_test();return 0
    print("9BitDo Studio / 受信機の段階的実機検証\n対象: Ultimate 2 Wireless 2.4GHz 受信機 v1.06 のみ")
    print("1: 読み取り検査＋PC上に純正バックアップ（書込みなし）")
    print("2: 受信機の設定通信対応版へ更新（以前の実験版も対応）")
    print("3: 受信機だけ純正v1.06へ復旧")
    choice=input("番号を選択: ").strip()
    if choice not in ("1","2","3"):print("キャンセル");return 1
    input("純正ソフトを終了。本体OFF、本体USBを外し、受信機だけを接続してEnter: ")
    root=(Path(sys.executable).resolve().parent if getattr(sys,"frozen",False) else Path.cwd())/"9bitdo-recovery"
    try:rc=run({"1":"inspect","2":"install","3":"restore"}[choice],root)
    except BaseException as e:print(f"FAIL: {e}");rc=1
    input("Enterで終了: ")
    return rc
if __name__=="__main__":raise SystemExit(main())

