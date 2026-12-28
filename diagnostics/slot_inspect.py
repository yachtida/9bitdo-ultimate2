"""Read-only 9BitDo configuration slot inspector. Never sends erase/write/reload."""
from __future__ import annotations
import hashlib,json,struct,sys,zlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"config"))
from device import Device,AREA,backup_directory,decode_with_journal
from profile import HEADER,RECORD,MAGIC,VERSION,decode
BODY_SIZE=4*22*RECORD.size
def classify(raw):
    result={"len":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),"header_hex":raw[:HEADER.size].hex()}
    if len(raw)!=AREA:
        result["classification"]="short-read";return result
    if raw==b"\xff"*AREA:
        result["classification"]="erased";return result
    magic,ver,size,crc=HEADER.unpack_from(raw)
    actual=zlib.crc32(raw[HEADER.size:HEADER.size+BODY_SIZE])
    result.update(magic_hex=magic.hex(),version=ver,body_size=size,expected_crc=f"{crc:08x}",actual_crc=f"{actual:08x}")
    try:decode(raw[:HEADER.size+BODY_SIZE]);decode_with_journal(raw)
    except (ValueError,struct.error) as e:
        result.update(classification="invalid",error=str(e))
    else:result["classification"]="valid"
    return result
def snapshot(device):
    report={"format":"9bitdo-slot-diagnostic-v1","probe":device.probe()}
    cfg=device.config()
    report["stock_macro"]={"flag":hex(struct.unpack_from("<I",cfg,932)[0]),"count":cfg[936]}
    raw1=device.slot();raw2=device.slot()
    raw=[raw1,raw2]
    if raw1!=raw2:raw.append(device.slot())
    report["stable"]=all(x==raw[0] for x in raw)
    report["slot_reads"]=[{**classify(x),"data_hex":x.hex()} for x in raw]
    return report
def main():
    print("9BitDo Studio / 設定領域の読み取り専用診断")
    print("ファーム・設定領域への書き込みは一切行いません。")
    print("純正ソフトとStudioを閉じ、通常の2.4GHz接続でコントローラーから手を離してください。")
    input("準備できたらEnter: ")
    out=(Path(sys.executable).resolve().parent if getattr(sys,"frozen",False) else Path.cwd())/"9bitdo-slot-diagnostic.json"
    try:
        d=Device()
        try:report=snapshot(d)
        finally:d.close()
        backups=[]
        for f in sorted(backup_directory().glob("9bitdo-slot-backup-*.bin"),reverse=True)[:8]:
            try:
                if f.stat().st_size==AREA:backups.append({"name":f.name,**classify(f.read_bytes())})
            except OSError:pass
        report["recent_backup_metadata"]=backups
        # Keep the complete diagnostic beside the executable, never upload it.
        out.write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding="utf-8")
        print("読み取り結果:",[r["classification"] for r in report["slot_reads"]],"安定:",report["stable"])
        print("保存先:",out)
        print("診断JSONを共有してください。デバイス書き込みなし。")
        rc=0
    except Exception as e:
        print("FAIL:",e);rc=1
    input("Enterで終了: ")
    return rc
if __name__=="__main__":
    if "--self-test" in sys.argv:
        from profile import encode,defaults
        raw=encode(defaults()).ljust(AREA,b"\xff")
        assert classify(raw)["classification"]=="valid"
        assert classify(b"\xff"*AREA)["classification"]=="erased"
        body_broken=bytearray(raw);body_broken[500]^=1
        assert classify(bytes(body_broken))["classification"]=="invalid"
        broken=bytearray(raw);broken[8]^=1
        assert classify(bytes(broken))["classification"]=="invalid"
        class ReadOnly:
            def __init__(self):self.reads=0
            def probe(self):return {"valid":True,"unused":True}
            def config(self):return bytes(1592)
            def slot(self):self.reads+=1;return raw
        fake=ReadOnly();r=snapshot(fake)
        assert fake.reads==2 and r["stable"] and r["slot_reads"][0]["classification"]=="valid"
        print("read-only inspector self-test passed");raise SystemExit(0)
    raise SystemExit(main())
