"""Plan, export and verify a reviewed JSON proposal; never activate settings."""
import argparse
import json
import os
from pathlib import Path
import stat
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import switch as sw

PURPOSES = {
    "mcp-policy": {"permissions"},
    "network": {"disableAutoMode", "permissions", "sandbox"},
    "hook-config": {"disableSkillShellExecution", "hooks"},
}
RESERVED = {".claude", ".agents", ".codex", ".ssh", ".aws", ".azure",
            ".kube", ".gnupg", ".config", ".git", ".docker",
            ".claude-policy-advisor", ".claude-policy-advisor-trust"}
NAMES = {"settings.json", "settings.local.json", "managed-settings.json",
         ".credentials.json", ".claude.json"}


def absolute(value):
    path = Path(value)
    sw.require(path.is_absolute() and str(path) == value and ".." not in path.parts,
               "Use normalized absolute paths.")
    return path


def directory(path):
    """Open every component without following links; return a pinned descriptor."""
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    fd = os.open(path.anchor, flags)
    try:
        for part in path.parts[1:]:
            child = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = child
        return fd
    except BaseException:
        os.close(fd)
        raise


def read_file(parent, name):
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        sw.require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                   and before.st_size <= sw.LIMIT, "Expected a bounded regular JSON file.")
        data = stream.read(sw.LIMIT + 1)
        after = os.fstat(stream.fileno())
        sw.require(len(data) == before.st_size and
                   (before.st_size, before.st_mtime_ns, before.st_ctime_ns) ==
                   (after.st_size, after.st_mtime_ns, after.st_ctime_ns),
                   "Source changed while reading.")
        return data


def identity(fd):
    meta = os.fstat(fd)
    return [meta.st_dev, meta.st_ino]


def run(args):
    sw.require(os.name == "posix", "POSIX is required.")
    source, output, workspace = map(absolute, (args.source, args.output, args.workspace))
    for path in (source, output):
        sw.require(not RESERVED.intersection(part.casefold() for part in path.parts)
                   and path.name.casefold() not in NAMES,
                   "Use a proposal path outside active configuration and credential directories.")
    sw.require(output.suffix == ".json" and output != source and
               workspace != output and workspace not in output.parents,
               "Use a new JSON output outside the workspace and distinct from the source.")
    opened = []
    try:
        for path in (source.parent, output.parent, workspace):
            opened.append(directory(path))
        src, dst, work = opened
        meta = os.fstat(dst)
        sw.require(meta.st_uid == os.getuid() and not meta.st_mode & 0o077,
                   "Output parent must be an existing private directory owned by this user.")
        raw = read_file(src, source.name)
        data = sw.decode(raw)
        sw.require(data and set(data) <= PURPOSES[args.purpose],
                   "Proposal keys do not match the selected purpose.")
        payload = sw.encode(data)
        script = Path(__file__).resolve()
        binding = [str(source), str(output), str(workspace), args.purpose,
                   args.claude_version, sw.digest(raw), sw.digest(payload),
                   identity(src), identity(dst), identity(work),
                   sw.digest(script.read_bytes()), sw.digest(Path(sw.__file__).read_bytes())]
        plan_id = sw.digest(sw.encode(binding))
        result = {"status": "PLANNED", "plan_id": plan_id, "output": str(output),
                  "purpose": args.purpose, "sha256": sw.digest(payload),
                  "claude_version": args.claude_version, "runtime": "NOT_VERIFIED",
                  "policy": "REVIEW_REQUIRED"}
        if args.action == "verify":
            sw.require(args.plan_id == plan_id, "Plan changed; review a fresh plan.")
            sw.require(read_file(dst, output.name) == payload, "ARTIFACT_MISMATCH")
            mode = os.stat(output.name, dir_fd=dst, follow_symlinks=False)
            sw.require(mode.st_uid == os.getuid() and not mode.st_mode & 0o077,
                       "Candidate permissions are not private.")
            result["status"] = "ARTIFACT_MATCH"
        else:
            try:
                os.stat(output.name, dir_fd=dst, follow_symlinks=False)
            except FileNotFoundError:
                pass
            else:
                raise sw.Stop("Output already exists; use a new revision path.")
            if args.action == "export":
                sw.require(args.plan_id == plan_id, "Plan changed; review a fresh plan.")
                sw.require(read_file(src, source.name) == raw, "Source changed; re-plan.")
                # O_EXCL preserves any competing file, including a dangling symlink.
                fd = os.open(output.name, os.O_WRONLY | os.O_CREAT | os.O_EXCL |
                             os.O_NOFOLLOW, 0o600, dir_fd=dst)
                with os.fdopen(fd, "wb") as stream:
                    stream.write(payload)
                    stream.flush()
                    os.fsync(stream.fileno())
                sw.require(read_file(dst, output.name) == payload, "Export verification failed.")
                result["status"] = "EXPORTED"
        print(json.dumps(result, ensure_ascii=True))
    finally:
        for fd in reversed(opened):
            os.close(fd)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("plan", "export", "verify"))
    parser.add_argument("--source", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--workspace", required=True)
    parser.add_argument("--purpose", required=True, choices=PURPOSES)
    parser.add_argument("--claude-version", default="unknown")
    parser.add_argument("--plan-id")
    args = parser.parse_args()
    try:
        run(args)
    except sw.Stop as error:
        # Stop messages are fixed helper diagnostics, never source JSON values.
        print(json.dumps({"status": "BLOCKED", "reason": str(error),
                          "runtime": "NOT_VERIFIED"}))
        return 2
    except OSError as error:
        print(json.dumps({"status": "BLOCKED", "reason": "FILESYSTEM_CHECK_FAILED",
                          "errno": error.errno, "runtime": "NOT_VERIFIED"}))
        return 2
    except (ValueError, TypeError, RecursionError):
        # Do not echo source JSON, config values, or raw parser errors.
        print(json.dumps({"status": "BLOCKED", "reason": "CHECK_INPUT_PLAN_AND_OUTPUT",
                          "runtime": "NOT_VERIFIED"}))
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
