import sys
import types
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import bootstrap


class ShortcutStartupTests(unittest.TestCase):
    def test_published_com_during_hung_splash_does_not_count_as_ready(self):
        com = types.SimpleNamespace(CoInitialize=Mock(), GetActiveObject=Mock(return_value=object()), com_error=RuntimeError)
        with patch.dict(sys.modules, {"pythoncom": com}), \
             patch.object(bootstrap, "_shortcut_ui_status", return_value={"running": True, "responsive": False, "startup_splash": True}), \
             patch("time.monotonic", side_effect=[0, 2]), patch("os.startfile") as launch:
            with self.assertRaises(TimeoutError):
                bootstrap.ensure_shortcut_session(timeout_seconds=1)
        launch.assert_not_called()

    def test_launches_shortcut_once_then_waits_for_responsive_window(self):
        com = types.SimpleNamespace(CoInitialize=Mock(), GetActiveObject=Mock(side_effect=[RuntimeError("absent"), object()]), com_error=RuntimeError)
        states = [{"running": False, "responsive": False, "startup_splash": False},
                  {"running": True, "responsive": True, "startup_splash": False}]
        with patch.dict(sys.modules, {"pythoncom": com}), \
             patch.object(bootstrap, "_shortcut_ui_status", side_effect=states), \
             patch.object(bootstrap, "load_upstream", return_value={"launch_shortcut": "approved.lnk"}), \
             patch.object(Path, "is_file", return_value=True), patch("time.monotonic", return_value=0), \
             patch("time.sleep"), patch("os.startfile") as launch:
            bootstrap.ensure_shortcut_session()
        launch.assert_called_once_with("approved.lnk")


if __name__ == "__main__":
    unittest.main()
