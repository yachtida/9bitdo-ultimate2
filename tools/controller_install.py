"""Stage-two Ultimate 2 Wireless controller v1.10 hardware qualification.
Requires receiver stage to have succeeded with normal stock-controller input.
Applies only our pinned standard-profile patch to stock bytes from the user's
controller. No proprietary firmware image or arbitrary write/force option.
Boot protocol based on MIT upstream: ClosetPie107/8bitdo-ultimate2-custom-firmware.
"""
from __future__ import annotations
import json,struct,sys,time,zlib
from pathlib import Path
from preflight import ReadOnlyBoot,open_hid,unique,TARGET,BOOT,crc16,digest
from receiver_install import read_progress,save_exact
from controller_candidate import CANDIDATE

PID,APP_SIZE,BOOT_SHA,STOCK_SHA,META=TARGET["controller"]
APP=0x5000
SECTOR=0x1000
APP_END=APP+APP_SIZE
ERASE_END=0x29000
CHECKSUM=APP+0x17a64
CHECK_SECTOR=CHECKSUM//SECTOR*SECTOR
WRITE_CHUNK=32
COMMIT_ADDR=CHECKSUM//WRITE_CHUNK*WRITE_CHUNK
CAVE=0xa040
CAVE_LIMIT=0xd000-CAVE
HOOKS={
 "hook_ring":(0x2ee,bytes.fromhex("01907398")),
 "hook_config_rf":(0xb96,bytes.fromhex("1190f998")),
 "hook_config_usb":(0xd034,bytes.fromhex("ff97aa9e")),
 "hook_init":(0x89ec,bytes.fromhex("0290d29a")),
 "hook_stack":(0xd4,bytes.fromhex("00808400")),
 "hook_scan":(0x622,bytes.fromhex("2c5080a3")),
 "hook_report":(0x6ae,bytes.fromhex("330e3758")),
 "hook_queue":(0x6be,bytes.fromhex("00904f9e")),
 "hook_send":(0x372,bytes.fromhex("0090659d")),
 "hook_ack":(0xcae,bytes.fromhex("0f90f998")),
}
ALLOWED=(0x5000,0xa000,0xb000,0xc000,0xd000,0x12000,0x1c000)
PATCH_SHA="4a99dfaf90f9443057cc69e29771f11422033c77cbaa8f529298c12cb34127f7"
ERASE=4
WRITE=3
TXN={"target":"Ultimate 2 Wireless controller v1.10","stock":STOCK_SHA,"patch":PATCH_SHA,"sectors":list(ALLOWED)}

def pad_image(app):
    if len(app)!=APP_SIZE:raise ValueError("controller image length")
    return app.ljust(ERASE_END-APP,b"\xff")
def sector(image,addr):
    if addr%SECTOR or not APP<=addr<ERASE_END:raise ValueError("invalid sector")
    off=addr-APP
    return image[off:off+SECTOR]
def dirty_sectors(current,want):
    if len(current)!=ERASE_END-APP or len(want)!=len(current):raise ValueError("invalid complete app length")
    return [a for a in range(APP,ERASE_END,SECTOR) if sector(current,a)!=sector(want,a)]
def candidate_image(stock):
    d=CANDIDATE
    if len(stock)!=APP_SIZE or digest(stock)!=STOCK_SHA:raise ValueError("stock controller SHA256 mismatch")
    if (d["format"]!="9bitdo-controller-experimental-v1" or d["base_sha256"]!=STOCK_SHA or
        d["patched_sha256"]!=PATCH_SHA or d["cave_address"]!=CAVE or set(d["hooks"])!=set(HOOKS)):
        raise ValueError("candidate manifest mismatch")
    b=bytearray(stock)
    for n,(off,expected) in HOOKS.items():
        h=d["hooks"][n];replacement=bytes.fromhex(h["replacement"])
        if h["offset"]!=off or len(replacement)!=4 or b[off:off+4]!=expected:raise ValueError("stock hook mismatch")
        b[off:off+4]=replacement
    c=bytes.fromhex(d["cave"]);off=CAVE-APP
    if len(c)!=8744 or len(c)>CAVE_LIMIT or any(stock[off:off+len(c)]):raise ValueError("invalid code cave")
    b[off:off+len(c)]=c
    n=struct.unpack_from("<I",b,0x18)[0]
    if n!=0x17a64 or b[8:12]!=b"KNLT" or int.from_bytes(b[0x1c:0x1e],"little")!=PID:
        raise ValueError("invalid controller header")
    if b[n+4:]!=stock[n+4:]:raise ValueError("RISC-V peer changed")
    struct.pack_into("<II",b,n-4,zlib.crc32(b[:n-4])^0xffffffff,sum(b[:n-4])&0xffffffff)
    if digest(b)!=PATCH_SHA:raise ValueError("candidate SHA256 mismatch")
    old,new=pad_image(stock),pad_image(bytes(b))
    if set(dirty_sectors(old,new))!=set(ALLOWED):raise ValueError("unexpected changed sectors")
    # Only known hooks, own cave, and original code checksum bytes can change.
    allowed=set(range(off,off+len(c)))|set(range(n-4,n+4))
    for hook,_ in HOOKS.values():allowed.update(range(hook,hook+4))
    if any(i not in allowed for i,(a,z) in enumerate(zip(stock,b)) if a!=z):raise ValueError("unexpected image changes")
    return new
