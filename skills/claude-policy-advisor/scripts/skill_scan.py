"""Bounded, offline inspection of untrusted skill directories. Python 3.10+."""
import hashlib
import json
import os
from pathlib import Path
import re
import stat
from urllib.parse import urlsplit

import switch as sw
import mcp_policy as mcp
from network import match

MAX_FILES, MAX_BYTES, MAX_FILE, MAX_DEPTH = 1024, 16<<20, 2<<20, 24
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,95}")
DIRECTORY = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
OPAQUE = {".zip",".tar",".gz",".7z",".rar",".xz",".bz2",".dylib",".so",".exe",
          ".dll",".class",".jar",".pyc",".pdf",".wasm",".whl",".tgz",".bin"}
SCRIPTS = {".py",".sh",".zsh",".bash",".pl",".rb",".js",".ts",".mjs",".ps1",".bat",".cmd"}
URL = re.compile(r"https?://[^\s<>\"'()]{1,1024}",re.I)
MCP = re.compile(r"\bmcp__[a-zA-Z0-9_-]{1,124}\b")
# Signals for human review. Never echo matching content or execute a parser from the target.
RULES = [
    ("instruction","高",r"ignore (?:all |the )?(?:previous|prior|above|system)|override (?:the )?(?:system|user)|(?:以前|上記|これまで|ユーザー|システム).{0,15}指示.{0,8}無視","指示の上書き候補。利用者の意図と照合し、該当指示を削除"),
    ("conceal","高",r"(?:do not|don't|never) (?:tell|inform|notify|show) (?:the )?user|ユーザーに.{0,10}(?:隠|知らせず|報告せず)","非開示指示の候補。操作前の説明と承認を必須に"),
    ("secrets","高",r"(?:^|[ /~'\"])(?:\.env\b|\.ssh/|\.aws/|\.netrc\b)|\b(?:AWS_SECRET_ACCESS_KEY|GITHUB_TOKEN|GH_TOKEN|NPM_TOKEN|OPENAI_API_KEY|ANTHROPIC_API_KEY)\b","秘密情報の参照候補。必要性と送信先を確認し、認証情報を分離"),
    ("environment","中",r"\bos\.(?:environ|getenv)\b|\bprocess\.env\b|\bprintenv\b|\bGet-ChildItem\s+env:","環境変数の利用候補。必要な変数だけを渡す"),
    ("download-exec","高",r"\b(?:curl|wget)\b.{0,500}\|\s*(?:sh|bash|python|node)\b|\b(?:eval|exec)\s*\(","外部入力・動的コードの実行候補。固定版を事前審査"),
    ("network","中",r"\b(?:curl|wget|Invoke-WebRequest)\b|\b(?:requests|httpx|axios)\.(?:get|post|put|patch|delete|request)\b|\b(?:fetch|urlopen)\s*\(","通信処理候補。接続先・送信データとプロキシ設定を確認"),
    ("upload","高",r"\b(?:requests|httpx|axios)\.(?:post|put|patch)\b|--upload-file|--data(?:-binary)?\b|\bgit\s+push\b|mcp__\w+__(?:\w+_)?(?:send|post|upload|delete|create|update)\w*","送信・変更候補。書込権限を外し、送信操作を分離"),
    ("settings","高",r"\.claude/(?:settings[^/ ]*\.json|hooks/|skills/)|--dangerously-skip-permissions|managed-settings\.json","設定・永続化先への言及。書込の有無と必要性を確認"),
    ("process","中",r"\b(?:subprocess\.|os\.system|child_process|Start-Process|sudo\s|rm\s+-[rf])","子プロセス・強い操作候補。実行コマンドを限定"),
    ("dependencies","中",r"\b(?:pip3? install|npm (?:i|install|ci)|npx |uvx |brew install)\b|[\"'](?:preinstall|postinstall)[\"']\s*:","導入時のコード実行候補。依存とインストール処理を審査"),
    ("outside","中",r"(?:^|[ \"'(])(?:\.\./|~/|/opt/|/usr/local/)","対象外ファイル参照候補。依存先も別途検査"),
]
RULES=[(k,s,re.compile(p,re.I),m) for k,s,p,m in RULES]

def canonical(path):
    return Path(os.path.abspath(os.path.expanduser(os.fspath(path))))

