"""Baseline acceptance of upstream native cylinder operations, on a new part only.

This is a test harness, not a replacement CAD tool. Unknown modals stop execution.
"""
from __future__ import annotations

import json
import math
import sys
import uuid

from bootstrap import ROOT, load_upstream, ensure_shortcut_session


def main() -> int:
    load_upstream()
    ensure_shortcut_session()
    from solidworks_mcp.automation import SolidWorksAutomation
    from solidworks_mcp.automation.com_utils import com_get, detect_modal_dialog

    out = ROOT / "artifacts" / "live-example" / uuid.uuid4().hex
    out.mkdir(parents=True, exist_ok=False)
    sw = SolidWorksAutomation()
    report = {"passed": False, "output_directory": str(out), "steps": [], "checks": []}

    def call(tool_name, **arguments):
        ui = detect_modal_dialog()
        if ui.get("modal"):
            report["human_action_required"] = True
            report["ui"] = ui
            raise RuntimeError("Unknown modal dialog: no further CAD commands executed")
        result = getattr(sw, tool_name)(**arguments)
        report["steps"].append({"tool": tool_name, "arguments": arguments, "result": result})
        if not result.get("success"):
            raise RuntimeError(f"{tool_name}: {result.get('message')}")
        if detect_modal_dialog().get("modal"):
            report["human_action_required"] = True
            raise RuntimeError(f"Modal appeared after {tool_name}; execution stopped")
        return result.get("data", {})

    def check(name, passed, actual):
        report["checks"].append({"name": name, "passed": bool(passed), "actual": actual})
        if not passed:
            raise RuntimeError(f"Readback failed: {name}: {actual}")

    try:
        call("connect")
        call("create_new_part")
        # No existing model is modified. The original document remains open.
        source = out / f"Cylinder_{out.name}.SLDPRT"
        call("save_document", filepath=str(source))
        info = call("get_document_info")
        check("document_identity", info["type_code"] == 1 and
              info["path"].casefold() == str(source).casefold(), info)
        initial = sw._transaction_snapshot(sw.app.ActiveDoc)
        call("create_sketch", plane="Front")
        call("draw_circle", x=0, y=0, radius=25, unit="mm")
        # Preserve the disposable part before the high-risk feature operation.
        checkpoint = sw._create_checkpoint(
            sw.app.ActiveDoc, "baseline-cylinder",
            {"path": str(out / "checkpoints" / "before-extrude.SLDPRT")},
            sw._transaction_snapshot(sw.app.ActiveDoc))
        report["checkpoint"] = checkpoint
        check("checkpoint_saved", checkpoint.get("success"), checkpoint)
        # The upstream package example uses the legacy native extrude entry.
        call("extrude_sketch", depth=10, unit="mm")
        doc, error = sw.get_active_doc()
        if error:
            raise RuntimeError(str(error))
        check("rebuild", bool(com_get(doc, "EditRebuild3")), "EditRebuild3")
        after = sw._transaction_snapshot(doc)
        check("feature_tree_growth", after["feature_count"] > initial["feature_count"], after)
        bodies = call("list_bodies", unit="mm")
        check("body_count", bodies["count"] == 1, bodies["count"])
        box = bodies["bodies"][0]["bbox"]
        spans = [box["max"][i] - box["min"][i] for i in range(3)]
        check("bbox_mm", all(math.isclose(a, b, abs_tol=0.01, rel_tol=0)
                              for a, b in zip(spans, [50, 50, 10])), spans)
        volumes = call("body_volume", unit="mm")
        volume = volumes["bodies"][0]["volume"]
        check("volume_mm3", math.isclose(volume, math.pi * 25**2 * 10, rel_tol=0.001), volume)
        feature = call("get_feature_status", name=after["features"][-1]["name"])
        check("feature_alive", feature["alive"] and not feature["suppressed"], feature)
        call("save_document")
        # Independently verify persistence and reacquire post-save COM objects.
        call("close_document", save=False)
        call("open_document", filepath=str(source))
        reopened = call("list_bodies", unit="mm")
        check("reopened_body_count", reopened["count"] == 1, reopened)
        call("export_bundle", sldprt_path=str(out / "Cylinder.SLDPRT"),
             step_path=str(out / "Cylinder.step"), stl_directory=str(out / "stl"),
             overwrite=False, unit="mm")
        call("take_screenshot", path=str(out / "isometric.png"), orientation="isometric")
        for filename in ("Cylinder.SLDPRT", "Cylinder.step", "isometric.png"):
            path = out / filename
            check(f"artifact_{filename}", path.exists() and path.stat().st_size > 0, str(path))
        report["passed"] = True
    except Exception as exc:
        report["error"] = repr(exc)
    finally:
        # Preserve partial output for diagnosis; never discard or close user work.
        (out / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False, default=str), "utf-8")
        print(json.dumps({"passed": report["passed"], "error": report.get("error"),
                          "report": str(out / "report.json")}, ensure_ascii=False))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
