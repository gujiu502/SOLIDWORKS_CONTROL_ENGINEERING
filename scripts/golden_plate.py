"""Live specification acceptance: centered plate, holes, fillet, edit and rollback."""
from __future__ import annotations

import json
import math
import uuid

from bootstrap import ROOT, ensure_shortcut_session, load_upstream


def base_profile() -> dict:
    points = [[-50, -30], [50, -30], [50, 30], [-50, 30]]
    entities = [{"id": f"e{i}", "type": "line", "start": points[i], "end": points[(i + 1) % 4]}
                for i in range(4)]
    entities.append({"id": "diagonal", "type": "centerline", "start": points[0], "end": points[2]})
    # SOLIDWORKS merges identical endpoints on creation; duplicate coincident relations are rejected.
    constraints = [{"type": "horizontal" if i % 2 == 0 else "vertical", "entities": [f"e{i}"]}
                    for i in range(4)]
    constraints += [{"type": "midpoint", "entities": ["diagonal", "origin"]}]
    return {"name": "BaseProfile", "plane": "Front", "unit": "mm", "entities": entities,
            "constraints": constraints,
            "dimensions": [{"id": "WIDTH", "type": "length", "entity": "e0", "value": 100,
                             "text_position": [0, -40]},
                            {"id": "HEIGHT", "type": "length", "entity": "e1", "value": 60,
                             "text_position": [60, 0]}],
            "solve": {"target": "fully_defined"}, "validation": {"require_closed": True, "closed_contours": 1}}


def hole_profile() -> dict:
    centres = [[-40, -20], [40, -20], [40, 20], [-40, 20]]
    entities = [{"id": f"h{i}", "type": "circle", "center": centre, "radius": 3}
                for i, centre in enumerate(centres)]
    dimensions = []
    for i, (x, y) in enumerate(centres):
        dimensions += [{"id": f"HOLE_D_{i}", "type": "diameter", "entities": [f"h{i}"], "value": 6,
                        "text_position": [x + 6, y + 6]},
                       {"id": f"HOLE_X_{i}", "type": "horizontal", "entities": ["origin", f"h{i}.center"],
                        "value": 40, "text_position": [x / 2, y - 8]},
                       {"id": f"HOLE_Y_{i}", "type": "vertical", "entities": ["origin", f"h{i}.center"],
                        "value": 20, "text_position": [x + 8, y / 2]}]
    return {"name": "MountHoles", "plane": "Front", "unit": "mm", "entities": entities,
            "dimensions": dimensions, "solve": {"target": "fully_defined"},
            "validation": {"closed_contours": 4}}


