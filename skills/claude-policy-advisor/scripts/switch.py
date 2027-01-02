"""Project-local, reversible rules. Never write managed or shared settings."""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
from contextlib import contextmanager

BASE = Path(__file__).resolve().parent.parent / "assets"
TOOLS = {
    "search": ["WebSearch"], "fetch": ["WebFetch"],
    "curl": ["Bash(curl *)"], "wget": ["Bash(wget *)"],
    "commit": ["Bash(git commit *)"], "push": ["Bash(git push *)"],
    "pr": ["Bash(gh pr create *)"], "edit": ["Edit"],
    "tests": ["Bash(npm test)", "Bash(npm run lint)"],
}
PATHS = {"domains": ("sandbox", "network", "deniedDomains"),
         "allow": ("permissions", "allow"), "deny": ("permissions", "deny"), "ask": ("permissions", "ask")}
LIMIT = 1024 * 1024

class Stop(Exception):
    pass

def require(ok, msg="形式不正のため中止"):
    if not ok:
        raise Stop(msg)

def pairs(items):
    require(len(dict(items)) == len(items), "JSON キーの重複")
    return dict(items)

def decode(data):
    value = json.loads(data.decode("utf-8-sig"), object_pairs_hook=pairs)
    require(isinstance(value, dict))
    json.dumps(value, allow_nan=False)
    return value

def encode(data):
    result = (json.dumps(data, ensure_ascii=False, allow_nan=False, indent=2)+"\n").encode()
    require(len(result) <= LIMIT, "1 MiB 超過")
    return result

def digest(raw):
    return sha256(raw).hexdigest() if raw is not None else "absent"

def catalog():
    groups = decode((BASE/"catalog.json").read_bytes())
    used = set()
    for key, hosts in groups.items():
        require(re.fullmatch("[a-z][a-z0-9-]{0,39}",key) and key not in TOOLS)
        require(isinstance(hosts,list) and hosts)
        for host in hosts:
            require(isinstance(host,str) and re.fullmatch(r"[a-z0-9][a-z0-9.\-]*:[1-9][0-9]{0,4}",host)
                    and int(host.split(":")[1]) <= 65535 and host not in used,
                    "宛先の重複または形式不正。完全なホスト名とポートを指定")
            used.add(host)
    return groups

def read(path):
    try:
        meta = path.lstat()
    except FileNotFoundError:
        return None
    require(stat.S_ISREG(meta.st_mode) and meta.st_nlink == 1 and
            meta.st_uid == os.getuid() and meta.st_mode & 0o200 and meta.st_size <= LIMIT,
            "対象は本人所有・書込可・1 MiB以下の通常ファイルに限定")
    with open(path,"rb", opener=lambda p,f: os.open(p,f|os.O_NOFOLLOW)) as stream:
        return stream.read(LIMIT+1)

def directory(path, private=False):
    meta = path.lstat()
    require(stat.S_ISDIR(meta.st_mode) and meta.st_uid == os.getuid() and
            not meta.st_mode & (0o077 if private else 0o022),
            "ディレクトリの所有者・権限・リンクを確認してください")

def write_target(root):
    """Validate the Git worktree without inherited Git redirects or global config.

    Only read-only Git plumbing is used. Non-Git projects must export candidates
    instead; no repository or ignore rule is created by this helper.
    """
    env={"PATH":os.defpath,"LC_ALL":"C","GIT_CONFIG_NOSYSTEM":"1",
         "GIT_CONFIG_GLOBAL":os.devnull,"GIT_OPTIONAL_LOCKS":"0"}
    def git(*args):
        try:
            result=subprocess.run(["/usr/bin/git","-C",str(root),*args],
                                  env=env,stdin=subprocess.DEVNULL,
                                  capture_output=True,timeout=10)
        except (OSError,subprocess.TimeoutExpired):
            raise Stop("Cannot verify Git target; no settings change is permitted.") from None
        require(result.returncode==0,"Cannot verify Git target; no settings change is permitted.")
        return result.stdout
    top=git("rev-parse","--show-toplevel")
    require(top==os.fsencode(root)+b"\n","Run from the intended Git worktree root.")
    require(not git("ls-files","--cached","-z","--",".claude/settings.local.json"),
            "Tracked local settings cannot be modified; remove them from this workflow.")
    gitdir=git("rev-parse","--absolute-git-dir")
    require(gitdir.endswith(b"\n"),"Cannot verify Git directory.")
    metadata=Path(os.fsdecode(gitdir[:-1])).stat()
    # Bind previews to this checkout, including worktrees and replaced repositories.
    return encode([os.fsdecode(top[:-1]),os.fsdecode(gitdir[:-1]),
                   metadata.st_dev,metadata.st_ino])

