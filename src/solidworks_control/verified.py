from __future__ import annotations

import math
import os
import threading
import uuid
from dataclasses import dataclass
from pathlib import Path

from solidworks_mcp.automation.com_utils import com_get, typed, resolve_solidworks_constant


@dataclass(frozen=True)
class TolerancePolicy:
    length_abs_mm: float = 0.01
    volume_relative: float = 0.001

    def length(self, actual: float, expected: float) -> bool:
        return math.isfinite(actual) and math.isfinite(expected) and math.isclose(
            actual, expected, abs_tol=self.length_abs_mm, rel_tol=0)


def read_model_state(sw, doc) -> dict:
    """Strict readback; unknown COM state is a failure rather than a default."""
    listing = sw.list_bodies(unit="mm")
    volumes = sw.body_volume(unit="mm")
    if not listing.get("success") or not volumes.get("success"):
        raise RuntimeError("Cannot read body geometry")
    bodies = listing["data"]["bodies"]
    if not bodies or any(not b.get("bbox") or not b.get("face_count") for b in bodies):
        raise RuntimeError("Expected readable solid-body geometry")
    volume = sum(float(b["volume"]) for b in volumes["data"]["bodies"])
    if not math.isfinite(volume) or volume <= 0:
        raise RuntimeError("Model volume is invalid")
    exact_boxes = []
    for body in doc.GetBodies2(0, False) or []:
        native_body = typed(body, "IBody2")
        if native_body is None:
            raise RuntimeError("Typed body extent readback is unavailable")
        minimum, maximum = [], []
        for axis in range(3):
            for sign, destination in ((-1, minimum), (1, maximum)):
                direction = [0, 0, 0]
                direction[axis] = sign
                measured = native_body.GetExtremePoint(*direction)
                if not measured[0]:
                    raise RuntimeError("Native body extreme-point measurement failed")
                destination.append(sw.units.from_meters(float(measured[axis + 1]), "mm"))
        exact_boxes.append((minimum, maximum))
    if len(exact_boxes) != len(bodies):
        raise RuntimeError("Body set changed during measurement")
    bbox_min = [min(box[0][i] for box in exact_boxes) for i in range(3)]
    bbox_max = [max(box[1][i] for box in exact_boxes) for i in range(3)]
    if not all(math.isfinite(v) for v in bbox_min + bbox_max):
        raise RuntimeError("Model bounding box is invalid")
    features, errors, warnings = [], [], []
    for feature in sw._walk_features_tx(doc):
        name = str(com_get(feature, "Name"))
        native = typed(feature, "IFeature")
        if native is None:
            raise RuntimeError("Typed feature error readback is unavailable")
        code, is_warning = native.GetErrorCode2()
        features.append(name)
        if code:
            (warnings if is_warning else errors).append({"feature": name, "code": code})
    return {"path": sw._get_doc_path(doc), "document_type": int(com_get(doc, "GetType")),
            "configuration": str(com_get(doc.ConfigurationManager.ActiveConfiguration, "Name")),
            "body_count": len(bodies), "bbox_min_mm": bbox_min, "bbox_max_mm": bbox_max,
            "bbox_mm": [bbox_max[i] - bbox_min[i] for i in range(3)],
            "volume_mm3": volume, "features": features, "rebuild_errors": errors,
            "rebuild_warnings": warnings, "unit": "mm", "bbox_source": "IBody2.GetExtremePoint"}


