"""Run the unmodified upstream suite and a real MCP stdio connection probe."""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
import unittest
from datetime import datetime, timezone

from bootstrap import ROOT, UPSTREAM, load_upstream


async def probe(live: bool) -> dict:
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
    params = StdioServerParameters(
        command=sys.executable, args=[str(ROOT / "scripts" / "upstream_server.py")],
        cwd=str(ROOT), env={"PYTHONIOENCODING": "utf-8", "SOLIDWORKS_LIVE_PROBE": "1" if live else "0"})
    result = {}
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            result["initialize"] = (await session.initialize()).model_dump(mode="json")
            tools = (await session.list_tools()).tools
            result["tools"] = [tool.model_dump(mode="json") for tool in tools]
            for name in (["connect_solidworks", "get_environment_status", "get_capabilities"]
                         if live else ["get_capabilities"]):
                called = await session.call_tool(name, {})
                result[name] = called.model_dump(mode="json")
                texts = [item.text for item in called.content if item.type == "text"]
                if called.isError or any(text.startswith("[ERROR]") for text in texts):
                    result["passed"] = False
                    return result
                if name == "get_environment_status":
                    details = json.loads(texts[0].partition("Details: ")[2])
                    if details.get("modal_dialog", {}).get("modal"):
                        result["passed"] = False
                        result["human_action_required"] = True
                        result["reason"] = "Unknown SOLIDWORKS modal dialog; no CAD mutation attempted"
                        return result
    result["passed"] = True
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    settings = load_upstream()
    out = ROOT / "artifacts" / "baseline"
    out.mkdir(parents=True, exist_ok=True)
    suite = unittest.defaultTestLoader.discover(str(UPSTREAM / "tests"), pattern="test_*.py")
    with (out / "unittest.txt").open("w", encoding="utf-8") as stream:
        tested = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
    report = {"timestamp": datetime.now(timezone.utc).isoformat(),
              "python": sys.version, "settings": settings,
              "tests_run": tested.testsRun, "failures": len(tested.failures),
              "errors": len(tested.errors), "unit_passed": tested.wasSuccessful(),
              "live_requested": args.live}
    try:
        report["mcp"] = asyncio.run(asyncio.wait_for(probe(args.live), timeout=180))
    except Exception as exc:
        report["mcp"] = {"passed": False, "error": repr(exc)}
    (out / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), "utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "mcp"}, ensure_ascii=False))
    print(f"MCP passed: {report['mcp']['passed']}; report: {out}")
    return 0 if tested.wasSuccessful() and report["mcp"]["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
