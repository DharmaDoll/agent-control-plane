"""Skill discovery, local review registry and optional Claude Code guard."""
from collections import Counter
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import stat
import sys

import switch as sw
from skill_scan import canonical, open_dir, safe_name, scan, pack, NAME

TIERS=("ume","take","matsu")
LABEL=re.compile(r"[A-Za-z0-9][A-Za-z0-9@._/-]{0,119}")

def roots(project):
    admin=Path("/Library/Application Support/ClaudeCode" if sys.platform=="darwin" else "/etc/claude-code")
    personal=canonical(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home()/".claude")
    return [("policySettings",admin/".claude/skills"),("userSettings",personal/"skills"),
            ("projectSettings",project/".claude/skills")]

def children(path):
    try:
        fd=open_dir(path)
    except FileNotFoundError:
        return []
    try:
        entries=[]
        with os.scandir(fd) as it:
            for ent in it:
                sw.require(len(entries)<2048,"一覧上限を超えました。対象を分割してください")
                entries.append((ent.name,ent.is_dir(follow_symlinks=False),ent.is_symlink()))
        return sorted(entries)
    finally:
        os.close(fd)

def inventory(project,extras=()):
    rows=[]
    for source,folder in roots(project):
        for name,is_dir,link in children(folder):
            if name=="synced" and not link:
                extras=(*extras,folder/name)
            elif is_dir or link:
                rows.append((name,folder/name,source))
        for name,is_dir,link in children(folder.parent/"commands"):
            if name.endswith(".md") or link:
                rows.append((Path(name).stem,folder.parent/"commands"/name,"legacy"))
    # Explicit, bounded recursive discovery for staged collections and plugin caches.
    budget=4096
    def more(base,depth):
        nonlocal budget
        sw.require(depth<=24,"追加範囲の深さ上限")
        for name,is_dir,link in children(base):
            budget-=1
            sw.require(budget>=0,"追加範囲の項目数上限")
            if link:
                rows.append((name,base/name,"link"))
            elif is_dir:
                more(base/name,depth+1)
            elif name=="SKILL.md":
                rows.append((base.name,base,"extra"))
    for folder in extras:
        more(canonical(folder),0)
    return rows

def registry_path(args,path):
    return args.registry/(sw.digest(os.fsencode(path))+".json")

def record(args,path):
    filename=registry_path(args,path)
    try:
        fd=open_dir(args.registry)
    except FileNotFoundError:
        return None,None
    try:
        st=os.fstat(fd)
        sw.require(st.st_uid in (0,os.getuid()) and not st.st_mode&0o022,"承認台帳の所有者・権限を確認")
        try:
            handle=os.open(filename.name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=fd)
        except FileNotFoundError:
            return None,None
        with os.fdopen(handle,"rb") as f:
            meta=os.fstat(handle)
            sw.require(stat.S_ISREG(meta.st_mode) and meta.st_nlink==1 and meta.st_uid==st.st_uid
                       and not meta.st_mode&0o022 and meta.st_size<=sw.LIMIT,"台帳ファイルの所有者・権限を確認")
            raw=f.read(sw.LIMIT+1)
    finally:
        os.close(fd)
    data=sw.decode(raw)
    sw.require(data["path"]==str(path) and data["tier"] in TIERS and data["trust"] in
               ("trusted","conditional","blocked") and data["digest"]==pack(data["files"]),
               "承認記録が不正")
    return data,raw

def status(args,path,result):
    old,_=record(args,path)
    if not old:
        return "untrusted"
    if old["trust"]=="blocked":
        return "blocked"
    if not result["complete"] or result["digest"]!=old["digest"]:
        return "changed"
    if (TIERS.index(args.tier)>TIERS.index(old["tier"]) or
            (args.tier=="matsu" and old["trust"]!="trusted")):
        return "out-of-scope"
    return old["trust"]

def changes(old,now):
    a,b=old["files"],now["files"]
    return {"added":sorted(b.keys()-a.keys()),"removed":sorted(a.keys()-b.keys()),
            "modified":sorted(k for k in a.keys()&b.keys() if a[k]!=b[k]),
            "new_signals":sorted(set(now["signals"])-set(old["signals"])),
            "new_hosts":sorted(set(now["hosts"])-set(old.get("hosts",[]))),
            "new_mcp":sorted(set(now["mcp"])-set(old.get("mcp",[])))}

