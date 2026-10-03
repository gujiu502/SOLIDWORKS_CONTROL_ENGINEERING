import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from bootstrap import session_is_owned


class SessionOwnershipTests(unittest.TestCase):
    def setUp(self):
        self.actual = {"pid": 77, "started_epoch": 1234.5, "exe": "D:\\CAD\\SLDWORKS.exe"}

    def test_missing_or_attached_session_never_allows_shutdown(self):
        self.assertFalse(session_is_owned([], self.actual))
        self.assertFalse(session_is_owned([{**self.actual, "task_owned": False}], self.actual))

    def test_pid_reuse_or_wrong_executable_never_allows_shutdown(self):
        for changed in ({"pid": 88}, {"started_epoch": 1250.5}, {"exe": "D:\\CAD\\other.exe"}):
            resource = {**self.actual, "task_owned": True, **changed}
            self.assertFalse(session_is_owned([resource], self.actual))

    def test_verified_owned_session_accepts_windows_path_spelling(self):
        resource = {**self.actual, "task_owned": True, "exe": "d:/cad/sldworks.EXE"}
        self.assertTrue(session_is_owned([resource], self.actual))