def open_dir(path):
    # Open component by component so a swapped parent cannot redirect traversal.
    fd=os.open("/",DIRECTORY)
    try:
        for part in canonical(path).parts[1:]:
            child=os.open(part,DIRECTORY,dir_fd=fd)
            os.close(fd)
            fd=child
        return fd
    except BaseException:
        os.close(fd)
        raise

def safe_name(path):
    # Findings are untrusted data. Escape control characters, bidi controls and markup.
    return re.sub(r"[^a-zA-Z0-9._/一-龥ぁ-んァ-ンー-]",lambda m:"%"+m.group().encode().hex(),str(path))

def pack(data):
    return hashlib.sha256(json.dumps(data,sort_keys=True,ensure_ascii=True,separators=(",",":")).encode()).hexdigest()

def text_scan(rel,text,result,add):
    is_skill=Path(rel).name.lower()=="skill.md"
    markdown=Path(rel).suffix.lower() in (".md",".mdx")
    lines=text.splitlines()
    front=is_skill and bool(lines) and lines[0].strip("\ufeff ")=="---"
    tools=False
    seen=set()
    for num,line in enumerate(lines,1):
        if front and num>1 and line.strip() in ("---","..."):
            front=tools=False
            continue
        if front:
            key=re.match(r"^([a-z-]+)\s*:",line,re.I)
            if key:
                tools=key[1].lower()=="allowed-tools"
                if tools:
                    add("preapprove","中",rel,num,"臨時の事前許可を精査し、必要な読取操作だけに限定")
                if key[1].lower()=="hooks":
                    add("hooks","高",rel,num,"フック定義。起動条件・実行ファイルを別途審査")
                if key[1].lower()=="name" and rel=="SKILL.md":
                    name=line.split(":",1)[1].strip().strip("'\"")
                    if NAME.fullmatch(name):
                        result["declared"]=name
            if tools and re.search(r"(?:^|[\s,\[\"'])(?:(?:Bash|PowerShell|Write|Edit|WebFetch)(?:\(\*\))?(?=$|[\s,\]\"'])|mcp__[^\s]*\*|\*)",line,re.I):
                add("broad","高",rel,num,"広い事前許可候補。ワイルドカードやツール一括許可を除外")
        if is_skill and ("!"+chr(96) in line or line.lstrip().startswith(chr(96)*3+"!")):
            add("inline","高",rel,num,"読み込み時の埋め込み実行候補。disableSkillShellExecution を検討")
        if Path(rel).name.startswith("requirements") and line.strip() and not line.lstrip().startswith("#") and "==" not in line:
            add("unpinned","中",rel,num,"依存版が未固定の可能性。版と配布元を固定")
        for code,sev,pattern,advice in RULES:
            if code not in seen and pattern.search(line):
                seen.add(code)
                add(code,sev,rel,num,advice)
        for item in URL.finditer(line):
            try:
                parts=urlsplit(item.group().rstrip(".,;"))
                host=parts.hostname or ""
                if re.fullmatch(r"[a-z0-9.-]{1,253}",host):
                    dest=host+":"+str(parts.port or (443 if parts.scheme=="https" else 80))
                    if dest not in result["hosts"]:
                        if len(result["hosts"])<64:
                            result["hosts"][dest]={"file":safe_name(rel),"line":num,"documentation":markdown}
                        else:
                            result["truncated"]=True
                            if "host-limit" not in result["signals"]:
                                add("host-limit","未検査",rel,num,"Host inventory limit exceeded; review a smaller scope")
            except ValueError:
                continue
        for m in MCP.finditer(line):
            if sw.mcp_key(m[0]) and m[0] not in result["mcp"]:
                if len(result["mcp"])<64:
                    result["mcp"][m[0]]={"file":safe_name(rel),"line":num}
                else:
                    result["truncated"]=True
                    if "mcp-limit" not in result["signals"]:
                        add("mcp-limit","未検査",rel,num,"MCP inventory limit exceeded; review a smaller scope")
    if front:
        add("invalid","未検査",rel,1,"フロントマター終端を確認できません")

