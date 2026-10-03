import sys
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from runtime_compat import normalize_modal_state, standard_plane_aliases, install_plane_compat


class NamedPlaneCompatTests(unittest.TestCase):
    def exercise(self, feature_type="RefPlane", fail=False):
        from bootstrap import load_upstream
        load_upstream()
        from solidworks_mcp.automation.sketches import SketchOperations
        from solidworks_mcp.constants import SwPlanes
        feature = SimpleNamespace(GetTypeName2=lambda: feature_type, Name="OffsetPlane42")
        sw = Mock()
        sw.get_active_doc.return_value = (Mock(), None)
        sw._find_feature.return_value = feature
        sw._error.side_effect = lambda code, message: {"success": False, "message": message}
        seen = []

        def original(instance, plane):
            seen.append((plane, SwPlanes.FRONT))
            if fail:
                raise RuntimeError("native selection failed")
            return {"success": True, "data": {}}

        previous = SwPlanes.FRONT
        with patch.object(SketchOperations, "create_sketch", original):
            install_plane_compat()
            if fail:
                with self.assertRaisesRegex(RuntimeError, "native selection failed"):
                    SketchOperations.create_sketch(sw, "OffsetPlane42")
                result = None
            else:
                result = SketchOperations.create_sketch(sw, "OffsetPlane42")
            self.assertEqual(SwPlanes.FRONT, previous)
        return result, seen

    def test_named_plane_resolves_native_selector_and_restores_global_alias(self):
        result, seen = self.exercise()
        self.assertEqual(seen, [("Front", "OffsetPlane42")])
        self.assertEqual(result["data"]["plane_resolution"]["method"], "validated_named_refplane")

    def test_non_plane_feature_is_rejected_without_native_mutation(self):
        result, seen = self.exercise(feature_type="Boss")
        self.assertFalse(result["success"])
        self.assertEqual(seen, [])

    def test_failed_native_selection_restores_alias(self):
        self.exercise(fail=True)


class ModalCompatTests(unittest.TestCase):
    def state(self, enabled=True, extra=None):
        welcome = {"title": "welcome", "class": "swWelcomeScreen", "enabled": True,
                   "owner_chain": [101], "classification": "unknown"}
        return {"main_window_enabled": enabled, "main_window_hwnd": 101,
                "window_details": [welcome] + ([extra] if extra else []), "modal": True}

    def test_enabled_main_and_exact_welcome_is_nonmodal(self):
        state = self.state()
        adapted = normalize_modal_state(state)
        self.assertFalse(adapted["modal"])
        self.assertTrue(state["modal"])
        self.assertEqual(len(adapted["nonblocking_windows"]), 1)

    def test_disabled_main_is_still_blocked(self):
        self.assertTrue(normalize_modal_state(self.state(False))["modal"])

    def test_unrecognized_dialog_is_still_blocked(self):
        unknown = {"title": "warning", "class": "#32770", "enabled": True,
                   "owner_chain": [101], "classification": "unknown"}
        adapted = normalize_modal_state(self.state(extra=unknown))
        self.assertTrue(adapted["modal"])
        self.assertEqual(adapted["window_details"], [unknown])

    def test_unowned_welcome_is_not_filtered(self):
        state = self.state()
        state["window_details"][0]["owner_chain"] = [999]
        self.assertTrue(normalize_modal_state(state)["modal"])

    def test_localized_planes_use_feature_type_and_order(self):
        aliases = standard_plane_aliases([("材料", "MaterialFolder"),
            ("前基準面", "RefPlane"), ("上基準面", "RefPlane"),
            ("右基準面", "RefPlane"), ("自訂平面", "RefPlane")])
        self.assertEqual(aliases, {"front": "前基準面", "top": "上基準面", "right": "右基準面"})

    def test_incomplete_plane_set_fails(self):
        with self.assertRaises(RuntimeError):
            standard_plane_aliases([("front", "RefPlane"), ("top", "RefPlane")])
