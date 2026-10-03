"""Editable saddle bracket from the user's low-resolution reference drawing."""
from __future__ import annotations

import argparse
import json
import math
import os
import uuid

from bootstrap import ROOT, ensure_shortcut_session, load_upstream, session_identity, running_cad_pids

SPEC = {"width": 77, "depth": 50, "base_thickness": 8,
        "outer_radius": 22, "bore_radius": 14, "mount_hole_diameter": 8,
        "mount_x": 30, "mount_z": [12.5, 37.5], "lug_radius": 8,
        "lug_center_height": 30, "lug_root_height": 18, "lug_thickness": 8,
        "lug_hole_diameter": 8, "corner_radius": 4,
        "pocket_width": 18, "pocket_z": [10, 22], "pocket_floor_height": 16}


def line(name, a, b):
    return {"id": name, "type": "line", "start": a, "end": b}


def polygon(points):
    return [line(f"edge{i}", p, points[(i + 1) % len(points)]) for i, p in enumerate(points)]


def arc(name, start, end, middle):
    return {"id": name, "type": "arc_3pt", "start": start, "end": end, "point": middle}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-id")
    parser.add_argument("--phase", choices=["base", "details", "finish"], default="base")
    args = parser.parse_args()
    load_upstream()
    previous_cad_pids = running_cad_pids()
    ensure_shortcut_session()
    from solidworks_mcp.automation import SolidWorksAutomation
    from solidworks_mcp.automation.com_utils import com_get, typed
    from solidworks_control.verified import read_model_state
    from runtime_compat import standard_plane_aliases

    run_id = args.run_id or uuid.uuid4().hex
    out = ROOT / "artifacts" / "reference-bracket" / run_id
    out.mkdir(parents=True, exist_ok=True)
    source = out / f"SaddleBracket_{run_id}.SLDPRT"
    report_path = out / "report.json"
    report = json.loads(report_path.read_text("utf-8")) if report_path.exists() else {
        "passed": False, "source": str(source), "reference": "examples/bracket/reference.jpg",
        "dimensions_mm": SPEC, "dimension_status": "Estimated from low-resolution drawing; not production dimensions",
        "steps": [], "checks": [], "completed_phases": []}
    sw = SolidWorksAutomation()
    print(f"RUN_ID={run_id}", flush=True)

    def flush():
        report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str), "utf-8")

    def call(tool, identity=True, **arguments):
        if identity:
            doc, error = sw.get_active_doc()
            if error or os.path.normcase(sw._get_doc_path(doc)) != os.path.normcase(str(source)):
                raise RuntimeError("Active document differs from the task-owned bracket")
            feature_name = arguments.get("feature_name")
            feature = sw._find_feature(doc, feature_name) if feature_name else None
            if feature is not None:
                prior = next((s for s in report["steps"] if s["tool"] == tool and s["arguments"] == arguments and
                              s["result"].get("success")), None)
                if prior is None:
                    raise RuntimeError("Refusing to reuse an unverified existing feature")
                code, warning = typed(feature, "IFeature").GetErrorCode2()
                if code and not warning:
                    raise RuntimeError("Existing feature has a rebuild error")
                return prior["result"].get("data", {})
        blocked = sw.ui_preflight(tool, arguments, mutating=True)
        if blocked:
            raise RuntimeError(blocked["message"])
        result = getattr(sw, tool)(**arguments)
        report["steps"].append({"tool": tool, "arguments": arguments, "result": result})
        flush()
        if not result.get("success"):
            raise RuntimeError(f"{tool}: {result.get('message')}")
        post = sw.ui_postflight(tool, result, mutating=True)
        if not post.get("success"):
            raise RuntimeError(post["message"])
        return result.get("data", {})

    def check(name, passed, actual):
        report["checks"].append({"name": name, "passed": bool(passed), "actual": actual})
        flush()
        if not passed:
            raise RuntimeError(f"Verification failed: {name}")

    def end_sketch():
        doc = sw.app.ActiveDoc
        if doc.SketchManager.ActiveSketch is not None:
            doc.SketchManager.InsertSketch(True)
        if doc.SketchManager.ActiveSketch is not None:
            raise RuntimeError("Sketch could not be exited")
        doc.ClearSelection2(True)

    def sketch(name, plane, entities, contours=1):
        end_sketch()
        existing = sw._find_sketch_feature(sw.app.ActiveDoc, name)
        if existing is not None:
            owned = any(s["tool"] == "create_parametric_sketch" and s["arguments"].get("name") == name and
                        s["result"].get("success") for s in report["steps"])
            native = com_get(existing, "GetSpecificFeature2")
            segments = com_get(native, "GetSketchSegments") or []
            check(name + "_resume_native_segments", owned and len(segments) == len(entities), len(segments))
            return
        data = call("create_parametric_sketch", name=name, plane=plane, entities=entities,
                    constraints=[], dimensions=[], solve={},
                    validation={"require_closed": True, "closed_contours": contours}, unit="mm")
        native = com_get(sw._find_sketch_feature(sw.app.ActiveDoc, name), "GetSpecificFeature2")
        segments = com_get(native, "GetSketchSegments") or []
        check(name + "_segments", data.get("entities_created") == len(entities) and len(segments)==len(entities), len(segments))
        end_sketch()

    def checkpoint(stage):
        doc = sw.app.ActiveDoc
        result = sw._create_checkpoint(doc, stage, {"path": str(out / "checkpoints" / (stage + "_" + uuid.uuid4().hex[:8] + ".SLDPRT"))},
                                       sw._transaction_snapshot(doc))
        check("checkpoint_" + stage, result.get("success"), result)

    def geometry(stage):
        doc = sw.app.ActiveDoc
        rebuilt = bool(com_get(doc, "EditRebuild3"))
        state = read_model_state(sw, doc)
        expected = [77, 22 if stage == "base" else 38, 50]
        check("geometry_" + stage, rebuilt and state["body_count"] == 1 and not state["rebuild_errors"] and
              all(abs(a-b) < .01 for a, b in zip(state["bbox_mm"], expected)), state)
        return state

    try:
        call("connect", identity=False)
        if "resources" not in report:
            resource = session_identity(sw.app)
            report["resources"] = [{**resource, "task_owned": resource["pid"] not in previous_cad_pids}]
            flush()
        active, error = sw.get_active_doc()
        if source.exists():
            if error or os.path.normcase(sw._get_doc_path(active)) != os.path.normcase(str(source)):
                call("open_document", identity=False, filepath=str(source))
        else:
            call("create_new_part", identity=False)
            call("save_document", identity=False, filepath=str(source))
        if args.phase in report["completed_phases"]:
            raise RuntimeError("Phase already completed; refusing duplicate features")
        doc = sw.app.ActiveDoc
        planes = standard_plane_aliases([(com_get(f, "Name"), com_get(f, "GetTypeName2"))
                                         for f in sw._walk_features_tx(doc)])
        checkpoint(args.phase + "_start")
        if args.phase == "base":
            a = math.sqrt(22**2 - 8**2)
            sketch("SaddleProfile", "Front", [line("bottom", [-38.5, 0], [38.5, 0]),
                line("right", [38.5, 0], [38.5, 8]), line("right_flange", [38.5, 8], [a, 8]),
                arc("crown", [a, 8], [-a, 8], [0, 22]),
                line("left_flange", [-a, 8], [-38.5, 8]), line("left", [-38.5, 8], [-38.5, 0])])
            call("advanced_extrude", sketch_name="SaddleProfile", depth=50, feature_name="SaddleBlank", unit="mm")
            body = call("list_bodies", unit="mm")["bodies"][0]["name"]
            if body != "BracketBody":
                call("rename_body", old_name=body, new_name="BracketBody")
            sketch("PipeClearance", "Front", [arc("clearance", [-14, 0], [14, 0], [0, 14]),
                                               line("opening", [14, 0], [-14, 0])])
            call("advanced_cut", sketch_name="PipeClearance", end_condition="through_all_both",
                 scope_bodies=["BracketBody"], feature_name="SemiCylindricalSeat", unit="mm")
            state = geometry("base")
            expected_volume = (77*8 + 22**2*math.asin(a/22) - a*8 - math.pi*14**2/2)*50
            check("base_analytic_volume", math.isclose(state["volume_mm3"], expected_volume, rel_tol=.001),
                  {"expected": expected_volume, "actual": state["volume_mm3"]})
        elif args.phase == "details":
            if "base" not in report["completed_phases"]:
                raise RuntimeError("Base phase is required")
            end_sketch()
            call("reference_plane", source=planes["front"], offset=42, feature_name="LugPlane", unit="mm")
            sketch("LugProfile", "LugPlane", [line("root", [-8, 18], [8, 18]),
                line("right", [8, 18], [8, 30]), arc("round_top", [8, 30], [-8, 30], [0, 38]),
                line("left", [-8, 30], [-8, 18])])
            call("advanced_extrude", sketch_name="LugProfile", depth=8, merge=True,
                 feature_name="MountingLug", unit="mm")
            sketch("LugHoleProfile", "Front", [{"id": "lug_hole", "type": "circle", "center": [0, 30], "radius": 4}])
            call("advanced_cut", sketch_name="LugHoleProfile", end_condition="through_all_both",
                 scope_bodies=["BracketBody"], feature_name="LugThroughHole", unit="mm")
            mount = [{"id": f"mount_{i}", "type": "circle", "center": [x, 0, z], "radius": 4}
                     for i, (x, z) in enumerate([(x,z) for x in [-30,30] for z in [12.5,37.5]])]
            sketch("FourMountingHoles", "Top", mount, 4)
            call("advanced_cut", sketch_name="FourMountingHoles", end_condition="through_all_both",
                 scope_bodies=["BracketBody"], feature_name="BaseThroughHoles", unit="mm")
            rays = [{"origin": [x + math.copysign(12, x), 4, z + (12 if z else -12)],
                     "direction": [-math.copysign(1,x), 0, -1 if z else 1], "radius": .1}
                    for x in [-38.5,38.5] for z in [0,50]]
            call("fillet_edges", radius=4, edge_rays=rays, feature_name="FlangeCornerRounds", unit="mm")
            end_sketch()
            call("reference_plane", source=planes["top"], offset=22, feature_name="PocketPlane", unit="mm")
            # Top-plane sketch axes are global +X and -Z. Use local coordinates
            # so upstream contour extents and viewport verification share a frame.
            recess = polygon([[-9,-10],[9,-10],[9,-22],[-9,-22]])
            recess.append({"id": "base_extent_reference", "type": "centerline",
                           "start": [-38.5,-50], "end": [38.5,0]})
            sketch("RecessProfile", "PocketPlane", recess)
            call("advanced_cut", sketch_name="RecessProfile", depth=6, direction_flip=False, auto_flags=True,
                 expected_bbox={"min": [-9,16,10], "max": [9,22,22], "tolerance": .2},
                 scope_bodies=["BracketBody"], feature_name="TopRectangularRecess", unit="mm")
            geometry("details")
        else:
            if "details" not in report["completed_phases"]:
                raise RuntimeError("Details phase is required")
            call("set_body_color", name="BracketBody", rgb=[164,169,173], transparency=0)
            call("save_document")
            call("close_document", save=False)
            call("open_document", identity=False, filepath=str(source))
            report["final_state"] = geometry("final")
            cylinders = []
            for body in sw.app.ActiveDoc.GetBodies2(0, False) or []:
                for face in com_get(body, "GetFaces") or []:
                    surf = typed(com_get(face, "GetSurface"), "ISurface")
                    if surf is not None and surf.IsCylinder():
                        p = list(surf.CylinderParams)
                        cylinders.append({"center_mm": [v*1000 for v in p[:3]], "axis": p[3:6], "radius_mm": p[6]*1000})
            holes = [c for c in cylinders if abs(c["radius_mm"]-4)<.001 and abs(abs(c["axis"][1])-1)<.001 and
                     abs(abs(c["center_mm"][0])-30)<.001 and any(abs(c["center_mm"][2]-z)<.001 for z in [12.5,37.5])]
            lug = [c for c in cylinders if abs(c["radius_mm"]-4)<.001 and abs(abs(c["axis"][2])-1)<.001 and
                   abs(c["center_mm"][0])<.001 and abs(c["center_mm"][1]-30)<.001]
            seat = [c for c in cylinders if abs(c["radius_mm"]-14)<.001 and abs(abs(c["axis"][2])-1)<.001]
            check("native_four_mount_holes_lug_hole_and_seat", len(holes)==4 and len(lug)==1 and len(seat)==1, cylinders)
            call("export_bundle", sldprt_path=str(out/"SaddleBracket.SLDPRT"), step_path=str(out/"SaddleBracket.step"),
                 stl_directory=str(out/"stl"), unit="mm")
            call("take_screenshot", path=str(out/"isometric.png"), view_direction=[-.8,-.6,1],
                 up_direction=[0,1,0], zoom_to_fit=True)
            call("take_screenshot", path=str(out/"front.png"), orientation="front", zoom_to_fit=True)
            report["passed"] = True
        call("save_document")
        report["completed_phases"].append(args.phase)
        report.pop("error", None)
    except Exception as exc:
        report["error"] = repr(exc)
    finally:
        flush()
        print(json.dumps({"phase": args.phase, "completed": report["completed_phases"],
                          "error": report.get("error"), "report": str(report_path)}, ensure_ascii=False), flush=True)
    return 1 if report.get("error") else 0


if __name__ == "__main__":
    raise SystemExit(main())
