"""Offline, single-server MCP inventory review. Never invoke or connect to a tool."""
import argparse
from fnmatch import fnmatchcase
import json
import os
from pathlib import Path
import re
import stat
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import switch as sw

require = sw.require
ORDER = ("deny", "ask", "allow")
WRITE = set(("add append archive assign approve cancel change clear close commit copy create "
             "delete deploy disable draft edit enable execute forward grant invite join kick "
             "leave mark merge move open pin post publish push react reaction remove rename "
             "replace reply revoke run save schedule send set share submit unpin update upload "
             "write mutate modify transfer install restore").split())
READ = set("find get history list lookup read search fetch view describe retrieve".split())

def load(path, optional=False):
    try:
        info=path.lstat()
    except FileNotFoundError:
        if optional:
            return None
        raise
    require(stat.S_ISREG(info.st_mode) and info.st_size <= sw.LIMIT,
            "通常の JSON ファイル（1 MiB 以下）を指定してください")
    with open(path,"rb",opener=lambda p,f: os.open(p,f|os.O_NOFOLLOW)) as stream:
        return sw.decode(stream.read(sw.LIMIT+1))

def inventory(args):
    source=load(args.inventory) if args.inventory else {}
    data=source.get("result",source)
    require(isinstance(data,dict) and not data.get("nextCursor"),"全ページのツール定義を統合してください")
    server=args.server or source.get("server")
    require(isinstance(server,str) and sw.mcp_key("mcp__"+server+"__x")
            and source.get("server",server)==server,"/mcp の正規化済みサーバー名を指定してください")
    rows=data.get("tools") if args.inventory else [{"name":x} for x in args.tool]
    require(isinstance(rows,list) and rows and len(rows)<=1000,"ツール定義がありません")
    prefix="mcp__"+server+"__"
    tools={}
    for row in rows:
        require(isinstance(row,dict) and isinstance(row.get("name"),str))
        name=row["name"]
        if name.startswith("mcp__"):
            require(name.startswith(prefix),"別サーバーのツールが混在")
            name=name[len(prefix):]
        require(sw.mcp_key(prefix+name) and name not in tools,"ツール名が重複・曖昧・形式対象外です")
        hints=row.get("annotations",{})
        require(isinstance(hints,dict))
        for flag in ("readOnlyHint","destructiveHint"):
            require(flag not in hints or type(hints[flag]) is bool)
        require(row.get("org","unknown") in ("blocked","ask","unknown","normal"))
        tools[name]=row
    return prefix,tools,source

def classify(name,row):
    tokens=set(re.split("[^a-z0-9]+",re.sub("([a-z0-9])([A-Z])",r"\1_\2",name).lower()))
    hints=row.get("annotations",{})
    if hints.get("destructiveHint") or tokens & WRITE or hints.get("readOnlyHint") is False:
        return "変更・破壊の可能性"
    if hints.get("readOnlyHint") or tokens & READ:
        return "読取候補・要照合"
    return "不明・複合操作の可能性"

def sources(args):
    if args.demo:
        return [("例",load(sw.BASE/"examples/existing.json"),False)]
    base=Path("/Library/Application Support/ClaudeCode" if sys.platform=="darwin" else "/etc/claude-code")
    paths=[("管理",base/"managed-settings.json",True,True)]
    extra=base/"managed-settings.d"
    if extra.exists():
        paths.extend(("管理追加",p,True,False) for p in sorted(extra.iterdir())
                     if p.suffix==".json" and not p.name.startswith("."))
    paths.extend(("指定管理"+str(i+1),p,True,False) for i,p in enumerate(args.managed))
    user=Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home()/".claude")
    paths.extend([("個人",user/"settings.json",False,True),
                  ("共有",Path(".claude/settings.json"),False,True),
                  ("個別",Path(".claude/settings.local.json"),False,True)])
    result=[]
    for label,path,managed,optional in paths:
        data=load(path,optional)
        if data is not None:
            for mode in ORDER:
                sw.field(data,sw.PATHS[mode])
            result.append((label,data,managed))
    return result