def state(current,stock,patched,interrupted=False):
    if current==stock:return "STOCK"
    if current==patched:return "PATCHED"
    if interrupted and set(dirty_sectors(current,stock))<=set(ALLOWED):return "INTERRUPTED"
    raise ValueError("unknown controller firmware: refused, no force option")
def mutation_packet(cmd,addr,payload=b""):
    if cmd==ERASE:
        if addr not in ALLOWED or payload:raise ValueError("forbidden erase")
        l,total,crc=0,SECTOR,0
    elif cmd==WRITE:
        if not 1<=len(payload)<=WRITE_CHUNK or not any(a<=addr<addr+len(payload)<=a+SECTOR for a in ALLOWED):
            raise ValueError("forbidden write")
        l=total=len(payload);crc=crc16(payload)
    else:raise ValueError("forbidden command")
    return (bytes((0,5))+struct.pack("<HHHHII",cmd,0,l,crc,total,addr)+payload).ljust(65,b"\0")
class ControllerBoot(ReadOnlyBoot):
    def mutate(self,cmd,addr,payload=b""):
        p=mutation_packet(cmd,addr,payload)
        for _ in range(64):
            if not self.d.read(64,1):break
        else:raise IOError("unexpected queued HID traffic")
        if self.d.write(p)!=len(p):raise IOError(f"HID short write at {addr:#x}")
        deadline=time.monotonic()+(10 if cmd==ERASE else 2)
        # No mutation replay on an ambiguous response.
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

def verify_perimeter(boot):
    if boot.pid()!=PID:raise ValueError("wrong logical PID: controller only")
    if digest(read_progress(boot,0,APP,"ブートローダー"))!=BOOT_SHA:raise ValueError("bootloader SHA256 mismatch")
    meta=boot.read(META,0x34)
    if meta!=b"\xff"*0x34 and (crc16(meta[:0x30])!=int.from_bytes(meta[0x30:0x32],"little") or
                                int.from_bytes(meta[0x18:0x1c],"little")!=0):
        raise ValueError("update metadata not verified idle")
    return meta

def txn_bytes():return (json.dumps(TXN,sort_keys=True)+"\n").encode()
def inspect_controller(boot,root):
    meta=verify_perimeter(boot)
    current=read_progress(boot,APP,ERASE_END-APP,"現在の本体アプリと末尾")
    root.mkdir(parents=True,exist_ok=True);b=root/"controller-stock-v1.10.bin";j=root/"controller-install-transaction.json"
    if digest(current[:APP_SIZE])==STOCK_SHA and current[APP_SIZE:]==b"\xff"*(ERASE_END-APP_END):
        save_exact(b,current[:APP_SIZE])
    if not b.is_file() or digest(b.read_bytes())!=STOCK_SHA:
        raise ValueError("verified local stock backup required; cannot reconstruct an unknown image")
    stock=b.read_bytes();old=pad_image(stock);new=candidate_image(stock)
    known=j.is_file() and j.read_bytes()==txn_bytes()
    current_state=state(current,old,new,known)
    print(f"純正バックアップ照合済み: {b}")
    return current_state,current,old,new,b,j,meta

def erase_verified(boot,addr):
    print(f"消去 0x{addr:05x}",flush=True);boot.erase(addr)
    if boot.read(addr,SECTOR)!=b"\xff"*SECTOR:raise IOError("erase readback mismatch")
def write_sector(boot,addr,data,skip=None):
    for off in range(0,SECTOR,WRITE_CHUNK):
        if addr+off==skip:continue
        chunk=data[off:off+WRITE_CHUNK]
        if chunk!=b"\xff"*WRITE_CHUNK:boot.program(addr+off,chunk)
    expected=data if skip is None else data[:skip-addr]+b"\xff"*WRITE_CHUNK+data[skip-addr+WRITE_CHUNK:]
    if boot.read(addr,SECTOR)!=expected:raise IOError(f"sector readback failed at {addr:#x}")
    print(f"書込み・照合 OK 0x{addr:05x}",flush=True)

