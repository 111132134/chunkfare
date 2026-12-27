"""Measure the initial and deferred file sets of Vite entries."""

import argparse
import gzip
import json
from pathlib import Path, PureWindowsPath
import sys


def unique_keys(pairs):
    node = {}
    for key, value in pairs:
        if key in node:
            raise ValueError(f"清单中有重复键 {key!r}")
        node[key] = value
    return node


def check_graph(graph):
    if not isinstance(graph, dict):
        raise ValueError("清单顶层必须是对象")
    for key, node in graph.items():
        if not isinstance(node, dict) or not isinstance(node.get("file"), str):
            raise ValueError(f"{key!r} 缺少 file 字符串")
        if not isinstance(node.get("isEntry", False), bool):
            raise ValueError(f"{key!r} 的 isEntry 必须是布尔值")
        for field in ("css", "assets", "imports", "dynamicImports"):
            refs = node.get(field, [])
            if not isinstance(refs, list) or not all(isinstance(p, str) for p in refs):
                raise ValueError(f"{key!r} 的 {field} 应为字符串数组")
            if field in ("imports", "dynamicImports"):
                for ref in refs:
                    if ref not in graph:
                        raise ValueError(f"{key!r} 引用了不存在的 {ref!r}")


def files(graph, entry, include_dynamic):
    pending, seen, paths = [entry], set(), set()
    while pending:
        key = pending.pop()
        if key in seen:
            continue
        seen.add(key)
        node = graph[key]
        paths.add(node["file"])
        paths.update(node.get("assets", []))
        paths.update(node.get("css", []))
        pending.extend(node.get("imports", []))
        if include_dynamic:
            pending.extend(node.get("dynamicImports", []))
    return paths


def measure(root, name):
    if (PureWindowsPath(name).drive or "\\" in name or ":" in name
            or any(p in ("", ".", "..") for p in name.split("/"))):
        raise ValueError(f"不安全的资源路径 {name!r}")
    path = (root / name).resolve(strict=True)
    if not path.is_relative_to(root) or not path.is_file():
        raise ValueError(f"资源越界或不是文件 {name!r}")
    content = path.read_bytes()
    return {"bytes": len(content), "gzip": len(gzip.compress(content, compresslevel=9, mtime=0)),
            "initial": [], "lazy": []}


def analyze(graph, root, budget=None):
    check_graph(graph)
    root = root.resolve(strict=True)
    entries, resources = [], {}
    for key, node in sorted(graph.items()):
        if not node.get("isEntry"):
            continue
        initial = files(graph, key, False)
        lazy = files(graph, key, True) - initial
        entry = {"name": key}
        for phase, paths in (("initial", initial), ("lazy", lazy)):
            for name in sorted(paths):
                if name not in resources:
                    resources[name] = measure(root, name)
                resources[name][phase].append(key)
            entry[phase] = {unit: sum(resources[p][unit] for p in paths)
                            for unit in ("bytes", "gzip")}
            entry[phase]["count"] = len(paths)
        entry["over"] = budget is not None and entry["initial"]["gzip"] > budget
        entries.append(entry)
    if not entries:
        raise ValueError("没有标记 isEntry 的入口")
    return {"budget": budget, "entries": entries, "resources": resources}


def readable(report):
    if report["budget"] is not None:
        print(f"初始 gzip 上限 {report['budget']:,} B")
    for entry in report["entries"]:
        print(f"{entry['name']}  {'超额' if entry['over'] else ''}")
        for phase, label in (("initial", "初始"), ("lazy", "按需")):
            cost = entry[phase]
            print(f"  {label} {cost['count']} 项  {cost['bytes']:,} B  gzip {cost['gzip']:,} B")
    for name, info in sorted(report["resources"].items()):
        if len(info["initial"] + info["lazy"]) > 1:
            print(f"共享 {name}  初始 {', '.join(info['initial']) or '无'}"
                  f"  按需 {', '.join(info['lazy']) or '无'}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dist", type=Path, help="Vite 输出目录")
    parser.add_argument("--manifest", type=Path, help="默认 DIST/.vite/manifest.json")
    parser.add_argument("--budget", type=int, help="每个入口的初始 gzip 字节上限")
    parser.add_argument("--json", action="store_true", help="标准输出改用 JSON")
    parser.add_argument("--html", type=Path, help="另存一份全新离线报告")
    args = parser.parse_args()
    if args.budget is not None and args.budget < 0:
        parser.error("预算不能为负")
    try:
        manifest = args.manifest or args.dist / ".vite/manifest.json"
        graph = json.loads(manifest.read_text(encoding="utf-8"), object_pairs_hook=unique_keys)
        report = analyze(graph, args.dist, args.budget)
        if args.html:
            template = Path(__file__).with_name("report.html").read_text(encoding="utf-8")
            payload = json.dumps(json.dumps(report)).replace("<", r"\u003c")
            with args.html.open("x", encoding="utf-8") as output:
                output.write(template.replace("/*REPORT*/", payload))
        if args.json:
            print(json.dumps(report, ensure_ascii=False, indent=2))
        else:
            readable(report)
        return int(any(entry["over"] for entry in report["entries"]))
    except (OSError, ValueError, RuntimeError) as error:
        print(f"chunkfare: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