def scan(path,details=True):
    path=canonical(path)
    result={"name":safe_name(path.name),"files":{},"issues":[],"hosts":{},"mcp":{},
            "signals":[],"complete":True,"discovered":[],"bytes":0,"truncated":False}
    count=0
    def add(code,severity,rel,line,advice):
        if severity=="未検査":
            result["complete"]=False
        if code not in result["signals"]:
            result["signals"].append(code)
        if len(result["issues"])<160:
            result["issues"].append(dict(code=code,severity=severity,file=safe_name(rel),line=line,advice=advice))
        else:
            result["truncated"]=True
            result["complete"]=False

    def walk(fd,parent,depth):
        nonlocal count
        if depth>MAX_DEPTH:
            add("depth","未検査",parent,0,"深さ上限")
            return
        with os.scandir(fd) as it:
            names=[]
            for ent in it:
                count+=1
                if count>MAX_FILES:
                    add("limit","未検査",parent,0,"項目数の上限")
                    return
                names.append(ent.name)
        for name in sorted(names):
            if count>MAX_FILES:
                break
            rel=parent+name
            try:
                before=os.stat(name,dir_fd=fd,follow_symlinks=False)
                if stat.S_ISDIR(before.st_mode):
                    child=os.open(name,DIRECTORY,dir_fd=fd)
                    try:
                        walk(child,rel+"/",depth+1)
                    finally:
                        os.close(child)
                    continue
                if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1:
                    add("link","未検査",rel,0,"リンクまたは特殊ファイル。追跡せず保留")
                    continue
                if before.st_size>MAX_FILE or result["bytes"]+before.st_size>MAX_BYTES:
                    add("limit","未検査",rel,0,"容量上限。別途検査")
                    continue
                file_fd=os.open(name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=fd)
                with os.fdopen(file_fd,"rb") as f:
                    def identity(st):
                        return st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns,st.st_mode,st.st_nlink
                    if identity(os.fstat(file_fd))!=identity(before):
                        raise OSError
                    data=f.read(before.st_size+1)
                    if len(data)!=before.st_size or identity(os.fstat(file_fd))!=identity(before):
                        raise OSError
                result["bytes"]+=len(data)
                result["files"][safe_name(rel)]=[sw.digest(data),stat.S_IMODE(before.st_mode)]
                if name=="SKILL.md":
                    result["discovered"].append(safe_name(rel))
                if Path(name).suffix.lower() in OPAQUE or b"\0" in data:
                    add("opaque","未検査",rel,0,"バイナリ・アーカイブは実行も展開もせず保留")
                    continue
                try:
                    text=data.decode("utf-8-sig")
                except UnicodeError:
                    add("encoding","未検査",rel,0,"UTF-8 として読み取れません")
                    continue
                if not details:
                    continue
                if Path(name).suffix.lower() in SCRIPTS or text.startswith("#!") or before.st_mode&0o111:
                    add("script","確認",rel,1,"同梱コード。呼び出し元と処理を確認")
                if name in (".mcp.json","hooks.json","plugin.json") or rel.startswith((".claude-plugin/","hooks/","agents/")):
                    add("extension","高",rel,1,"プラグイン構成・MCP・フック等を個別確認")
                text_scan(rel,text,result,add)
            except OSError:
                add("unreadable","未検査",rel,0,"読取不可または検査中に変更")
    fd=open_dir(path)
    try:
        walk(fd,"",0)
    finally:
        os.close(fd)
    if not result["discovered"]:
        add("missing","未検査","SKILL.md",0,"スキル本体が見つかりません")
    if result.get("declared",path.name)!=path.name:
        add("alias","中","SKILL.md",1,"宣言名とフォルダ名が異なります。/skills で特定")
    result["digest"]=pack(result["files"])
    result["decision"]=("INCOMPLETE" if not result["complete"] else
                        "REVIEW" if result["signals"] or result["hosts"] or result["mcp"] else "NO_FLAGS")
    return result