class VerifiedDimension:
    """One linear dimension operation, with bounded recovery and no source overwrite."""

    def __init__(self, sw, checkpoint_root: Path, tolerance=TolerancePolicy()):
        self.sw = sw
        self.checkpoint_root = checkpoint_root
        self.tolerance = tolerance
        self.owner = threading.get_ident()

    def set_dimension(self, dimension: str, value_mm: float, expected_document: str,
                      expected_bbox_mm: list[float] | None = None) -> dict:
        result = {"success": False, "changed": False, "tool": "set_dimension", "target": dimension,
                  "result": {}, "execution": None, "rebuild": None,
                  "verification": {"passed": False, "checks": []}, "warnings": [],
                  "artifacts": [], "recovery": None}
        attempted = False
        old_m = None
        before = None
        doc = None
        native = None
        try:
            if threading.get_ident() != self.owner:
                raise RuntimeError("COM operation must run on its STA owner thread")
            if not math.isfinite(value_mm) or value_mm <= 0:
                raise ValueError("value_mm must be finite and positive")
            if not Path(expected_document).is_absolute():
                raise ValueError("expected_document must be an absolute saved part path")
            if expected_bbox_mm is not None and (len(expected_bbox_mm) != 3 or
                    any(not math.isfinite(v) or v <= 0 for v in expected_bbox_mm)):
                raise ValueError("expected_bbox_mm must contain three positive finite lengths")
            preflight = self.sw.ui_preflight("set_dimension", {}, mutating=True)
            if preflight:
                raise RuntimeError(preflight["message"])
            doc, error = self.sw.get_active_doc()
            if error:
                raise RuntimeError(error["message"])
            actual_path = self.sw._get_doc_path(doc)
            if not actual_path or os.path.normcase(os.path.abspath(actual_path)) != os.path.normcase(expected_document):
                raise ValueError("Active document identity differs from expected_document")
            if int(com_get(doc, "GetType")) != 1:
                raise ValueError("Verified linear dimension edits currently support saved parts")
            parameter = com_get(doc, "Parameter", dimension)
            if parameter is None:
                raise ValueError("Dimension was not found; supply its full name")
            native = typed(parameter, "IDimension")
            if native is None or int(native.GetType()) != resolve_solidworks_constant("swDimensionParamTypeDoubleLinear"):
                raise ValueError("Dimension must be a linear double parameter")
            if int(com_get(parameter, "DrivenState")) != resolve_solidworks_constant("swDimensionDriving"):
                raise ValueError("Dimension must be driving")
            old_m = float(com_get(parameter, "SystemValue"))
            old_mm = self.sw.units.from_meters(old_m, "mm")
            before = read_model_state(self.sw, doc)
            if before["rebuild_errors"]:
                raise RuntimeError("Model already has rebuild errors")
            result["result"]["before"] = {**before, "dimension_mm": old_mm}
            value_m = self.sw.units.to_meters(value_mm, "mm")
            if not self.tolerance.length(old_mm, value_mm):
                checkpoint = self.sw._create_checkpoint(doc, "set_dimension",
                    {"path": str(self.checkpoint_root / uuid.uuid4().hex / "before.SLDPRT")},
                    self.sw._transaction_snapshot(doc), {"dimension": dimension, "before_mm": old_mm})
                if not checkpoint.get("success"):
                    raise RuntimeError("Physical checkpoint could not be saved")
                result["artifacts"] = [checkpoint["path"], checkpoint["manifest"]]
                attempted = True
                code = native.SetSystemValue3(value_m, resolve_solidworks_constant("swThisConfiguration"), None)
                result["execution"] = {"setter_status": code}
                if code != resolve_solidworks_constant("swSetValue_Successful"):
                    raise RuntimeError(f"Dimension setter rejected the edit: {code}")
            rebuilt = bool(com_get(doc, "EditRebuild3"))
            after = read_model_state(self.sw, doc)
            actual_mm = self.sw.units.from_meters(float(com_get(com_get(doc, "Parameter", dimension), "SystemValue")), "mm")
            result["result"]["after"] = {**after, "dimension_mm": actual_mm}
            result["rebuild"] = {"passed": rebuilt and not after["rebuild_errors"], "errors": after["rebuild_errors"]}
            checks = [{"name": "dimension_readback", "passed": self.tolerance.length(actual_mm, value_mm)},
                      {"name": "rebuild", "passed": result["rebuild"]["passed"]},
                      {"name": "body_count", "passed": before["body_count"] == after["body_count"]},
                      {"name": "feature_tree", "passed": before["features"] == after["features"]},
                      {"name": "document_and_configuration", "passed": before["path"] == after["path"] and
                       before["configuration"] == after["configuration"]}]
            if expected_bbox_mm is not None:
                checks.append({"name": "expected_bbox_mm", "passed": all(self.tolerance.length(a, b)
                               for a, b in zip(after["bbox_mm"], expected_bbox_mm))})
            result["verification"] = {"passed": all(c["passed"] for c in checks), "checks": checks}
            if not result["verification"]["passed"]:
                raise RuntimeError("Dimension edit failed a postcondition")
            postflight = self.sw.ui_postflight("set_dimension", {"success": True}, mutating=True)
            if not postflight.get("success"):
                raise RuntimeError(postflight["message"])
            result.update(success=True, changed=attempted, warnings=after["rebuild_warnings"])
        except Exception as exc:
            result["error"] = {"type": type(exc).__name__, "message": str(exc), "recoverable": attempted}
            result["verification"]["passed"] = False
            if attempted:
                recovery = {"checkpoint_available": True, "parameter_restored": False,
                            "checkpoint_restored": False, "human_action_required": False}
                try:
                    blocked = self.sw.ui_preflight("dimension_rollback", {}, mutating=True)
                    if blocked:
                        raise RuntimeError(blocked["message"])
                    parameter = typed(com_get(doc, "Parameter", dimension), "IDimension")
                    code = parameter.SetSystemValue3(old_m, resolve_solidworks_constant("swThisConfiguration"), None)
                    rebuilt = bool(com_get(doc, "EditRebuild3"))
                    restored = read_model_state(self.sw, doc)
                    actual_m = float(com_get(com_get(doc, "Parameter", dimension), "SystemValue"))
                    same = (code == 0 and rebuilt and not restored["rebuild_errors"] and
                            restored["body_count"] == before["body_count"] and
                            restored["features"] == before["features"] and
                            restored["path"] == before["path"] and
                            restored["configuration"] == before["configuration"] and
                            self.tolerance.length(self.sw.units.from_meters(actual_m - old_m, "mm"), 0) and
                            all(self.tolerance.length(a, b) for a, b in zip(restored["bbox_min_mm"] + restored["bbox_max_mm"],
                                                                                   before["bbox_min_mm"] + before["bbox_max_mm"])) and
                            math.isclose(restored["volume_mm3"], before["volume_mm3"], rel_tol=self.tolerance.volume_relative))
                    recovery.update(parameter_restored=same, human_action_required=not same,
                                    readback=restored, dimension_mm=self.sw.units.from_meters(actual_m, "mm"))
                    result["changed"] = not same
                except Exception as rollback_error:
                    recovery.update(error=str(rollback_error), human_action_required=True)
                    result["changed"] = True
                result["recovery"] = recovery
        return result
