"""Offline comparison of one managed JSON document. Never print input values."""
import argparse
import json
from pathlib import Path
import sys

def unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate key")
    return result

def invalid_constant(_):
    raise ValueError("non-standard number")

def read(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 2**20:
        raise ValueError("invalid file")
    return json.loads(path.read_text(encoding="utf-8-sig"),
                      object_pairs_hook=unique, parse_constant=invalid_constant)

def compare(expected, actual, key=""):
    if type(actual) is not type(expected):
        yield f"{key or 'root'}: 型不一致"
    elif isinstance(expected, dict):
        for name, value in expected.items():
            full = f"{key}.{name}" if key else name
            if name not in actual:
                yield f"{full}: 未指定"
            else:
                yield from compare(value, actual[name], full)
        extra = len(actual.keys() - expected.keys())
        if extra:
            yield f"{key or 'root'}: 基準外キー {extra} 個を要確認"
    elif isinstance(expected, list):
        def canonical(items):
            return {json.dumps(x, sort_keys=True) for x in items}
        a, b = canonical(expected), canonical(actual)
        if a != b or len(actual) != len(expected):
            yield f"{key}: 不足 {len(a-b)} 件、追加 {len(b-a)} 件、重複 {len(actual)-len(b)} 件"
    elif expected != actual:
        yield f"{key}: 値の差異"

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tier", choices=["ume", "take", "matsu"])
    parser.add_argument("file", type=Path)
    args = parser.parse_args()
    try:
        profile = read(Path(__file__).resolve().parent.parent / "assets" / "profiles" / (args.tier+".json"))
        actual = read(args.file)
        findings = list(compare(profile, actual))
    except (OSError, ValueError, RecursionError):
        print("判定不能。通常ファイルの厳密なJSON（1 MiB以下、キー重複なし）を指定してください。")
        return 2
    print("単一ファイルの静的比較。実効設定は未確認。")
    for line in findings:
        print(line)
    if not findings:
        print("基準との差異なし（配列順序を除く）")
    return int(bool(findings))

if __name__ == "__main__":
    sys.exit(main())
