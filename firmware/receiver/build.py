"""Build and verify a provisional receiver patch. No USB or flashing operations.
Only a local JSON patch manifest is emitted; not an installable release.
"""
from pathlib import Path
import argparse, hashlib, json, os, shutil, struct, subprocess, tempfile, zlib
HERE=Path(__file__).resolve().parent
SHA="e5bc101ea9b9f1c970a7fbffe4a92261400ad49cbdb58d4190d08a6fd404b3fe"
HOOKS={"hook_rx":(0x12c4,bytes.fromhex("ff97ce9c")),"hook_poll":(0x1cc2,bytes.fromhex("ff97599f")),"hook_vendor":(0x731a,bytes.fromhex("13ab03c1"))}
def digest(b):return hashlib.sha256(b).hexdigest()
def stock(path):
    b=path.read_bytes()
    if len(b)==40476:b=b[28:]
    if digest(b)!=SHA or len(b)!=0x9e00:raise ValueError("receiver image not known stock v1.06")
    return b
def apply(base, hooks, tail):
    if digest(base)!=SHA or not 0<len(tail)<=512 or set(hooks)!=set(HOOKS):raise ValueError("invalid patch")
    b=bytearray(base)
    for n,(off,expected) in HOOKS.items():
        replacement=hooks[n]
        if off<0x1000 or base[off:off+4]!=expected or len(replacement)!=4:raise ValueError("hook mismatch")
        b[off:off+4]=replacement
    size=struct.unpack_from("<I",b,0x18)[0]
    if size!=0x9d74 or b[8:12]!=b"KNLT":raise ValueError("invalid image metadata")
    struct.pack_into("<I",b,size-4,zlib.crc32(b[:size-4])^0xffffffff)
    struct.pack_into("<I",b,size,sum(b[:size-4])&0xffffffff)
    allowed=set(range(size-4,size+4))
    for off,_ in HOOKS.values():allowed.update(range(off,off+4))
    if any(i not in allowed for i,(x,y) in enumerate(zip(base,b)) if x!=y):raise ValueError("unexpected modified byte")
    return bytes(b)+tail
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--stock",type=Path,required=True);ap.add_argument("--out",type=Path,required=True)
    a=ap.parse_args();b=stock(a.stock)
    tc=os.environ.get("TC32_BIN")
    def tool(name):
        t=str(Path(tc)/("tc32-elf-"+name)) if tc else shutil.which("tc32-elf-"+name)
        if not t:raise RuntimeError("TC32 toolchain not found")
        return t
    def run(*cmd):subprocess.run([str(x) for x in cmd],check=True)
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp);gcc=tool("gcc");ld=tool("ld");oc=tool("objcopy")
        run(gcc,"-std=gnu99","-Os","-Wall","-Werror","-ffreestanding","-fno-builtin","-fno-jump-tables","-c",HERE/"keyboard_rx.c","-o",d/"rx.o")
        run(gcc,"-x","assembler-with-cpp","-c",HERE/"hooks.s","-o",d/"hooks.o")
        run(ld,"-N","-T",HERE/"link.ld","--no-check-sections","--defsym","stock_rx_stick=0xc64","--defsym","stock_usb_poll=0x1b78",d/"rx.o",d/"hooks.o","-o",d/"patch.elf")
        def section(name):
            p=d/(name+".bin");run(oc,"-O","binary","-j","."+name,d/"patch.elf",p);return p.read_bytes()
        h={n:section(n) for n in HOOKS};tail=section("tail");patched=apply(b,h,tail)
        manifest={"format":"9bitdo-receiver-experimental-v1","status":"UNTESTED_DO_NOT_FLASH","base_sha256":SHA,"hooks":{n:{"offset":HOOKS[n][0],"replacement":v.hex()} for n,v in h.items()},"tail_address":0xee00,"tail":tail.hex(),"patched_sha256":digest(patched)}
        a.out.write_text(json.dumps(manifest,indent=2)+"\n")
        print(f"Validated patch: {len(tail)}/512 B tail; only 3 stock sites and checksums changed. No flash performed.")
if __name__=="__main__":main()
