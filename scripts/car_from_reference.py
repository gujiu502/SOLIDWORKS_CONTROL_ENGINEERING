"""Native, editable exterior model of the upper car in the user's dimensioned image.

Reuses pinned SolidworksMCP sketches/features, checkpoints, appearances and exports.
Loft is a narrow documented IFeatureManager call; all geometry stays in SOLIDWORKS.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import time
import uuid
from pathlib import Path

from bootstrap import ROOT, ensure_shortcut_session, load_upstream

SPEC = {"length_mm": 4635, "body_width_mm": 1854, "height_mm": 1380,
        "wheelbase_mm": 2751, "front_overhang_mm": 860, "rear_overhang_mm": 1024,
        "front_track_mm": 1594, "rear_track_mm": 1581, "mirror_width_mm": 1981,
        "estimated_tyre_radius_mm": 345, "estimated_tyre_width_mm": 225,
        "reference": "D:/下载/5ad079be0390d.jpg"}
PAINT = [174, 185, 198]
GLASS = [28, 46, 60]
RUBBER = [18, 20, 23]
METAL = [186, 194, 203]


def line(identifier, a, b):
    return {"id": identifier, "type": "line", "start": a, "end": b}


def bezier(identifier, points):
    return {"id": identifier, "type": "b_spline", "control_points": points,
            "knots": [0, 0, 0, 0, 1, 1, 1, 1], "order": 4}


def polygon(points, prefix="p"):
    return [line(f"{prefix}{i}", p, points[(i + 1) % len(points)]) for i, p in enumerate(points)]


def body_section(w, bottom, shoulder, crown):
    mid = (bottom + shoulder) / 2
    right = [bezier("top_right", [[0, crown], [.48*w, crown], [.90*w, shoulder+45], [.96*w, shoulder]]),
             bezier("upper_right", [[.96*w, shoulder], [w, shoulder-45], [w, mid+90], [w, mid]]),
             bezier("lower_right", [[w, mid], [w, bottom+95], [.96*w, bottom], [.83*w, bottom]])]
    mirrored = []
    for entity in reversed(right):
        mirrored.append(bezier(entity["id"].replace("right", "left"),
                               [[-p[0], p[1]] for p in reversed(entity["control_points"])]))
    return right + [line("underbody", [.83*w, bottom], [-.83*w, bottom])] + mirrored


def cabin_section(bottom_width, roof_width, bottom, crown):
    edge = max(bottom + 4, crown - 40)
    return [bezier("roof_r", [[0, crown], [.45*roof_width, crown], [.90*roof_width, edge+20], [roof_width, edge]]),
            line("window_r", [roof_width, edge], [bottom_width, bottom]),
            line("floor", [bottom_width, bottom], [-bottom_width, bottom]),
            line("window_l", [-bottom_width, bottom], [-roof_width, edge]),
            bezier("roof_l", [[-roof_width, edge], [-.90*roof_width, edge+20], [-.45*roof_width, crown], [0, crown]])]


def roof_section(w, crown, thickness=18):
    upper = [[-w, crown-40], [-.65*w, crown], [.65*w, crown], [w, crown-40]]
    lower = [[p[0], p[1]-thickness] for p in reversed(upper)]
    return [bezier("roof_upper", upper), line("right_edge", upper[-1], lower[0]),
            bezier("roof_inner", lower), line("left_edge", lower[-1], upper[0])]


def cad_processes():
    import win32api
    import win32process
    from solidworks_mcp.automation.com_utils import _exe_name_for_pid
    result = []
    for pid in win32process.EnumProcesses():
        if _exe_name_for_pid(pid) != "sldworks.exe":
            continue
        handle = win32api.OpenProcess(0x1000, False, pid)
        try:
            started = win32process.GetProcessTimes(handle)["CreationTime"].timestamp()
        finally:
            handle.Close()
        result.append({"pid": pid, "started_epoch": started})
    return result


class Builder:
    def __init__(self, run_id=None):
        load_upstream()
        self.previous_pids = {p["pid"] for p in cad_processes()}
        ensure_shortcut_session()
        from solidworks_mcp.automation import SolidWorksAutomation
        from solidworks_mcp.automation.com_utils import com_get, typed, select_by_id2, detect_modal_dialog
        self.get, self.typed, self.select, self.detect = com_get, typed, select_by_id2, detect_modal_dialog
        self.sw = SolidWorksAutomation()
        self.run_id = run_id or uuid.uuid4().hex
        self.out = ROOT / "artifacts" / "reference-sedan" / self.run_id
        self.out.mkdir(parents=True, exist_ok=True)
        self.source = self.out / f"ReferenceSedan_{self.run_id}.SLDPRT"
        self.report_path = self.out / "report.json"
        self.report = json.loads(self.report_path.read_text("utf-8")) if self.report_path.exists() else {
            "passed": False, "run_id": self.run_id, "spec": SPEC, "source": str(self.source),
            "assumptions": "Exterior approximation from the upper orthographic car only; unmarked sections, tyres and trim are estimated.",
            "steps": [], "checks": [], "completed_phases": [], "planes": {}, "bodies": {}}
        current = cad_processes()
        if not self.report.get("resources"):
            self.report["resources"] = [{**p, "exe": "D:/solid/SOLIDWORKS/SLDWORKS.exe",
                "task_owned": p["pid"] not in self.previous_pids} for p in current]
        self.flush()
        deadline = time.monotonic() + 30
        while self.detect().get("modal") and time.monotonic() < deadline:
            time.sleep(1)
        if self.detect().get("modal"):
            self.report["ui_blocked"] = self.detect()
            self.flush()
            raise RuntimeError("Unknown startup dialog requires human inspection; no CAD action issued")
        self.call("connect", identity=False)
        if self.source.exists():
            active, error = self.sw.get_active_doc()
            if error or self.sw._get_doc_path(active).lower() != str(self.source).lower():
                self.call("open_document", filepath=str(self.source), identity=False)
        else:
            self.call("create_new_part", identity=False)
            self.call("save_document", filepath=str(self.source), identity=False)
        self.doc = self.sw.app.ActiveDoc
        from runtime_compat import standard_plane_aliases
        features = [(self.get(f, "Name"), self.get(f, "GetTypeName2")) for f in self.sw._walk_features_tx(self.doc)]
        self.default_planes = standard_plane_aliases(features)
        print(f"RUN_ID={self.run_id}", flush=True)
        self.flush()

    def flush(self):
        self.report_path.write_text(json.dumps(self.report, ensure_ascii=False, indent=2, default=str), "utf-8")

    def assert_identity(self):
        active, error = self.sw.get_active_doc()
        if error or os.path.normcase(self.sw._get_doc_path(active)) != os.path.normcase(str(self.source)):
            raise RuntimeError("Active document identity changed")
        self.doc = active

    def call(self, tool, identity=True, **args):
        if identity:
            self.assert_identity()
        blocked = self.sw.ui_preflight(tool, args, mutating=True)
        if blocked:
            self.report["ui_blocked"] = blocked
            self.flush()
            raise RuntimeError(blocked["message"])
        result = getattr(self.sw, tool)(**args)
        self.report["steps"].append({"tool": tool, "args": args, "result": result})
        if not result.get("success"):
            self.flush()
            raise RuntimeError(f"{tool}: {result.get('message')}")
        if not self.sw.ui_postflight(tool, result, mutating=True).get("success"):
            raise RuntimeError(f"UI changed during {tool}")
        return result.get("data", {})

    def check(self, name, passed, actual):
        self.report["checks"].append({"name": name, "passed": bool(passed), "actual": actual})
        self.flush()
        if not passed:
            raise RuntimeError(f"Verification failed: {name}")

    def checkpoint(self, stage):
        self.assert_identity()
        checkpoint = self.sw._create_checkpoint(self.doc, stage,
            {"path": str(self.out / "checkpoints" / f"{stage}_{uuid.uuid4().hex[:8]}.SLDPRT")},
            self.sw._transaction_snapshot(self.doc))
        self.check(f"checkpoint_{stage}", checkpoint.get("success"), checkpoint)

    def plane(self, kind, offset):
        self.end_sketch()
        if abs(offset) < 1e-9:
            return kind
        key = f"{kind}_{offset:g}"
        if key not in self.report["planes"]:
            name = "Plane_" + key.replace("-", "minus_").replace(".", "_")
            made = self.call("reference_plane", source=self.default_planes[kind.lower()],
                             offset=abs(offset), reverse=offset < 0, feature_name=name, unit="mm")
            self.report["planes"][key] = made["feature_name"]
        return self.report["planes"][key]

    def sketch(self, name, plane, entities, dimensions=None):
        self.end_sketch()
        existing = self.sw._find_sketch_feature(self.doc, name)
        if existing is not None:
            saved = any(step["tool"] == "create_parametric_sketch" and step["args"].get("name") == name
                        and step["result"].get("success") for step in self.report["steps"])
            sketch = self.get(existing, "GetSpecificFeature2")
            segments = self.get(sketch, "GetSketchSegments") or []
            if not saved or len(segments) != len(entities):
                raise RuntimeError(f"Cannot safely resume existing profile {name}")
            return name
        result = self.call("create_parametric_sketch", name=name, plane=plane, entities=entities,
            dimensions=dimensions or [], unit="mm", validation={"require_closed": True})
        sketch = self.doc.SketchManager.ActiveSketch
        from solidworks_mcp.automation.com_utils import transform_point
        inverse = self.get(self.get(sketch, "ModelToSketchTransform"), "Inverse")
        origin = transform_point(list(self.get(inverse, "ArrayData")), [0, 0, 0])
        self.report.setdefault("profile_origins_mm", {})[name] = [v*1000 for v in origin]
        self.end_sketch()
        return result["sketch_name"]

    def end_sketch(self):
        self.assert_identity()
        if self.doc.SketchManager.ActiveSketch is not None:
            self.doc.SketchManager.InsertSketch(True)
            if self.doc.SketchManager.ActiveSketch is not None:
                raise RuntimeError("Cannot exit this task's sketch editing state")
        self.doc.ClearSelection2(True)

    def paint_feature(self, feature_name, prefix, rgb):
        feature = self.sw._find_feature(self.doc, feature_name)
        bodies = {}
        for face in self.get(feature, "GetFaces") or []:
            body = self.get(face, "GetBody")
            bodies[str(self.get(body, "Name"))] = body
        if not bodies:
            raise RuntimeError(f"Cannot independently identify bodies of {feature_name}")
        names = []
        for index, old in enumerate(bodies):
            wanted = prefix if len(bodies) == 1 else f"{prefix}_{index+1}"
            self.call("rename_body", old_name=old, new_name=wanted)
            self.call("set_body_color", name=wanted, rgb=rgb, transparency=0)
            names.append(wanted)
        self.report["bodies"][prefix] = names
        return names

    def loft(self, name, profiles, prefix, color, merge=False):
        self.assert_identity()
        if self.detect().get("modal"):
            raise RuntimeError("UI blocked before native loft")
        before = len(self.sw._get_solid_bodies(self.doc))
        self.doc.ClearSelection2(True)
        for i, profile in enumerate(profiles):
            if not self.select(self.doc, profile, "SKETCH", append=i > 0, mark=1):
                raise RuntimeError(f"Cannot select loft profile {profile}")
        feature = self.sw._typed_fm(self.doc).InsertProtrusionBlend2(
            False, True, False, 1.0, 0, 0, 1.0, 1.0, True, True,
            False, 0.0, 0.0, 0, merge, True, True, 0)
        result = self.sw._verify_and_finish(self.doc, feature, "reference_loft", before,
                                            feature_name=name)
        self.report["steps"].append({"tool": "IFeatureManager.InsertProtrusionBlend2",
            "args": {"profiles": profiles, "merge": merge}, "result": result})
        if not result.get("success"):
            self.flush()
            raise RuntimeError(result)
        self.paint_feature(result["data"]["feature_name"], prefix, color)
        self.doc.ClearSelection2(True)
        self.check(name, len(self.sw._get_solid_bodies(self.doc)) == before + 1,
                   {"body_count": len(self.sw._get_solid_bodies(self.doc))})
        print(f"Created {name}", flush=True)

    def base(self):
        self.checkpoint("body_start")
        stations = [(0,820,190,745,815), (180,875,175,785,845), (450,913,155,850,890),
                    (860,927,150,900,945), (1350,927,145,885,920), (1950,927,145,900,945),
                    (2700,927,150,910,955), (3200,927,155,920,975), (3611,927,160,910,972),
                    (4110,910,175,865,970), (4450,870,200,810,900), (4635,815,235,735,815)]
        profiles = [self.sketch(f"BodyStation_{i:02}", self.plane("Right", x), body_section(w,b,s,c))
                    for i,(x,w,b,s,c) in enumerate(stations)]
        self.loft("BodyEnvelope", profiles, "CarBody", PAINT)
        self.checkpoint("cabin_start")
        cabins = [(1420,820,720,895,914), (1760,848,706,910,1100),
                  (2110,836,712,920,1335), (2420,820,720,930,1380),
                  (2760,816,720,938,1380), (3160,822,710,942,1350),
                  (3440,827,704,948,1250), (3700,821,715,957,1060), (3970,740,720,960,975)]
        profiles = [self.sketch(f"CabinStation_{i:02}",self.plane("Right",x),cabin_section(wb,wr,b,c))
                    for i,(x,wb,wr,b,c) in enumerate(cabins)]
        self.loft("GlazedCanopy", profiles, "Glazing", GLASS)
        roofs = [(2170,709,1350),(2410,720,1380),(2760,720,1380),(3100,712,1360),(3310,703,1310)]
        profiles = [self.sketch(f"RoofStation_{i:02}",self.plane("Right",x),roof_section(w,c))
                    for i,(x,w,c) in enumerate(roofs)]
        self.loft("RoofPanel", profiles, "RoofPaint", PAINT)
        self.call("save_document")
        from solidworks_control.verified import read_model_state
        state = read_model_state(self.sw,self.doc)
        self.check("base_rebuild", not state["rebuild_errors"] and state["body_count"] == 3, state)
        self.report["completed_phases"].append("base")
        self.flush()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--phase", choices=["base"], default="base")
    parser.add_argument("--run-id")
    args = parser.parse_args()
    builder = None
    try:
        builder = Builder(args.run_id)
        getattr(builder,args.phase)()
        print(json.dumps({"phase":args.phase,"success":True,"run_id":builder.run_id,
                          "path":str(builder.source)},ensure_ascii=False),flush=True)
    except Exception as exc:
        if builder:
            builder.report["last_error"] = {"phase":args.phase,"error":repr(exc)}
            if not builder.detect().get("modal"):
                try:
                    builder.call("save_document")
                except Exception as save_error:
                    builder.report["save_error"] = repr(save_error)
            builder.flush()
        raise


if __name__ == "__main__":
    main()
