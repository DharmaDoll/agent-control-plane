"""Claude Policy Advisor: local skill inspection, approval and control."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import sys

sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
import switch as sw
import mcp_policy as mcp
import skill_scan as scanner
import skill_guard as guard

def settings(args):
    args.demo=False
    return mcp.sources(args)

def summary(args,path,layers):
    result=scanner.scan(path)
    scanner.environment(result,layers)
    result["trust"]=guard.status(args,path,result)
    prior,_=guard.record(args,path)
    result["diff"]=guard.changes(prior,result) if prior else None
    result["path"]=scanner.safe_name(path)
    result["overrides"]={}
    for label,data,_ in layers:
        value=data.get("skillOverrides",{}).get(path.name)
        if value in ("on","off","name-only","user-invocable-only"):
            result["overrides"][label]=value
    return result

def display(result,details=True):
    print(result["path"],"|",result["trust"],"|",result["decision"],
          "|",len(result["files"]),"ファイル",result["bytes"],"bytes")
    if result["overrides"]:
        print("表示設定候補",result["overrides"])
    if result["diff"] is not None:
        for k,v in result["diff"].items():
            if v:
                print(k,*v[:25],("ほか "+str(len(v)-25)+" 件") if len(v)>25 else "")
    if not details:
        return
    for f in result["issues"]:
        print(f["severity"],f["file"]+":"+str(f["line"]),f["advice"])
    if result["truncated"]:
        print("表示上限あり。範囲を分けて審査してください")
    for k,v in result["hosts"].items():
        print("URL候補",k,v["rule"],v["file"],v["line"],v["sources"])
    for k,v in result["mcp"].items():
        print("MCP候補",k,v["rule"],v["file"],v["line"],v["sources"])
    for note in result["environment"]:
        print(note)
    print("SHA-256",result["digest"])
    print("静的な候補のみ。NO_FLAGS も自動承認になりません。")

def control(args,layers):
    key=args.target
    sw.require(scanner.NAME.fullmatch(key),"正規のスキル名を指定してください")
    mode={"enable":"base","manual":"user-invocable-only","disable":"off","quarantine":"off"}[args.action]
    context=scanner.pack(layers)
    if mode!="off":
        found=[x for x in guard.inventory(Path.cwd()) if x[0].casefold()==key.casefold()]
        sw.require(len(found)==1 and found[0][0]==key and found[0][2] in
                   ("policySettings","projectSettings","userSettings"),"対象が不明または同名の候補あり")
        path=found[0][1]
        result=scanner.scan(path)
        state=guard.status(args,path,result)
        sw.require(state in ("conditional","trusted"),"未承認・変更・禁止・区分外。先に審査してください")
        if state=="conditional":
            mode="user-invocable-only"
            print("条件付きのため手動限定")
        context+=result["digest"]+state
        for label,layer,admin in layers:
            prior=layer.get("skillOverrides",{}).get(key)
            if admin and prior=="off":
                raise sw.Stop("管理設定で無効。管理者に相談してください")
            restriction=layer.get("strictPluginOnlyCustomization")
            if admin and (restriction is True or "skills" in (restriction or [])) and found[0][2]!="policySettings":
                raise sw.Stop("管理設定で個人・プロジェクト由来のスキルは無効")
    print("対象はプロジェクトの表示設定。既存の off は維持。実効状態は /skills で確認。")
    sw.run(argparse.Namespace(action="skill",key="skill@"+key,mode=mode,context=context.encode(),
                              apply=args.apply,items=[],local_rules=False))

def run(args):
    sw.require(os.name=="posix","macOS、Linux、WSL2 を使用してください")
    args.registry=scanner.canonical(args.registry)
    if args.action=="hook":
        guard.hook(args)
        return
    if args.action=="hook-config":
        print(json.dumps(guard.guard_config(args,Path(__file__).resolve()),indent=2))
        return
    if args.action=="trial":
        print("隔離試行案（実行・起動なし）\n専用の破棄可能な VM を用意。社内フォルダ、資格情報、ホスト連携は渡さない。"
              "\n合成データのみ使用。Web、MCP、外向き通信を遮断し、必要なモデル経路だけを審査。"
              "\n実行前後の変更・通信要求を点検し、環境を破棄。実端末の制限は解除しない。")
        return
    layers=settings(args)
    if args.action in ("list","audit"):
        rows=guard.inventory(Path.cwd(),args.root)
        names=Counter(row[0].casefold() for row in rows)
        output=[]
        for name,path,source in rows:
            row=dict(name=scanner.safe_name(name),source=source,path=scanner.safe_name(path),
                     duplicate=names[name.casefold()]>1)
            try:
                if source in ("legacy","link"):
                    raise sw.Stop()
                if args.action=="audit":
                    row.update(summary(args,path,layers))
                else:
                    row["trust"]=guard.status(args,path,scanner.scan(path,False))
            except (sw.Stop,OSError,ValueError,KeyError,TypeError,AttributeError,RecursionError):
                row.update(trust="unverified",decision="INCOMPLETE")
            if not args.json:
                print(source,row["name"],row["trust"],"同名注意" if row["duplicate"] else "",row["path"])
                if "files" in row:
                    display(row)
            output.append(row)
        if args.json:
            print(json.dumps(output,ensure_ascii=False))
        else:
            print(len(output),"件。標準3か所と指定された範囲のみ。プラグイン・同期・入れ子は /skills と照合。")
        return
    sw.require(args.target,"スキル名またはディレクトリが必要です")
    if args.action in ("enable","disable","manual","quarantine"):
        control(args,layers)
        return
    path=scanner.canonical(args.target)
    if path.name=="SKILL.md":
        path=path.parent
    result=summary(args,path,layers)
    if args.action=="request":
        draft={"status":"review_requested","target":result["name"],"tier":args.tier,
               "digest":result["digest"],"files":len(result["files"]),"current":result["trust"],
               "inspection":result["decision"],"signals":result["signals"],
               "hosts":sorted(result["hosts"]),"tools":sorted(result["mcp"]),
               "purpose":None,"reviewer":None,"origin":None,"expiry":None}
        print(json.dumps(draft,ensure_ascii=False,indent=2))
        return
    if args.action in ("approve","block"):
        display(result)
        guard.enroll(args,path,result)
        return
    if args.action=="diff":
        sw.require(result["diff"] is not None,"比較元の承認記録がありません")
    if args.json:
        print(json.dumps(result,ensure_ascii=False))
    else:
        display(result,args.action!="diff")
        if args.action=="diff" and not any(result["diff"].values()) and result["complete"]:
            print("承認記録とのファイル差分なし")
        if args.action in ("suggest","harden"):
            print("対象は変更しません。未審査時は読み込み対象外で保管し、許可・通信・フックを最小化。")
            if "inline" in result["signals"] or "broad" in result["signals"]:
                print("動的な埋め込みを除外し、allowed-tools を必要な固定操作に絞る。")
            if result["mcp"] or "upload" in result["signals"]:
                print("MCP の投稿・変更ツールを個別に確認。利用先の読取専用権限で再評価。")
            if scanner.NAME.fullmatch(path.name):
                print(json.dumps({"skillOverrides":{path.name:"off"}},indent=2))

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=["list","audit","scan","suggest","harden","diff","trial",
                                           "approve","request","block","enable","disable","manual","quarantine",
                                           "hook-config","hook"])
    parser.add_argument("target",nargs="?")
    parser.add_argument("--tier",choices=guard.TIERS)
    parser.add_argument("--registry",type=Path,default=Path.home()/".claude-policy-advisor-trust")
    parser.add_argument("--root",type=Path,action="append",default=[])
    parser.add_argument("--managed",type=Path,action="append",default=[])
    parser.add_argument("--trust",choices=["trusted","conditional"])
    parser.add_argument("--reviewer")
    parser.add_argument("--origin")
    parser.add_argument("--apply")
    parser.add_argument("--event")
    parser.add_argument("--pre-shell",action="store_true")
    parser.add_argument("--json",action="store_true")
    args=parser.parse_args()
    try:
        if args.action in ("approve","block","hook-config","hook","enable","manual"):
            sw.require(args.tier,"対象区分 --tier を指定してください")
        args.tier=args.tier or "take"
        run(args)
    except sw.Stop as err:
        print(err,file=sys.stderr)
        return 2
    except (OSError,ValueError,TypeError,KeyError,AttributeError,RecursionError):
        print("検査・照合が不完全です。リンク、アクセス権、台帳、JSON を確認してください。",file=sys.stderr)
        return 2
    return 0

if __name__=="__main__":
    sys.exit(main())
