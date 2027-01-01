"""Compare complete MCP tools/list results offline using only the Python standard library."""

import argparse
import json
from pathlib import Path
import sys


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def reject_constant(_):
    raise ValueError("non-finite JSON number")


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False, sort_keys=True)


def read_listing(path):
    data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_object,
                      parse_constant=reject_constant)
    if not isinstance(data, dict) or "error" in data:
        raise ValueError("expected a successful listing")
    if "result" in data:
        if data.get("jsonrpc") != "2.0" or "id" not in data or "tools" in data:
            raise ValueError("expected a JSON-RPC 2.0 response envelope")
        data = data["result"]
    if not isinstance(data, dict) or not isinstance(data.get("tools"), list):
        raise ValueError("missing tools array")
    if "nextCursor" in data and data["nextCursor"] is not None:
        raise ValueError("incomplete listing, collect all pages first")
    index = {}
    for i, tool in enumerate(data["tools"]):
        name = tool.get("name") if isinstance(tool, dict) else None
        if not isinstance(name, str) or not name.strip() or name in index:
            raise ValueError(f"missing, invalid or duplicate name at tools[{i}]")
        for field in ("inputSchema", "outputSchema"):
            if field == "outputSchema" and field not in tool:
                continue
            if not isinstance(tool.get(field), dict) or tool[field].get("type") != "object":
                raise ValueError(f"expected an object schema at tools[{i}].{field}")
        index[name] = tool
    return index, {"tools": len(index), "bytes": len(compact(data).encode("utf-8"))}


def compare(before, after):
    changed = {}
    for name in sorted(before.keys() & after.keys()):
        a, b = before[name], after[name]
        fields = sorted(k for k in a.keys() | b.keys()
                        if k not in a or k not in b or compact(a[k]) != compact(b[k]))
        if fields:
            changed[name] = fields
    return {"added": sorted(after.keys() - before.keys()),
            "removed": sorted(before.keys() - after.keys()), "changed": changed}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--fail-on-change", action="store_true", help="fail on any tool definition change")
    parser.add_argument("--max-tools", type=int)
    parser.add_argument("--max-bytes", type=int)
    args = parser.parse_args()
    if args.fail_on_change and not args.baseline:
        parser.error("--fail-on-change requires --baseline")
    limits = {"tools": args.max_tools, "bytes": args.max_bytes}
    if any(limit is not None and limit < 0 for limit in limits.values()):
        parser.error("limits must be non-negative")
    source = "candidate"
    try:
        after, stats = read_listing(args.candidate)
        exceeded = [k for k, limit in limits.items() if limit is not None and stats[k] > limit]
        report = {"candidate": stats, "exceeded": exceeded}
        failed = bool(exceeded)
        if args.baseline:
            source = "baseline"
            before, report["baseline"] = read_listing(args.baseline)
            diff = compare(before, after)
            report["diff"] = diff
            failed = failed or (args.fail_on_change and any(diff.values()))
    except (ValueError, OSError, RecursionError) as exc:
        print(f"Invalid {source} listing: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2))
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
