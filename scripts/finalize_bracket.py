"""Verify delivered native geometry, clean its presentation, and close owned CAD."""
from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path

from bootstrap import ROOT, load_upstream, session_identity, session_is_owned


def main():
    load_upstream()
    import pythoncom
    pythoncom.CoInitialize()
    from solidworks_mcp.automation import SolidWorksAutomation
    from solidworks_mcp.automation.com_utils import com_get, typed, detect_modal_dialog, resolve_solidworks_constant
    from solidworks_control.verified import read_model_state
    out = ROOT / "artifacts" / "reference-bracket" / sys.argv[1]
    if out.resolve().parent != (ROOT / "artifacts" / "reference-bracket").resolve():
        raise ValueError("Invalid task directory")
    report = json.loads((out/"report.json").read_text("utf-8"))
    source, target = Path(report["source"]), out/"SaddleBracket.SLDPRT"
    owned = {os.path.normcase(str(p)) for p in [source, target]}
    result = {"passed": False, "checks": [], "cleanup": {}}
    sw = SolidWorksAutomation()

    def call(tool, **arguments):
        blocked = sw.ui_preflight(tool, arguments, mutating=True)
        if blocked:
            raise RuntimeError(blocked["message"])
        answer = getattr(sw, tool)(**arguments)
        if not answer.get("success"):
            raise RuntimeError(answer["message"])
        if not sw.ui_postflight(tool, answer, mutating=True).get("success"):
            raise RuntimeError("UI postcondition failed")
        return answer.get("data", {})

    def check(name, passed, actual):
        result["checks"].append({"name": name, "passed": bool(passed), "actual": actual})
        if not passed:
            raise RuntimeError(name)

    try:
        call("connect")
        active, error = sw.get_active_doc()
        if not error and os.path.normcase(sw._get_doc_path(active)) in owned:
            call("save_document")
            call("close_document", save=False)
        manifest = json.loads((out/"manifest.json").read_text("utf-8"))
        native_entry = next(f for f in manifest["files"] if f["kind"] == "sldprt")
        check("owned_native_hash", hashlib.sha256(target.read_bytes()).hexdigest()==native_entry["sha256"], str(target))
        call("open_document", filepath=str(target))
        doc = sw.app.ActiveDoc
        check("delivery_identity", os.path.normcase(sw._get_doc_path(doc))==os.path.normcase(str(target)), sw._get_doc_path(doc))
        state = read_model_state(sw, doc)
        check("delivered_geometry", state["body_count"]==1 and not state["rebuild_errors"] and
              all(abs(a-b)<.01 for a,b in zip(state["bbox_mm"],[77,38,50])) and
              abs(state["volume_mm3"]-report["final_state"]["volume_mm3"])<.01, state)
        pocket = []
        for body in doc.GetBodies2(0, False) or []:
            for face in com_get(body,"GetFaces") or []:
                surface = typed(com_get(face,"GetSurface"),"ISurface")
                if surface.IsPlane():
                    params = list(surface.PlaneParams)
                    if abs(abs(params[1])-1)<1e-8 and abs(params[4]*1000-16)<.001:
                        area = com_get(face,"GetArea")*1e6
                        pocket.append({"normal": params[:3], "height_mm":params[4]*1000,"area_mm2":area})
        check("pocket_floor_plane_and_area", len(pocket)==1 and abs(pocket[0]["area_mm2"]-216)<.01, pocket)
        # Documented local display preference; leaves all geometry and the tree editable.
        hide = resolve_solidworks_constant("swViewDisplayHideAllTypes")
        native_doc = typed(doc,"IModelDoc2")
        check("clean_view", native_doc.SetUserPreferenceToggle(hide,True) and native_doc.GetUserPreferenceToggle(hide), True)
        doc.ClearSelection2(True)
        call("set_view_orientation", view_direction=[-.8,-.6,1], up_direction=[0,1,0], zoom_to_fit=True)
        call("save_document")
        call("take_screenshot", path=str(out/"isometric.png"), view_direction=[-.8,-.6,1],up_direction=[0,1,0],zoom_to_fit=True)
        call("take_screenshot", path=str(out/"front.png"),orientation="front",zoom_to_fit=True)
        call("set_view_orientation", view_direction=[-.8,-.6,1],up_direction=[0,1,0],zoom_to_fit=True)
        call("save_document")
        call("close_document", save=False)
        call("open_document", filepath=str(target))
        state2 = read_model_state(sw,sw.app.ActiveDoc)
        check("saved_clean_native_reopened", not state2["rebuild_errors"] and
              abs(state2["volume_mm3"]-state["volume_mm3"])<.01, state2)
        call("close_document", save=False)
        native_entry["sha256"] = hashlib.sha256(target.read_bytes()).hexdigest()
        native_entry["size_bytes"] = target.stat().st_size
        native_entry["inspection"]["size_bytes"] = target.stat().st_size
        (out/"manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2),"utf-8")
        result["passed"] = True
    except Exception as exc:
        result["error"] = repr(exc)
    finally:
        if not detect_modal_dialog().get("modal"):
            doc,error = sw.get_active_doc()
            if not error and os.path.normcase(sw._get_doc_path(doc)) in owned:
                call("save_document")
                call("close_document",save=False)
            count = int(com_get(sw.app,"GetDocumentCount"))
            result["cleanup"]["remaining_documents"] = count
            # Ownership comes from this run's report, never another task's output.
            actual = session_identity(sw.app)
            ownership = session_is_owned(report.get("resources", []), actual)
            result["cleanup"].update({**actual,"task_owned":ownership})
            if count==0 and ownership:
                sw.app.ExitApp()
                result["cleanup"]["exit_requested"] = True
        (out/"handoff-verified.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),"utf-8")
        print(json.dumps(result,ensure_ascii=False,default=str))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
