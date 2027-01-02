"""Optional admin-installed PreToolUse hook. Reads stdin only, never logs tool input."""
import json
import sys

def check():
    prefix, *approved = sys.argv[1:]
    raw = sys.stdin.buffer.read(1024*1024+1)
    if len(raw)>1024*1024:
        return False
    event = json.loads(raw)
    name = event.get("tool_name")
    return (event.get("hook_event_name")=="PreToolUse"
            and prefix.startswith("mcp__") and prefix.endswith("__")
            and isinstance(name,str) and name.startswith(prefix)
            and name in approved)

if __name__=="__main__":
    try:
        ok=check()
    except Exception:
        ok=False
    if not ok:
        print("MCP tool outside the reviewed read-only list or invalid hook input.",file=sys.stderr)
        sys.exit(2)
    # No permissionDecision: leave all ordinary permission checks in place.
