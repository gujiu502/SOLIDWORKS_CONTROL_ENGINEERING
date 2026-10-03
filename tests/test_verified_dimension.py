import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from bootstrap import load_upstream
load_upstream()
from solidworks_mcp.utils import UnitConverter
from solidworks_control.verified import VerifiedDimension


class Parameter:
    SystemValue = 0.1
    DrivenState = 2

    def __init__(self):
        self.calls = 0
        self.reject_recovery = False

    def GetType(self):
        return 0

    def SetSystemValue3(self, value, config, names):
        self.calls += 1
        if self.reject_recovery and self.calls > 1:
            return 1
        self.SystemValue = value
        return 0


class Document:
    def __init__(self, parameter):
        self.parameter = parameter

    def GetType(self):
        return 1

    def Parameter(self, name):
        return self.parameter if name == "WIDTH@BaseProfile" else None

    def EditRebuild3(self):
        return True


class Automation:
    units = UnitConverter("mm")

    def __init__(self, path):
        self.path = str(path)
        self.parameter = Parameter()
        self.document = Document(self.parameter)
        self.checkpoints = 0

    def ui_preflight(self, *args, **kwargs):
        return None

    def ui_postflight(self, tool, result, **kwargs):
        return result

    def get_active_doc(self):
        return self.document, None

    def _get_doc_path(self, doc):
        return self.path

    def _transaction_snapshot(self, doc):
        return {}

    def _create_checkpoint(self, *args, **kwargs):
        self.checkpoints += 1
        return {"success": True, "path": "checkpoint", "manifest": "manifest"}


def readback(sw, doc):
    width = sw.units.from_meters(sw.parameter.SystemValue, "mm")
    return {"path": sw.path, "configuration": "default", "body_count": 1,
            "features": ["BaseProfile", "BaseThickness"], "bbox_mm": [width, 60, 8],
            "bbox_min_mm": [-width / 2, -30, 0], "bbox_max_mm": [width / 2, 30, 8],
            "volume_mm3": width * 60 * 8, "rebuild_errors": [], "rebuild_warnings": []}


class VerifiedDimensionTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "plate.SLDPRT"
        self.sw = Automation(self.path)
        self.setter = VerifiedDimension(self.sw, Path(self.directory.name) / "checkpoints")
        constants = {"swDimensionParamTypeDoubleLinear": 0, "swDimensionDriving": 2,
                     "swThisConfiguration": 1, "swSetValue_Successful": 0}
        for target, kwargs in (("typed", {"side_effect": lambda obj, name: obj}),
                               ("resolve_solidworks_constant", {"side_effect": constants.__getitem__}),
                               ("read_model_state", {"side_effect": readback})):
            context = patch("solidworks_control.verified." + target, **kwargs)
            context.start()
            self.addCleanup(context.stop)

    def edit(self, value=120, expected=None):
        return self.setter.set_dimension("WIDTH@BaseProfile", value, str(self.path), expected)

    def test_success_then_repeat_has_no_new_mutation(self):
        result = self.edit(expected=[120, 60, 8])
        self.assertTrue(result["success"], result)
        self.assertTrue(result["changed"])
        again = self.edit(expected=[120, 60, 8])
        self.assertTrue(again["success"])
        self.assertFalse(again["changed"])
        self.assertEqual(self.sw.checkpoints, 1)
        self.assertEqual(self.sw.parameter.calls, 1)

    def test_geometry_failure_restores_dimension_and_geometry(self):
        result = self.edit(expected=[999, 60, 8])
        self.assertFalse(result["success"])
        self.assertFalse(result["changed"])
        self.assertTrue(result["recovery"]["parameter_restored"])
        self.assertAlmostEqual(self.sw.parameter.SystemValue, 0.1)
        self.assertEqual(result["recovery"]["readback"]["bbox_mm"], [100, 60, 8])

    def test_recovery_failure_is_honest_and_requires_human(self):
        self.sw.parameter.reject_recovery = True
        result = self.edit(expected=[999, 60, 8])
        self.assertFalse(result["success"])
        self.assertTrue(result["changed"])
        self.assertFalse(result["recovery"]["parameter_restored"])
        self.assertTrue(result["recovery"]["human_action_required"])

    def test_wrong_document_prevents_setter_and_checkpoint(self):
        result = self.setter.set_dimension("WIDTH@BaseProfile", 120, str(self.path.with_name("other.SLDPRT")))
        self.assertFalse(result["success"])
        self.assertEqual(self.sw.parameter.calls, 0)
        self.assertEqual(self.sw.checkpoints, 0)

    def test_nonfinite_input_is_rejected_before_mutation(self):
        for value in (float("nan"), float("inf"), 0, -1):
            result = self.edit(value)
            self.assertFalse(result["success"])
        self.assertEqual(self.sw.parameter.calls, 0)

    def test_unknown_dimension_never_mutates(self):
        result = self.setter.set_dimension("UNKNOWN", 120, str(self.path))
        self.assertFalse(result["success"])
        self.assertEqual(self.sw.checkpoints, 0)