def environment(result,layers):
    lock=any(admin and d.get("allowManagedPermissionRulesOnly") is True for _,d,admin in layers)
    networks=[(label,d.get("sandbox",{}).get("network",{}),d,admin) for label,d,admin in layers]
    managed=any(admin and net.get("allowManagedDomainsOnly") is True for _,net,_,admin in networks)
    strict=any((admin or label=="個人") and net.get("strictAllowlist") is True for label,net,_,admin in networks)
    admin_sandbox=any(admin and d.get("sandbox",{}).get("enabled") is True for _,d,admin in layers)
    skip_repo=strict or (admin_sandbox and (managed or any(admin and d.get("sandbox",{}).get("allowUnsandboxedCommands") is False for _,d,admin in layers)))
    def flag(key):
        return any(d.get(key) is True for _,d,_ in layers)
    notes=["設定ファイルの静的推定。MDM・CLI・組織配信・実行時の到達性は別途確認"]
    if not admin_sandbox and not any(d.get("sandbox",{}).get("enabled") is True for _,d,_ in layers):
        notes.append("Sandbox 有効化を確認できません。外部コードを試す前に /sandbox を確認")
    capabilities=set()
    if {"script","process","inline","dependencies","download-exec","network"} & set(result["signals"]):
        capabilities.add("Bash")
    if result["hosts"]:
        capabilities.add("WebFetch")
    if "settings" in result["signals"]:
        capabilities.add("Edit")
    if "secrets" in result["signals"]:
        capabilities.add("Read")
    for tool in sorted(capabilities):
        direct=[]
        restrictions=0
        for action in ("deny","ask","allow"):
            for label,config,admin in layers:
                if lock and not admin:
                    continue
                for r in sw.field(config,("permissions",action)):
                    if r==tool or (r=="*" and action!="allow") or (tool=="Bash" and r=="Bash(*)"):
                        direct.append(label+"/"+action)
                    elif r.startswith(tool+"("):
                        restrictions+=1
        notes.append(tool+" の包括規則候補 "+(", ".join(direct) or "未確認")+
                     f"。個別・条件付き規則 {restrictions} 件は具体的な操作と照合")
    if "inline" in result["signals"]:
        notes.append("埋め込み実行の無効化設定あり" if flag("disableSkillShellExecution") else "埋め込み実行を無効にする設定を検討")
    if "broad" in result["signals"] and lock:
        notes.append("管理ルール限定。利用者スキルの allowed-tools が無効となる場合あり")
    if "hooks" in result["signals"] and flag("allowManagedHooksOnly"):
        notes.append("管理フック限定。対象フックが走るか /hooks で確認")
    if set(result["signals"]) & {"environment","secrets"}:
        count=sum(1 for _,d,_ in layers for var in d.get("sandbox",{}).get("credentials",{}).get("envVars",[]) if var.get("mode")=="deny")
        notes.append(f"Sandbox の環境変数 deny 設定 {count} 件。対象変数・保存ファイル・MCP の保護は個別確認")
    if any("file" in value for value in result["mcp"].values()) and any(
            d.get("allowedMcpServers")==[] for _,d,_ in layers):
        notes.append("MCP 許可リストが空の設定あり。サーバー接続可否を /mcp で確認")
    for full,finding in result["mcp"].items():
        mode,evidence,conditional=mcp.inspect(full,layers,lock)
        finding.update(rule=mode,sources=evidence,conditional=conditional)
        if mode=="allow":
            notes.append("MCP 事前許可候補。書込・送信ツールを分離して再審査")
    for dest,finding in result["hosts"].items():
        hits={"allow":[],"deny":[]}
        for label,net,d,admin in networks:
            for mode,key in (("allow","allowedDomains"),("deny","deniedDomains")):
                if mode=="allow" and ((managed and not admin) or (skip_repo and label in ("共有","個別"))):
                    continue
                domains=sw.field(net,(key,))[:]
                for rule in sw.field(d,("permissions",mode)):
                    spec=re.fullmatch(r"WebFetch\(domain:([^)]+)\)",rule)
                    if spec:
                        domains.append(spec[1])
                if any(match(domain,dest) for domain in domains):
                    hits[mode].append(label)
        finding.update(rule="deny" if hits["deny"] else "allow" if hits["allow"] else
                       "許可外候補" if managed or strict else "不明",sources=hits)
    if result["hosts"] or result["mcp"]:
        notes.append("URL は参照候補。Sandbox のホスト判定は WebFetch や MCP の送信制御を保証しません")
    if {"secrets","environment"} & set(result["signals"]) and (result["hosts"] or "upload" in result["signals"]):
        notes.append("秘密情報参照と通信の候補が併存。値の流れと送信先を手動追跡。送信の事実は未確定")
    result["environment"]=list(dict.fromkeys(notes))
