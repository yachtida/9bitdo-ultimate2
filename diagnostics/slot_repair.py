"""Explicit settings-only recovery for a verified known damaged sample."""
from __future__ import annotations
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"config"))
from device import Device,damaged_sample_match,has_valid_automatic_backup,AREA
from profile import ff14_preset,encode,BUTTONS

def eligible(d):
    s=d._guard()
    raw=d.slot()
    if s["valid"] or not damaged_sample_match(raw) or not has_valid_automatic_backup() or d.slot()!=raw:
        raise RuntimeError("既知の破損設定・安定した読み取り・過去のバックアップをすべて確認できません。書き込みなし。")
    return raw

def main():
    print("9BitDo Studio / 既知の設定破損の復旧")
    print("対象: カスタム本体 v1.10 + 受信機 v1.06, 通常の2.4GHz接続のみ")
    print("設定領域だけを復旧します。ファームウェアは変更しません。")
    print("Studio、純正ソフト、ゲームを閉じ、ボタンから手を離してください。")
    input("準備できたらEnter: ")
    try:
        d=Device()
        try:
            eligible(d)
            print("PASS: 既知の破損設定と既存の有効なバックアップを確認。")
            print("破損領域を別途バックアップして、15ms・標準L3/R3・キーボード3レイヤーのサンプルで置換します。")
            print("復旧中はUSBを抜かず、コントローラーを動かさないでください。")
            if input("復旧する場合は REPAIR SETTINGS と入力: ")!="REPAIR SETTINGS":
                print("キャンセル。書き込みなし。");return 1
            result=d.save(ff14_preset(),repair=True)
            print("PASS: 設定の保存・読み戻し・本体側のCRC検証が完了しました。")
            print("破損していた領域のバックアップ:",result["backup_path"])
            print("本体の電源を入れ直し、Studioから設定を読み込んで確認してください。")
        finally:d.close()
        rc=0
    except Exception as e:print("FAIL:",e);rc=1
    input("Enterで終了: ")
    return rc

if __name__=="__main__":
    if "--self-test" in sys.argv:
        p=ff14_preset()
        for n in ("L4","R4"):p[0][BUTTONS.index(n)]["gap"]=10
        raw=bytearray(encode(p).ljust(AREA,b"\xff"))
        raw[734]=1;raw[735]=0;raw[990]=1
        assert damaged_sample_match(bytes(raw))
        raw[50]^=1;assert not damaged_sample_match(bytes(raw))
        print("Known damaged slot recognition self-test passed.");raise SystemExit(0)
    raise SystemExit(main())