def write_application(boot,current,want):
    changed=set(dirty_sectors(current,want))
    if not changed:return []
    if not changed<=set(ALLOWED):raise ValueError("forbidden changed sector")
    # The checksum sector is made invalid first. All its non-commit data is
    # written and checked immediately, preserving the peer bytes. The header
    # sector is the last sector erased and rebuilt. The CRC+sum commit chunk
    # is written only after all other sectors have passed readback.
    erase_verified(boot,CHECK_SECTOR)
    write_sector(boot,CHECK_SECTOR,sector(want,CHECK_SECTOR),skip=COMMIT_ADDR)
    order=[a for a in sorted(changed) if a not in (APP,CHECK_SECTOR)]
    if APP in changed:order.append(APP)
    for addr in order:
        erase_verified(boot,addr);write_sector(boot,addr,sector(want,addr))
    off=COMMIT_ADDR-APP
    commit=want[off:off+WRITE_CHUNK]
    if commit==b"\xff"*WRITE_CHUNK:raise ValueError("invalid commit chunk")
    boot.program(COMMIT_ADDR,commit)
    if boot.read(CHECK_SECTOR,SECTOR)!=sector(want,CHECK_SECTOR):raise IOError("checksum sector verification failed")
    if read_progress(boot,APP,ERASE_END-APP,"全アプリ照合")!=want:raise IOError("full app readback mismatch")
    return [CHECK_SECTOR]+order

def run(mode,root,confirm=input,hid_module=None):
    if hid_module is None:import hid as hid_module
    dev=open_hid(hid_module,unique(hid_module,BOOT));boot=ControllerBoot(dev)
    started=False
    try:
        cur,current,old,new,b,j,meta=inspect_controller(boot,root)
        print(f"現在の状態: {cur}\n本体 v1.10 / ブートローダー一致")
        print("変更対象: "+", ".join(f"0x{x:05x}" for x in ALLOWED))
        if mode=="inspect":
            print("PASS: 読み取りと純正バックアップ完了。デバイス書込みなし。");return 0
        if mode=="install":
            if cur=="PATCHED":print("すでに候補と一致。書込みなし。");return 0
            if cur!="STOCK":raise ValueError("途中状態です。先に純正へ復旧してください")
            target=new;phrase="INSTALL CONTROLLER"
        elif mode=="restore":
            if cur=="STOCK":print("すでに純正と一致。書込みなし。");return 0
            target=old;phrase="RESTORE CONTROLLER"
        else:raise ValueError("unknown operation")
        print("限られた実機で検証した開発版です。自己責任で実行してください。本体が動作不能になり、復旧できない可能性があります。")
        print("受信機は外したまま。PCはAC電源接続、コントローラーはUSB接続を維持してください。")
        if confirm(f"本当に本体だけ変更するなら {phrase} と入力: ").strip()!=phrase:
            print("キャンセル。書込みなし。");return 0
        if read_progress(boot,APP,ERASE_END-APP,"実行直前の本体再照合")!=current:
            raise ValueError("device state changed after confirmation")
        if verify_perimeter(boot)!=meta or b.read_bytes()!=old[:APP_SIZE]:raise ValueError("boot metadata or backup changed")
        save_exact(j,txn_bytes())
        started=True;write_application(boot,current,target)
        if verify_perimeter(boot)!=meta:raise IOError("post-program bootloader/metadata verification failed")
        try:j.unlink()
        except OSError:print("注意: 完了済みの取引記録を削除できませんでした。")
        print("PASS: 全本体アプリ・ブートローダー・更新メタデータ照合済み。")
        print("USBを抜き、通常接続で基本機能を確認してください。")
        return 0
    except BaseException as e:
        print(f"FAIL: {e}")
        if started:
            print("書込み途中の可能性があります。USBを挿したまま、PCをスリープさせず、スクショを送ってください。")
            print("純正復旧は検証済みのローカルバックアップと取引記録に限定されます。")
        else:print("書込みは開始していません。")
        return 1
    finally:dev.close()

def self_test():
    assert CANDIDATE["patched_sha256"]==PATCH_SHA and len(bytes.fromhex(CANDIDATE["cave"]))==8744
    assert len(mutation_packet(ERASE,APP))==65 and len(mutation_packet(WRITE,COMMIT_ADDR,b"\0"*32))==65
    for addr in (0,0x6000,0x1d000,META,0x6b000):
        try:mutation_packet(ERASE,addr)
        except ValueError:pass
        else:raise AssertionError("forbidden erase")
    print("9BitDo controller installer: pinned manifest and mutation boundaries OK")
def main():
    if "--self-test" in sys.argv:self_test();return 0
    print("9BitDo Studio / コントローラー本体の段階的実機検証\n対象: Ultimate 2 Wireless 本体 v1.10 のみ")
    print("1: 読み取り検査＋PC上に純正バックアップ（書込みなし）")
    print("2: 本体だけ実験版へ変更（標準プロファイル・動作保証なし）")
    print("3: 本体だけ純正v1.10へ復旧")
    choice=input("番号を選択: ").strip()
    if choice not in ("1","2","3"):print("キャンセル");return 1
    input("受信機を外し、本体OFF→LB+RBを押しながらUSB接続してEnter: ")
    root=(Path(sys.executable).resolve().parent if getattr(sys,"frozen",False) else Path.cwd())/"9bitdo-recovery"
    try:rc=run({"1":"inspect","2":"install","3":"restore"}[choice],root)
    except BaseException as e:print(f"FAIL: {e}");rc=1
    input("Enterで終了: ");return rc
if __name__=="__main__":raise SystemExit(main())