def replace(path, payload, previous):
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as temp:
        tmp = Path(temp.name)
        try:
            temp.write(payload)
            temp.flush()
            os.fsync(temp.fileno())
            require(read(path) == previous, "同時編集を検出。変更中止")
            os.replace(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)

@contextmanager
def locked(folder):
    import fcntl
    folder.mkdir(mode=0o700,exist_ok=True)
    directory(folder,True)
    fd = os.open(folder,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        yield
    finally:
        os.close(fd)

def field(obj, path):
    for k in path[:-1]:
        obj = obj.get(k,{})
        require(isinstance(obj,dict))
    val = obj.get(path[-1],[])
    require(isinstance(val,list) and all(isinstance(i,str) for i in val))
    return val

def mcp_key(name):
    # Accept unambiguous, exact tool names only. No glob or server shorthand.
    parts = name.split("__")
    return (len(name) <= 128 and len(parts)==3 and parts[0]=="mcp"
            and all(re.fullmatch(r"[A-Za-z0-9-][A-Za-z0-9_-]*", x)
                    and not x.endswith("_") for x in parts[1:]))

def entries(name, groups):
    if mcp_key(name):
        return [name]
    return groups.get(name, TOOLS.get(name))

def skill_key(name):
    return re.fullmatch(r"skill@[a-zA-Z0-9][a-zA-Z0-9_-]{0,95}", name)

def overlay(obj, desired, groups):
    """Record only the entries we actually add and the empty containers we create."""
    overrides={}
    add = {key:[] for key in PATHS}
    created="skillOverrides" not in obj
    made = []
    for name, mode in sorted(desired.items()):
        if skill_key(name):
            require(mode in ("off","user-invocable-only"))
            key=name[6:]
            original=obj.setdefault("skillOverrides",{})
            require(isinstance(original,dict))
            prior=original.get(key)
            require(key not in original or prior in ("on","off","name-only","user-invocable-only"))
            if mode!=prior and prior!="off":
                overrides[key]=prior
                original[key]=mode
            continue
        if mcp_key(name):
            require(mode in ("allow", "deny", "ask"))
            key=mode
        else:
            require(name in groups or name in TOOLS, "指定項目を確認してください")
            require(mode in (["off"] if name in groups else ["off","ask"]))
            key = "domains" if name in groups else ("deny" if mode=="off" else "ask")
        for rule in entries(name, groups):
            if rule in field(obj,PATHS[key]):
                continue
            part = obj
            for i,k in enumerate(PATHS[key]):
                if k not in part:
                    made.append(list(PATHS[key][:i+1]))
                    part[k] = [] if k==PATHS[key][-1] else {}
                part = part[k]
            part.append(rule)
            add[key].append(rule)
    out={"added":add, "made":made}
    if overrides:
        out["overrides"]={"created":created,"prior":overrides}
    return out

def restore(obj, rec):
    if "overrides" in rec:
        original=obj["skillOverrides"]
        for key,prior in rec["overrides"]["prior"].items():
            require(original[key]==rec["modes"]["skill@"+key])
            if prior is None:
                del original[key]
            else:
                original[key]=prior
        if rec["overrides"]["created"]:
            require(not original)
            del obj["skillOverrides"]
    for key,path in PATHS.items():
        values = field(obj,path)
        for item in rec["added"][key]:
            require(values.count(item)==1,"設定と記録に不一致あり")
            values.remove(item)
    for path in reversed(rec["made"]):
        require(any(list(p[:len(path)])==path for p in PATHS.values()) and path)
        node=obj
        for k in path[:-1]:
            node=node[k]
        require(not node[path[-1]])
        del node[path[-1]]

def selection(initial, args, groups):
    result = dict(initial)
    if args.action == "skill":
        require(skill_key(args.key))
        if args.mode=="base":
            result.pop(args.key,None)
        else:
            result[args.key]=args.mode
    elif args.action == "mcp":
        for name, mode in args.edits.items():
            require(mcp_key(name))
            if mode == "base":
                result.pop(name,None)
            else:
                result[name]=mode
    elif args.action == "only":
        require(args.items and set(args.items)<=set(groups), "only は通信先グループを指定")
        for k in groups:
            if k in args.items:
                result.pop(k,None)
            else:
                result[k]="off"
    elif args.action == "set":
        require(args.items,"例: set npm=on pypi=off")
        seen=set()
        for item in args.items:
            k,_,mode=item.partition("=")
            require(k in groups or k in TOOLS,"未登録。管理者向けの追加案を作成してください")
            require(k not in seen and mode in (["on","off"] if k in groups else ["on","off","ask"]),
                    "重複またはモード不正")
            seen.add(k)
            if mode=="on":
                result.pop(k,None)
            else:
                result[k]=mode
    else:
        require(not args.items, "引数を確認してください")
        if args.action=="reset":
            result={n:m for n,m in initial.items() if skill_key(n) or mcp_key(n)}
    return result

def session_settings(hosts,prompt_unlisted=False):
    return {"disableAutoMode":"disable","permissions":{"defaultMode":"default"},
            "sandbox":{"enabled":True,"failIfUnavailable":True,"autoAllowBashIfSandboxed":False,
            "allowUnsandboxedCommands":False,"network":{"strictAllowlist":not prompt_unlisted,
            "allowedDomains":hosts}}}

def run(args):
    require(os.name=="posix","macOS / Linux / WSL2 用")
    groups=catalog()
    if args.action=="bundle":
        require(not args.apply and args.items and args.items[0] in ("matsu","take","ume")
                and set(args.items[1:])<=set(groups),"bundle には区分と許可先の全グループを指定")
        candidate=decode((BASE/"profiles"/(args.items[0]+".json")).read_bytes())
        candidate["sandbox"]["network"]["allowedDomains"]=sorted({
            host for name in args.items[1:] for host in groups[name]})
        print(encode(candidate).decode(),end="")
        return
    if args.action=="session":
        require(not args.apply and (args.items or args.prompt_unlisted) and set(args.items)<=set(groups),
                "session は今回だけ追加する承認済みの通信先を指定")
        hosts=sorted({host for name in args.items for host in groups[name]})
        require(not any(".example:" in x for x in hosts), "社内の仮ドメインを管理者が置換してください")
        print(json.dumps(session_settings(hosts,args.prompt_unlisted),separators=(",",":")))
        return
    root=Path.cwd()
    home=Path.home().resolve()
    require(root!=home and root!=Path("/"),"プロジェクト直下で実行してください")
    directory(root)
    target_identity=write_target(root) if args.action!="status" else b""
    dest=root/".claude"
    if dest.exists() or dest.is_symlink():
        directory(dest)
    file=dest/"settings.local.json"
    folder=home/".claude-policy-advisor"
    if folder.exists() or folder.is_symlink():
        directory(folder,True)
    state=folder/(digest(os.fsencode(root))+".json")
    raw=read(file)
    obj=decode(raw) if raw is not None else {}
    for path in PATHS.values():
        field(obj,path)
    saved=read(state)
    history=decode(saved) if saved is not None else {}
    rec=history.get("current")
    if history and rec["fingerprint"]!=digest(raw):
        # A crash before the local replace leaves the earlier record authoritative.
        rec=history.get("previous")
        require(rec and rec["fingerprint"]==digest(raw),
                "外部変更を検出。自動解除を中止。README の再同期手順を確認")
        history={"current":rec}
    if not rec:
        rec={"modes":{}, "fingerprint":digest(raw), **overlay({}, {}, groups)}
    rec["added"].setdefault("allow", [])  # v2 journals
    modes=rec["modes"]
    base=deepcopy(obj)
    restore(base,rec)
    require(overlay(deepcopy(base),modes,groups)=={k:rec[k] for k in ("added","made","overrides") if k in rec},
            "カタログまたは記録の変更を検出。旧版で reset してください")
    print("対象",repr(str(file)),"（ローカル差分のみ。実効権限は未確認）")
    if args.action=="status":
        require(not args.items and not args.apply)
        for k in [*groups,*TOOLS]:
            print(k, modes.get(k,"基準"), ", ".join(groups.get(k,TOOLS.get(k))))
        for k in sorted(modes):
            if mcp_key(k) or skill_key(k):
                print(k, modes[k])
        print("基準 = スキル独自の指定なし。会社や既存の拒否は維持。")
        print("記録",state)
        return
    target=selection(modes,args,groups)
    if args.action=="undo":
        require("previous" in history,"戻せる変更がありません")
        target=history["previous"]["modes"]
    changed=set(k for k in set(modes)|set(target) if modes.get(k)!=target.get(k))
    require(args.action=="mcp" or not any(mcp_key(k) for k in changed),
            "MCP restoration requires mcp_policy.py set with reviewed organizational policy.")
    if args.action!="skill":
        require(not any(skill_key(k) for k in changed),"スキルの復元には skill enable / manual / disable を指定してください")
    if changed & set(TOOLS) or any(mcp_key(k) for k in changed):
        require(args.local_rules,"権限ルール有効性の確認が必要。管理者限定の場合は申請へ")
    for k in sorted(changed):
        print(k,modes.get(k,"基準"),"→",target.get(k,"基準"),"" if (mcp_key(k) or skill_key(k)) else ", ".join(entries(k,groups)))
    updated=overlay(base,target,groups)
    if args.action=="skill":
        name=args.key[6:]
        print("skillOverrides",name,obj.get("skillOverrides",{}).get(name,"基準"),"→",
              base.get("skillOverrides",{}).get(name,"基準"))
    for k in PATHS:
        for sign,a,b in [("+",updated,rec),("-",rec,updated)]:
            for item in sorted(set(a["added"][k])-set(b["added"][k])):
                print(sign,".".join(PATHS[k]),item)
    payload=encode(base) if base!=obj else raw
    if not changed or payload==raw:
        if args.action=="reset" and any(mcp_key(k) for k in modes):
            print("MCP rules retained; restore them through mcp_policy.py set after policy review.")
        print("ファイル変更なし。既存の拒否・未登録先は解除されません。")
        return
    require(decode(payload)==base)
    new={"modes":target,"fingerprint":digest(payload),**updated}
    context=target_identity+getattr(args,"context",b"")
    version=digest(os.fsencode(root)+context+encode(target)+(digest(raw)+digest(saved)+digest(payload)).encode())[:20]
    if args.apply is None:
        print("プレビュー。適用する場合は同じコマンドに --apply",version)
        return
    require(args.apply==version,"プレビュー後に差分が変化。再確認してください")
    with locked(folder):
        require(write_target(root)==target_identity,"Git target changed; review a fresh preview.")
        if not dest.exists():
            dest.mkdir(mode=0o700)
        directory(dest)
        require(read(file)==raw and read(state)==saved,"同時変更。再確認してください")
        # Journal before replace. No settings content is persisted in the journal.
        replace(state,encode({"current":new,"previous":rec}),saved)
        replace(file,payload,raw)
        require(read(file)==payload,"書き込み後の再確認が必要です")
    print("ローカル差分を保存。/sandbox と /permissions で実効状態を確認してください。")

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=["status","set","only","reset","undo","session","bundle"])
    parser.add_argument("items",nargs="*")
    parser.add_argument("--prompt-unlisted",action="store_true",help="session 専用。未登録先の確認を希望")
    parser.add_argument("--apply",metavar="PLAN")
    parser.add_argument("--local-rules",action="store_true",help="個人の権限ルールが有効と確認済み")
    try:
        args=parser.parse_args()
        require(not args.prompt_unlisted or args.action=="session","session 専用です")
        run(args)
    except Stop as e:
        print(e,file=sys.stderr)
        return 2
    except (OSError, ValueError, KeyError, TypeError, RecursionError,AttributeError):
        print("ファイル・権限・JSON・同時編集を確認してください。実効状態は未確認。",file=sys.stderr)
        return 2
    return 0

if __name__=="__main__":
    sys.exit(main())
