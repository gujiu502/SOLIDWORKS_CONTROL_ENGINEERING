"""Check the policy launcher's local prerequisites without opening SOLIDWORKS."""
from __future__ import annotations

import argparse
from importlib.metadata import PackageNotFoundError, version
import json
import sys

from bootstrap import ROOT, UPSTREAM, UPSTREAM_COMMIT


def status() -> dict:
    checks = []

    def record(name, passed, detail):
        checks.append({"name": name, "passed": passed, "detail": detail})

    record("platform", sys.platform == "win32", sys.platform)
    record("python", sys.version_info >= (3, 12) and sys.maxsize > 2**32,
           f"{sys.version_info.major}.{sys.version_info.minor} ({64 if sys.maxsize > 2**32 else 32}-bit)")
    upstream_ready = (UPSTREAM / "solidworks_mcp_server.py").is_file()
    record("upstream source", upstream_ready,
           f"Expected revision {UPSTREAM_COMMIT}" if upstream_ready else "Run scripts/setup.ps1 to restore the pinned checkout")
    for package in ("mcp", "jsonschema", "pywin32"):
        try:
            installed = version(package)
        except PackageNotFoundError:
            record(package, False, "Install the project requirements in the project environment")
        else:
            compatible = package != "mcp" or installed.startswith("1.")
            record(package, compatible, installed if compatible else f"{installed}; MCP 1.x is required")

    config = ROOT / "config" / "environment.json"
    try:
        settings = json.loads(config.read_text(encoding="utf-8"))
        record("base configuration", isinstance(settings, dict),
               "Valid JSON object" if isinstance(settings, dict) else "Expected a JSON object")
    except (OSError, ValueError):
        record("base configuration", False, "config/environment.json is missing or invalid")

    return {"passed": all(item["passed"] for item in checks), "checks": checks}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="Emit a JSON report")
    args = parser.parse_args(argv)
    report = status()
    if args.json:
        print(json.dumps(report, ensure_ascii=False))
    else:
        for check in report["checks"]:
            result = "OK" if check["passed"] else "FAIL"
            print(f"{result:4}  {check['name']}: {check['detail']}")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
