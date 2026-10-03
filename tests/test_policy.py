import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from solidworks_control.policy import validate_request


class PolicyTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.allowed = {"run_transaction", "delete_feature", "advanced_extrude", "save_document",
                        "close_document", "recover_environment", "execute_python", "sync_model_graph", "execute_cad_plan"}

    def validate(self, name, args):
        validate_request(name, args, self.allowed, self.root / "checkpoints")

    def test_arbitrary_code_is_denied_even_when_called_directly(self):
        with self.assertRaises(ValueError):
            self.validate("execute_python", {"code": "anything"})

    def test_nested_plan_cannot_bypass_destructive_permission(self):
        with self.assertRaises(ValueError):
            self.validate("run_transaction", {"operations": [{"op": "delete_feature", "args": {"name": "Base"}}]})

    def test_retry_cannot_bypass_code_policy(self):
        with self.assertRaises(ValueError):
            self.validate("recover_environment", {"retry_operation": {"op": "execute_python", "args": {}}})

    def test_overwrite_is_off_by_default(self):
        path = self.root / "part.SLDPRT"
        path.write_text("original")
        with self.assertRaises(ValueError):
            self.validate("save_document", {"filepath": str(path)})
        self.validate("save_document", {"filepath": str(path), "overwrite": True, "confirm_destructive": True})
        self.assertEqual(path.read_text(), "original")

    def test_checkpoint_cannot_target_existing_user_file(self):
        with self.assertRaises(ValueError):
            self.validate("run_transaction", {"checkpoint": {"path": str(self.root / "user.SLDPRT")}})

    def test_closing_without_save_requires_permission(self):
        with self.assertRaises(ValueError):
            self.validate("close_document", {"save": False})
        self.validate("close_document", {"save": False, "confirm_destructive": True})

    def test_model_graph_cannot_bypass_destructive_permission(self):
        with self.assertRaises(ValueError):
            self.validate("sync_model_graph", {"nodes": [{"id": "bad", "op": "delete_feature", "args": {"name": "Base"}}]})

    def test_nested_transaction_cannot_disable_recovery(self):
        with self.assertRaises(ValueError):
            self.validate("execute_cad_plan", {"transaction": {"rollback_on_failure": False}})

    def test_dimension_preference_must_be_restored(self):
        with self.assertRaises(ValueError):
            self.validate("advanced_extrude", {"solve": {"dimension_guard_policy": "leave_disabled"}})