def matches(rule,full,mode):
    # A conservative static approximation, not Claude Code's rule parser.
    token,sep,_=rule.partition("(")
    server=full.rsplit("__",1)[0]
    if mode=="allow" and (sep or ("*" in token and not token.startswith(server+"__"))):
        return None
    if token==server or fnmatchcase(full,token):
        return "条件" if sep else ("広域" if token!=full else "個別")
    return None

def inspect(full,settings,lock):
    hits=[]
    evidence=[]
    conditional=False
    for mode in ORDER:
        for label,data,managed in settings:
            for rule in sw.field(data,sw.PATHS[mode]):
                kind=matches(rule,full,mode)
                if not kind:
                    continue
                ignored=lock and not managed
                evidence.append(f"{label}/{mode}/{kind}"+("（無効候補）" if ignored else ""))
                if ignored:
                    continue
                if kind=="条件":
                    conditional=True
                else:
                    hits.append(mode)
    return (hits[0] if hits else "規則なし"),evidence,conditional

def run(args):
    require(not (args.inventory and args.tool),"定義ファイルまたはツール名一覧の片方を指定")
    if args.demo:
        require(not (args.inventory or args.tool or args.managed or args.server))
        args.inventory=sw.BASE/"examples/slack.json"
    if args.action=="scan":
        require(not (args.inventory or args.tool or args.read or args.rule or args.apply or args.export or args.guard),
                "scan は設定ファイルのルール一覧専用")
        count=0
        for label, data, admin in sources(args):
            for mode in ORDER:
                for rule in sw.field(data,sw.PATHS[mode]):
                    name, sep, _ = rule.partition("(")
                    if name=="*" or re.fullmatch(r"mcp__[a-zA-Z0-9_*?-]{1,128}", name):
                        if args.server and not matches(rule, "mcp__"+args.server+"__x",mode) and not name.startswith("mcp__"+args.server+"__"):
                            continue
                        print(label,mode,name,"引数条件あり" if sep else "")
                        count+=1
        print("MCP 関連ルール候補",count,"件。ツール一覧・有効性は /mcp で確認")
        return
    prefix,tools,source=inventory(args)
    settings=sources(args)
    lock=any(admin and data.get("allowManagedPermissionRulesOnly") is True
             for _,data,admin in settings)
    sample=args.demo or source.get("example") is True
    require(not args.guard or (args.action=="readonly" and not args.export and not args.apply),
            "--guard は readonly の管理者向け単独出力専用")
    report=sys.stderr if args.export or args.guard else sys.stdout
    def say(*values):
        print(*values,file=report)
    say("サンプル" if sample else "静的照合",prefix+"*","|",len(tools),"件")
    say("確認した設定",", ".join(x[0] for x in settings) or "ファイルなし",
        "｜組織配信・実効権限・OAuth 権限は別途確認")
    if lock:
        say("管理者限定。ローカルの権限変更は行えません。")
    for label,data,admin in settings:
        if data.get("allowedMcpServers")==[] or data.get("deniedMcpServers"):
            say(label,"サーバー許可リストが空または拒否リストあり。接続可否を先に確認。")
        if prefix.startswith("mcp__claude_ai_") and data.get("disableClaudeAiConnectors"):
            say(label,"Claude.ai コネクタ無効化設定あり。")
    reviewed=set(args.read)
    require(reviewed<=set(tools),"確認済み読取ツールが一覧に存在しません")
    overrides={}
    for item in args.rule:
        key,sep,mode=item.partition("=")
        require(sep and key in tools and key not in overrides and mode in (*ORDER,"base"),
                "個別指定は一覧内の短い名前と allow / ask / deny / base を使用")
        overrides[key]=mode
    require(bool(overrides)==(args.action=="set"),"個別変更は set --rule で指定")
    require(not args.apply or (not sample and args.action!="audit" and not args.export),
            "サンプル・監査・出力専用モードでは変更できません")
    edits={}
    blocked=False
    unknown_policy=False
    say("ツール | 現行規則の推定 | 根拠 | 分類 | 提案")
    for name,row in tools.items():
        full=prefix+name
        current,evidence,conditional=inspect(full,settings,lock)
        org=row.get("org","unknown")
        kind=classify(name,row)
        if org=="blocked":
            current="組織blocked"
        elif org=="ask" and current!="deny":
            current="組織ask"
        if name in reviewed:
            require(kind!="変更・破壊の可能性","変更の可能性があるツールは読取として許可できません")
            kind="利用者が読取確認済み"
        if args.action=="set":
            mode=overrides.get(name)
        elif args.action=="off":
            mode="deny"
        elif args.action=="confirm":
            mode="allow" if name in reviewed else ("ask" if kind!="不明・複合操作の可能性" else "deny")
        else:
            mode="allow" if name in reviewed else "deny"
        if mode=="allow":
            require(name in reviewed,"allow には定義を確認したうえで同じツールを --read 指定")
            if org in ("blocked","ask"):
                mode="deny" if org=="blocked" else "ask"
        if mode=="ask" and org=="blocked":
            mode="deny"
        if conditional:
            evidence.append("引数条件あり。全呼び出しの可否は未確定")
        if mode and mode!="base" and (current in ORDER and ORDER.index(current)<ORDER.index(mode)):
            evidence.append("既存の強い規則が優先。適用後に再診断")
        if mode and mode!="deny" and org=="unknown":
            evidence.append("組織制御未確認")
            unknown_policy=True
        if mode=="allow" and conditional:
            blocked=True
        if mode=="allow" and current in ("deny","ask") and any(
                label!="個別" and matches(rule,full,strong)
                for label,data,_ in settings for strong in ("deny","ask")
                for rule in sw.field(data, sw.PATHS[strong])):
            blocked=True
        if mode:
            edits[full]=mode
        say(name,"|",current,"|",", ".join(evidence) or "—","|",kind,"|",mode or "変更なし")
    say("広域 allow は新規ツールも対象。個別許可に置換し、更新時に再診断してください。")
    say("対象は列挙済みの定義のみ。書込禁止の強制には提供元の読取専用権限も確認。")
    if args.guard:
        safe=[prefix+n for n in tools if n in reviewed and tools[n].get("org")!="blocked"]
        # All interpolated names passed strict validation in inventory().
        command=" ".join(["/usr/bin/python3", "-I", "/opt/claude-policy-advisor/mcp_guard.py",
                          prefix, *safe])
        print(json.dumps({"hooks":{"PreToolUse":[{"matcher":"^"+prefix+".*$",
                         "hooks":[{"type":"command","command":command,"onFailure":"block"}]}]}},indent=2))
        return
    if args.export:
        require(not any(v=="base" for v in edits.values()),"base はローカルの復元専用")
        print(json.dumps({"permissions":{k:[n for n,v in edits.items() if v==k]
                                        for k in ORDER if k in edits.values()}},indent=2))
        return
    if args.action=="audit" or sample or lock or blocked or unknown_policy:
        if unknown_policy:
            say("Organizational policy is unknown. Audit/export only; local grants or restoration are blocked.")
        if blocked:
            say("上位規則や引数条件がある許可は管理者レビューが必要です。")
        require(not args.apply,"監査専用。申請案を確認してください")
        return
    if not args.local_rules:
        say("変更なし。個人ルール有効性の確認後のみ --local-rules を指定可能。")
        require(not args.apply,"ローカル適用の条件未確認")
        return
    context=sw.encode([tools,settings,args.action,edits])
    sw.run(argparse.Namespace(action="mcp",edits=edits,local_rules=True,apply=args.apply,
                              items=[],context=context))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=["scan","audit","readonly","confirm","off","set"])
    p.add_argument("--inventory",type=Path)
    p.add_argument("--server")
    p.add_argument("--tool",action="append",default=[])
    p.add_argument("--managed",action="append",type=Path,default=[])
    p.add_argument("--read",action="append",default=[])
    p.add_argument("--rule",action="append",default=[])
    p.add_argument("--demo",action="store_true")
    p.add_argument("--export",action="store_true")
    p.add_argument("--guard",action="store_true")
    p.add_argument("--local-rules",action="store_true")
    p.add_argument("--apply",metavar="PLAN")
    try:
        run(p.parse_args())
    except sw.Stop as e:
        print(e,file=sys.stderr)
        return 2
    except (OSError,ValueError,TypeError,AttributeError,KeyError,RecursionError):
        print("設定または定義が読み取れません。対象・権限・JSON 形式を確認してください。",file=sys.stderr)
        return 2
    return 0

if __name__=="__main__":
    sys.exit(main())
