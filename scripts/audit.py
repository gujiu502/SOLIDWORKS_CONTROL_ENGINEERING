"""Export discovered schemas and source locations; markers are evidence, not proof."""
from __future__ import annotations

import ast
import asyncio
import inspect
import json
from pathlib import Path

from bootstrap import ROOT, UPSTREAM, load_upstream


def main() -> None:
    load_upstream()
    from solidworks_mcp import server
    from solidworks_mcp.automation import SolidWorksAutomation
    from solidworks_mcp.tool_registry import MUTATING_TOOLS, NEW_TOOL_NAMES

    dispatch = {}
    tree = ast.parse(inspect.getsource(server.call_tool))
    for node in ast.walk(tree):
        if not isinstance(node, ast.If) or not isinstance(node.test, ast.Compare):
            continue
        test = node.test
        if not isinstance(test.left, ast.Name) or test.left.id != "name":
            continue
        if len(test.comparators) != 1 or not isinstance(test.comparators[0], ast.Constant):
            continue
        calls = []
        for statement in node.body:
            for call in ast.walk(statement):
                if not isinstance(call, ast.Call):
                    continue
                fn = call.func
                if isinstance(fn, ast.Attribute) and isinstance(fn.value, ast.Name):
                    if fn.value.id == "sw_automation":
                        calls.append(fn.attr)
                elif isinstance(fn, ast.Name) and fn.id.startswith("_"):
                    calls.append(fn.id)
        dispatch[test.comparators[0].value] = sorted(set(calls))

    records = []
    for tool in asyncio.run(server.list_tools()):
        methods = [tool.name] if tool.name in NEW_TOOL_NAMES else dispatch.get(tool.name, [])
        locations = []
        for name in methods:
            method = getattr(SolidWorksAutomation, name, None) or getattr(server, name, None)
            if method is None:
                continue
            source, line = inspect.getsourcelines(method)
            filename = inspect.getsourcefile(method)
            path = Path(filename)
            relative = path.relative_to(ROOT) if not path.is_relative_to(UPSTREAM) else path.relative_to(UPSTREAM)
            locations.append({"method": name,
                              "file": str(relative),
                              "line": line,
                              "readback_markers": [marker for marker in (
                                  "SystemValue", "GetFaces", "GetBodyBox", "GetMassProperties",
                                  "EditRebuild3", "_verify", "rollback", "os.path.exists")
                                  if marker in "".join(source)]})
        records.append({"name": tool.name, "registry_mutating": tool.name in MUTATING_TOOLS,
                        "implementations": locations, "schema": tool.inputSchema})
    out = ROOT / "docs"
    out.mkdir(exist_ok=True)
    (out / "tool-inventory.json").write_text(json.dumps(records, indent=2, ensure_ascii=False), "utf-8")
    rows = ["# Upstream tool inventory", "", "Source-marker matches are navigation aids, not verification guarantees.",
            "", "| Tool | Registry mutation | Implementation |", "| --- | --- | --- |"]
    for record in records:
        links = "; ".join(f"`{loc['file']}:{loc['line']} ({loc['method']})`"
                          for loc in record["implementations"]) or "server dispatch / external worker"
        rows.append(f"| `{record['name']}` | {record['registry_mutating']} | {links} |")
    (out / "TOOL_INVENTORY.md").write_text("\n".join(rows) + "\n", "utf-8")
    print(f"Audited {len(records)} tools; {sum(r['registry_mutating'] for r in records)} marked mutating")


if __name__ == "__main__":
    main()
