"""Narrow compatibility for the nonmodal SOLIDWORKS startup welcome pane."""
from __future__ import annotations

import sys
from functools import wraps


def normalize_modal_state(state: dict) -> dict:
    if not state.get("main_window_enabled"):
        return state
    main = state.get("main_window_hwnd")
    details = state.get("window_details", [])
    welcome = [item for item in details
               if item.get("class") == "swWelcomeScreen" and item.get("enabled")
               and main in item.get("owner_chain", [])]
    if not welcome:
        return state
    state = dict(state)
    remaining = [item for item in details if item not in welcome]
    state["nonblocking_windows"] = welcome
    state["window_details"] = remaining
    state["dialogs"] = [item["title"] for item in remaining]
    state["modal"] = bool(remaining)
    state["state"] = ("UI_READY" if not remaining else
                      "UI_BLOCKED_UNKNOWN_DIALOG" if any(item.get("classification") == "unknown"
                                                         for item in remaining) else
                      "UI_BLOCKED_KNOWN_DIALOG")
    return state


def install_welcome_compat() -> None:
    from solidworks_mcp.automation import com_utils
    detector = com_utils.detect_modal_dialog
    if getattr(detector, "_welcome_compat", False):
        return

    def detect_modal_dialog(*args, **kwargs):
        return normalize_modal_state(detector(*args, **kwargs))

    detect_modal_dialog._welcome_compat = True
    # Preserve imported detector aliases in upstream mixins without source edits.
    for name, module in tuple(sys.modules.items()):
        if name.startswith("solidworks_mcp") and module is not None:
            if getattr(module, "detect_modal_dialog", None) is detector:
                module.detect_modal_dialog = detect_modal_dialog


def standard_plane_aliases(features: list[tuple[str, str]]) -> dict[str, str]:
    names = [name for name, kind in features if kind == "RefPlane"][:3]
    if len(names) != 3:
        raise RuntimeError("Cannot uniquely resolve the three standard reference planes")
    return dict(zip(("front", "top", "right"), names))


def install_plane_compat() -> None:
    from solidworks_mcp.automation.sketches import SketchOperations
    original = SketchOperations.create_sketch
    if getattr(original, "_plane_compat", False):
        return

    def create_sketch(self, plane="Front"):
        from solidworks_mcp.automation.com_utils import com_get
        from solidworks_mcp.constants import SwPlanes
        alias = plane.lower()
        doc, error = self.get_active_doc()
        if error:
            return error
        if alias not in {"front", "top", "right"}:
            feature = self._find_feature(doc, plane)
            if feature is None or com_get(feature, "GetTypeName2") != "RefPlane":
                return self._error("INVALID_PLAN", "Plane must be a standard alias or an existing named reference plane")
            # Retain the original selector, sketch creation and orientation verification.
            # Scoped remapping is restored before another operation on the STA owner.
            previous_front = SwPlanes.FRONT
            actual = str(com_get(feature, "Name"))
            try:
                SwPlanes.FRONT = actual
                result = original(self, "Front")
            finally:
                SwPlanes.FRONT = previous_front
            result.setdefault("data", {})["plane_resolution"] = {
                "logical": plane, "actual": actual, "method": "validated_named_refplane"}
            return result
        features = []
        feature = com_get(doc, "FirstFeature", default=None)
        for _ in range(512):
            if feature is None:
                break
            features.append((str(com_get(feature, "Name")), str(com_get(feature, "GetTypeName2"))))
            if sum(kind == "RefPlane" for _, kind in features) == 3:
                break
            feature = com_get(feature, "GetNextFeature", default=None)
        try:
            aliases = standard_plane_aliases(features)
        except RuntimeError as exc:
            return self._error("CAPABILITY_UNAVAILABLE", str(exc))
        # Standard reference planes retain their tree order across UI languages.
        for logical, name in aliases.items():
            setattr(SwPlanes, logical.upper(), name)
        result = original(self, plane)
        result.setdefault("data", {})["plane_resolution"] = {
            "logical": alias, "actual": aliases[alias], "method": "standard_refplane_tree_order"}
        return result

    create_sketch._plane_compat = True
    SketchOperations.create_sketch = create_sketch


def install_origin_compat() -> None:
    from solidworks_mcp.automation.parametric import ParametricSketchOperations
    original = ParametricSketchOperations._select_reference
    if getattr(original, "_origin_compat", False):
        return

    def select_reference(self, doc, records, reference, append=False):
        if reference in {"origin", "sketch_origin"}:
            from solidworks_mcp.automation.com_utils import select_by_id2
            # The origin coordinate is invariant across localized feature names.
            return select_by_id2(doc, "", "EXTSKETCHPOINT", append=append)
        return original(self, doc, records, reference, append)

    select_reference._origin_compat = True
    ParametricSketchOperations._select_reference = select_reference


def install_sketch_rebuild_compat() -> None:
    from solidworks_mcp.automation.parametric import ParametricSketchOperations
    from solidworks_mcp.automation.view import ViewOperations
    create_original = ParametricSketchOperations.create_parametric_sketch
    orient_original = ViewOperations._auto_normal_to
    if getattr(create_original, "_rebuild_compat", False):
        return

    @wraps(create_original)
    def create_parametric_sketch(self, *args, **kwargs):
        name = kwargs.get("name") or (args[0] if args else None)
        previous = getattr(self, "_creation_scope", None)
        scope = {"name": name, "reactivated": False}
        self._creation_scope = scope
        try:
            result = create_original(self, *args, **kwargs)
            result.setdefault("data", {})["reactivated_after_rebuild"] = scope["reactivated"]
            return result
        finally:
            self._creation_scope = previous

    def auto_normal_to(self, doc, zoom_to_fit=True):
        from solidworks_mcp.automation.com_utils import com_get
        scope = getattr(self, "_creation_scope", None)
        if scope and not scope["reactivated"] and doc.SketchManager.ActiveSketch is None:
            feature = self._find_sketch_feature(doc, scope["name"])
            if feature is not None and com_get(feature, "GetTypeName2") == "ProfileFeature":
                scope["reactivated"] = True
                if not self._activate_sketch_feature(doc, feature):
                    return self._error("CAPABILITY_UNAVAILABLE", "Cannot reactivate the requested sketch after rebuild")
        return orient_original(self, doc, zoom_to_fit)

    create_parametric_sketch._rebuild_compat = True
    ParametricSketchOperations.create_parametric_sketch = create_parametric_sketch
    ViewOperations._auto_normal_to = auto_normal_to