def main() -> int:
    load_upstream()
    ensure_shortcut_session()
    from solidworks_mcp.automation import SolidWorksAutomation
    from solidworks_mcp.automation.com_utils import com_get, typed
    from solidworks_control.verified import VerifiedDimension, TolerancePolicy, read_model_state

    run_id = uuid.uuid4().hex
    out = ROOT / "artifacts" / "golden-plate" / run_id
    out.mkdir(parents=True, exist_ok=False)
    source = out / f"GoldenPlate_{run_id}.SLDPRT"
    sw = SolidWorksAutomation()
    tolerance = TolerancePolicy()
    report = {"passed": False, "steps": [], "checks": [], "path": str(source)}

    def check(name, passed, actual):
        report["checks"].append({"name": name, "passed": bool(passed), "actual": actual})
        if not passed:
            raise RuntimeError(f"Verification failed: {name}")

    def call(tool_name, **arguments):
        blocked = sw.ui_preflight(tool_name, arguments, mutating=True)
        if blocked:
            raise RuntimeError(blocked["message"])
        result = getattr(sw, tool_name)(**arguments)
        report["steps"].append({"tool": tool_name, "arguments": arguments, "result": result})
        if not result.get("success"):
            raise RuntimeError(f"{tool_name}: {result.get('message')}")
        post = sw.ui_postflight(tool_name, result, mutating=True)
        if not post.get("success"):
            raise RuntimeError(post["message"])
        return result.get("data", {})

    def geometry(width):
        doc, error = sw.get_active_doc()
        if error:
            raise RuntimeError(error["message"])
        rebuilt = bool(com_get(doc, "EditRebuild3"))
        state = read_model_state(sw, doc)
        check(f"geometry_{width}", rebuilt and not state["rebuild_errors"] and state["body_count"] == 1 and
              all(tolerance.length(a, b) for a, b in zip(state["bbox_mm"], [width, 60, 8])), state)
        cylinders = []
        for body in doc.GetBodies2(0, False) or []:
            for face in com_get(body, "GetFaces") or []:
                surface = typed(com_get(face, "GetSurface"), "ISurface")
                if surface is not None and surface.IsCylinder():
                    values = surface.CylinderParams
                    centre = [sw.units.from_meters(float(v), "mm") for v in values[:3]]
                    radius = sw.units.from_meters(float(values[6]), "mm")
                    cylinders.append({"centre_mm": centre, "radius_mm": radius})
        holes = [c for c in cylinders if tolerance.length(c["radius_mm"], 3) and
                 tolerance.length(abs(c["centre_mm"][0]), 40) and tolerance.length(abs(c["centre_mm"][1]), 20)]
        corners = [c for c in cylinders if tolerance.length(c["radius_mm"], 3) and
                   tolerance.length(abs(c["centre_mm"][0]), width / 2 - 3) and
                   tolerance.length(abs(c["centre_mm"][1]), 27)]
        check(f"holes_and_fillets_{width}", len(holes) == 4 and len(corners) == 4, cylinders)
        expected_volume = (width * 60 - (4 - math.pi) * 3**2 - 4 * math.pi * 3**2) * 8
        check(f"volume_{width}", math.isclose(state["volume_mm3"], expected_volume, rel_tol=0.001), state["volume_mm3"])
        return state

    try:
        call("connect")
        call("create_new_part")
        call("save_document", filepath=str(source))
        initial = sw._transaction_snapshot(sw.app.ActiveDoc)
        checkpoint = sw._create_checkpoint(sw.app.ActiveDoc, "golden-start",
            {"path": str(out / "checkpoints" / "start.SLDPRT")}, initial)
        check("initial_checkpoint", checkpoint.get("success"), checkpoint)
        profile = call("create_parametric_sketch", **base_profile())
        width_dimension = next(d["name"] for d in profile["dimensions"] if d["id"] == "WIDTH")
        report["width_dimension"] = width_dimension
        check("base_fully_defined", profile["status"] == "fully_defined", profile["status"])
        dof = call("analyze_sketch_dof", sketch_name="BaseProfile")
        check("base_dof", dof["status"] == "fully_defined" and dof["remaining_dof"] == 0, dof)
        call("advanced_extrude", sketch_name="BaseProfile", depth=8, feature_name="BaseThickness", unit="mm")
        body_name = call("list_bodies", unit="mm")["bodies"][0]["name"]
        call("rename_body", old_name=body_name, new_name="PlateBody")
        holes = call("create_parametric_sketch", **hole_profile())
        check("holes_fully_defined", holes["status"] == "fully_defined", holes["status"])
        call("advanced_cut", sketch_name="MountHoles", end_condition="through_all_both",
             scope_bodies=["PlateBody"], feature_name="MountHoleCut", unit="mm")
        rays = [{"origin": [x + math.copysign(20, x), y + math.copysign(20, y), 4],
                 "direction": [-math.copysign(1, x), -math.copysign(1, y), 0], "radius": 0.2}
                for x, y in [(-50, -30), (50, -30), (50, 30), (-50, 30)]]
        call("fillet_edges", radius=3, edge_rays=rays, feature_name="OuterFillet", unit="mm")
        call("save_document")
        call("close_document", save=False)
        call("open_document", filepath=str(source))
        report["state_100"] = geometry(100)
        call("export_bundle", sldprt_path=str(out / "Plate100.SLDPRT"), step_path=str(out / "Plate100.step"),
             stl_directory=str(out / "stl100"), unit="mm")
        setter = VerifiedDimension(sw, out / "checkpoints")
        edited = setter.set_dimension(width_dimension, 120, str(source), [120, 60, 8])
        report["edit"] = edited
        check("width_edit", edited["success"] and edited["verification"]["passed"], edited)
        report["state_120"] = geometry(120)
        replay = setter.set_dimension(width_dimension, 120, str(source), [120, 60, 8])
        check("idempotent_edit", replay["success"] and not replay["changed"], replay)
        failed = setter.set_dimension(width_dimension, 130, str(source), [999, 60, 8])
        report["injected_failure"] = failed
        check("verified_rollback", not failed["success"] and not failed["changed"] and
              failed["recovery"]["parameter_restored"], failed)
        report["state_after_rollback"] = geometry(120)
        call("save_document")
        call("close_document", save=False)
        call("open_document", filepath=str(source))
        report["state_reopened"] = geometry(120)
        call("export_bundle", sldprt_path=str(out / "Plate120.SLDPRT"), step_path=str(out / "Plate120.step"),
             stl_directory=str(out / "stl120"), unit="mm")
        call("take_screenshot", path=str(out / "isometric.png"), orientation="isometric")
        report["passed"] = True
    except Exception as exc:
        report["error"] = repr(exc)
    finally:
        (out / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str), "utf-8")
        print(json.dumps({"passed": report["passed"], "error": report.get("error"),
                          "report": str(out / "report.json")}, ensure_ascii=False))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
