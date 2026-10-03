"""Verify the policy launcher over real MCP stdio against a saved golden model."""
import asyncio
import json
import sys

from bootstrap import ROOT


async def main():
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
    report_path = ROOT / "artifacts" / "golden-plate" / sys.argv[1] / "report.json"
    golden = json.loads(report_path.read_text("utf-8"))
    if not golden["passed"]:
        raise RuntimeError("A passing golden report is required")
    client_config = {"mcpServers": {"solidworks": {"command": sys.executable,
        "args": [str(ROOT / "scripts" / "control_server.py")]}}}
    (ROOT / "config" / "mcp.client.json").write_text(json.dumps(client_config, indent=2, ensure_ascii=False), "utf-8")
    params = StdioServerParameters(command=sys.executable, args=[str(ROOT / "scripts" / "control_server.py")],
                                  cwd=str(ROOT), env={"PYTHONIOENCODING": "utf-8"})
    report = {}
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            report["initialize"] = (await session.initialize()).model_dump(mode="json")
            names = {tool.name for tool in (await session.list_tools()).tools}
            assert "set_dimension" in names and "execute_python" not in names and "execute_python_async" not in names
            report["tools"] = sorted(names)
            called = await session.call_tool("set_dimension", {"dimension": golden["width_dimension"],
                "value_mm": 120, "expected_document": golden["path"], "expected_bbox_mm": [120, 60, 8]})
            result = json.loads(called.content[0].text)
            assert result["success"] and not result["changed"] and result["verification"]["passed"], result
            report["dimension_noop"] = result
            rejected = await session.call_tool("delete_feature", {"name": "OuterFillet", "expected_document": golden["path"]})
            denied = json.loads(rejected.content[0].text)
            assert not denied["success"] and not denied["changed"], denied
            report["unauthorized_delete"] = denied
    report["passed"] = True
    out = report_path.parent / "mcp-smoke.json"
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False), "utf-8")
    print(f"MCP policy smoke passed; {len(names)} tools; {out}")


if __name__ == "__main__":
    asyncio.run(asyncio.wait_for(main(), 120))