def enroll(args,path,result):
    sw.require(args.reviewer and LABEL.fullmatch(args.reviewer) and args.origin and LABEL.fullmatch(args.origin),
               "審査者IDと配布元IDを --reviewer / --origin で指定。秘密や URL は不可")
    trust="blocked" if args.action=="block" else args.trust
    sw.require(trust in ("trusted","conditional","blocked"),"信頼区分を明示してください")
    if trust!="blocked":
        sw.require(result["complete"] and result["discovered"]==["SKILL.md"] and NAME.fullmatch(path.name)
                   and result.get("declared",path.name)==path.name,
                   "未検査項目・複数スキル・別名・不正名のある対象を一括承認できません")
        sw.require(args.tier!="matsu" or trust=="trusted","松の条件付き承認は不可")
    sw.require(args.registry!=path and path not in args.registry.parents,"対象内に台帳を置けません")
    sw.require(args.registry.parent.resolve()==args.registry.parent and not args.registry.is_symlink(),
               "台帳はリンクを含まない絶対パスにしてください")
    previous,raw=record(args,path)
    data={key:result[key] for key in ("files","digest","signals")}
    data.update(hosts=sorted(result["hosts"]),mcp=sorted(result["mcp"]))
    data.update(path=str(path),origin=args.origin,reviewer=args.reviewer,tier=args.tier,trust=trust)
    token=pack([data,str(args.registry),sw.digest(raw)])[:20]
    print("台帳変更",safe_name(path),previous["trust"] if previous else "untrusted","→",trust,
          "区分",args.tier,"審査者",args.reviewer,"配布元",args.origin)
    if args.apply is None:
        print("手動審査後に同じコマンドに追加  --apply",token)
        return
    sw.require(args.apply==token,"承認内容の変更を検出。再審査してください")
    with sw.locked(args.registry):
        fresh=scan(path)
        sw.require(fresh["digest"]==data["digest"] and (trust=="blocked" or fresh["complete"]),
                   "審査後に対象が変化しました")
        data["reviewed_at"]=datetime.now(timezone.utc).isoformat()
        sw.replace(registry_path(args,path),sw.encode(data),raw)
    print("台帳を保存。スキルのインストール・有効化は行っていません。")

def guard_config(args,script):
    hooks={}
    events=[("SessionStart",""),("ConfigChange","skills"),("PreToolUse","Skill"),
            ("UserPromptExpansion","")]
    if args.pre_shell:
        events.append(("PreSkillShellCommand","Bash|PowerShell"))
    for name,matcher in events:
        spec={"type":"command","command":sys.executable,
              "args":["-I","-B",str(script),"hook","--event",name,"--registry",str(args.registry),
                      "--tier",args.tier],"timeout":15}
        if name!="SessionStart":
            spec["onFailure"]="block"
        hooks[name]=[{"matcher":matcher,"hooks":[spec]}]
    return {"disableSkillShellExecution":True,"hooks":hooks}

def hook(args):
    # Never parse expanded prompts, supplied file paths, or executable command strings.
    raw=sys.stdin.buffer.read(sw.LIMIT+1)
    sw.require(len(raw)<=sw.LIMIT and args.event)
    event=sw.decode(raw)
    name=args.event
    sw.require(event.get("hook_event_name")==name)
    if name=="PreSkillShellCommand":
        sw.require(event.get("command_source")=="builtin","外部スキルの埋め込み実行は禁止")
        return
    if name=="UserPromptExpansion" and event.get("command_source")=="builtin":
        return
    project=canonical(os.environ.get("CLAUDE_PROJECT_DIR") or Path.cwd())
    rows=inventory(project)
    if name in ("SessionStart","ConfigChange"):
        counts=Counter(x[0].casefold() for x in rows)
        alerts=Counter()
        for key,path,source in rows:
            if counts[key.casefold()]>1:
                alerts["duplicate"]+=1
            elif source in ("legacy","extra","link"):
                alerts["unsupported"]+=1
            else:
                try:
                    old,_=record(args,path)
                    state=status(args,path,scan(path,False)) if old else "untrusted"
                except (OSError,ValueError,sw.Stop,KeyError,TypeError):
                    state="incomplete"
                if state not in ("trusted","conditional"):
                    alerts[state]+=1
        if alerts:
            note="スキル要確認 "+", ".join(f"{k}={v}" for k,v in sorted(alerts.items()))+"。skill audit で確認。"
            print(json.dumps({"systemMessage":note},ensure_ascii=False))
        return
    sw.require(name in ("PreToolUse","UserPromptExpansion"))
    manual=name=="UserPromptExpansion"
    if manual:
        sw.require(event.get("expansion_type")=="slash_command","管理対象外の展開を保留")
        key=event.get("command_name")
    else:
        sw.require(event.get("tool_name")=="Skill")
        key=event["tool_input"]["skill"]
    sw.require(isinstance(key,str) and NAME.fullmatch(key),"未対応の呼び出し名。管理者レビューが必要です")
    found=[x for x in rows if x[0].casefold()==key.casefold()]
    sw.require(len(found)==1 and found[0][0]==key,"未登録または同名候補が複数あります")
    _,path,source=found[0]
    sw.require(source in ("policySettings","userSettings","projectSettings"),"未対応の配布元")
    if manual:
        sw.require(event.get("command_source")==source,"審査した配布元を確認できません")
    state=status(args,path,scan(path,False))
    sw.require(state=="trusted" or (manual and state=="conditional"),
               "未承認、更新、利用区分外または手動専用。skill diff / audit で再確認")
    # No allow result: ordinary permission checks must still run.
