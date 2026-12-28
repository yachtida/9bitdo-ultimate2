"""Build an experimental 9BitDo v1.10 controller patch from a locally supplied
stock .dat and offline profile. Produces patch metadata, no USB or flashing.
"""
from pathlib import Path
import argparse,hashlib,json,os,shutil,struct,subprocess,tempfile,zlib,sys
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(ROOT/"config"))
from profile import decode,validate
SHA="43d8cd222586f8a118d867cb60b0711dee504aed1354d548958d0e985dac30e7"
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
SYMS={"stock_24g_init":0xff94,"stock_config_dispatch":0x11d8c,"stock_config_usb_send":0x10f68,"stock_config_rf_send":0x143c,"stock_flash_write":0xe8f4,"stock_rf_ring_head":0x13d8,"stock_rf_tx":0x1360,"stock_rf_stick_send":0xe40,"stock_rf_stick_build":0xde8,"stock_rf_start":0xdb0,"stock_rf_set_link":0xfea4}
def digest(b):return hashlib.sha256(b).hexdigest()
def load_stock(p):
    b=p.read_bytes()
    if len(b)==145436:b=b[28:]
    if len(b)!=0x23800 or digest(b)!=SHA:raise ValueError("not known stock v1.10 image")
    return b
def gen_profile(p):
    validate(p)
    rows=[]
    for layer in p:
        rows.append("{"+",".join("{.kind=%d,.length=%d,.gap_ms=%d,.modifiers=%d,.code={%s}}"%(b["kind"],len(b["codes"]),b["gap"],b["mods"],",".join(map(str,b["codes"])) or "0") for b in layer)+"}")
    return '#include "remap.h"\nconst Profile new_profile={.map={'+",".join(rows)+"}};\n"
def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument("--stock",type=Path,required=True);ap.add_argument("--profile",type=Path,required=True);ap.add_argument("--out",type=Path,required=True);a=ap.parse_args()
    base=load_stock(a.stock);p=decode(a.profile.read_bytes()) if a.profile.suffix==".u2wl" else validate(json.loads(a.profile.read_text()))
    for name,(off,expected) in HOOKS.items():
        if base[off:off+4]!=expected:raise ValueError(f"{name}: stock instructions mismatch: {base[off:off+4].hex()}")
    tc=os.environ.get("TC32_BIN")
    def tool(name):
        t=str(Path(tc)/("tc32-elf-"+name)) if tc else shutil.which("tc32-elf-"+name)
        if not t:raise RuntimeError("TC32 toolchain not available")
        return t
    def run(*args):subprocess.run([str(i) for i in args],check=True)
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp);gcc=tool("gcc");ld=tool("ld");oc=tool("objcopy")
        (d/"profile.c").write_text(gen_profile(p))
        flags=["-std=gnu99","-Os","-Wall","-Werror","-ffreestanding","-fno-builtin","-fno-jump-tables","-I",ROOT/"core"]
        for src,obj in [(HERE/"keyboard_tx.c","tx"),(ROOT/"core/remap.c","remap"),(HERE/"store.c","store"),(d/"profile.c","profile")]:
            run(gcc,*flags,"-c",src,"-o",d/(obj+".o"))
        run(gcc,"-x","assembler-with-cpp","-c",HERE/"hooks.s","-o",d/"hooks.o")
        libgcc=subprocess.check_output([gcc,"-print-libgcc-file-name"],text=True).strip()
        run(ld,"-N","-T",HERE/"link.ld","--no-check-sections",*[x for n,v in SYMS.items() for x in ("--defsym",f"{n}={v:#x}")],*[d/(n+".o") for n in ("tx","remap","store","profile","hooks")],libgcc,"-o",d/"patch.elf")
        def sec(name):
            f=d/(name+".bin");run(oc,"-O","binary","-j","."+name,d/"patch.elf",f);return f.read_bytes()
        hooks={n:sec(n) for n in HOOKS};cave=sec("cave")
        cave_off=0xa040-0x5000;limit=0xd000-0xa040
        if not 0<len(cave)<=limit or any(base[cave_off:cave_off+len(cave)]):raise ValueError("invalid code cave")
        b=bytearray(base)
        for n,(off,expected) in HOOKS.items():
            if len(hooks[n])!=4:raise ValueError("invalid hook size")
            b[off:off+4]=hooks[n]
        b[cave_off:cave_off+len(cave)]=cave
        size=struct.unpack_from("<I",b,0x18)[0]
        if size!=0x17a64 or b[8:12]!=b"KNLT":raise ValueError("invalid image header")
        struct.pack_into("<I",b,size-4,zlib.crc32(b[:size-4])^0xffffffff)
        struct.pack_into("<I",b,size,sum(b[:size-4])&0xffffffff)
        allowed=set(range(size-4,size+4))|set(range(cave_off,cave_off+len(cave)))
        for off,_ in HOOKS.values():allowed.update(range(off,off+4))
        if any(i not in allowed for i,(x,y) in enumerate(zip(base,b)) if x!=y):raise ValueError("unexpected changed byte")
        a.out.write_text(json.dumps({"format":"9bitdo-controller-experimental-v1","status":"UNTESTED_DO_NOT_FLASH","base_sha256":SHA,"hooks":{n:{"offset":HOOKS[n][0],"replacement":v.hex()} for n,v in hooks.items()},"cave_address":0xa040,"cave":cave.hex(),"patched_sha256":digest(b)},indent=2)+"\n")
        print(f"Verified patch: {len(cave)}/{limit} B code cave, {len(hooks)} hooks; no USB or flash writes.")
if __name__=="__main__":main()
