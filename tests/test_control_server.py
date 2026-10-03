import json
import sys
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import control_server
from mcp.types import Tool


class ServerSafetyTests(unittest.IsolatedAsyncioTestCase):
    async def invoke(self, document_type, native_error=False):
        path = str(Path(__file__).resolve().parent / "owned.SLDPRT")
        sw = Mock()
        sw.get_active_doc.return_value = (Mock(), None)
        sw._get_doc_path.return_value = path
        sw.ui_preflight.return_value = None
        sw._create_checkpoint.return_value = {"success": True, "path": "owned-checkpoint"}
        native = AsyncMock(side_effect=RuntimeError("Lost COM response") if native_error else None)
        schema = Tool(name="advanced_extrude", inputSchema={"type": "object"})
        with patch.object(control_server, "list_tools", AsyncMock(return_value=[schema])), \
             patch.object(control_server, "validate_request"), \
             patch.object(control_server.upstream, "sw_automation", sw), \
             patch.object(control_server, "com_get", return_value=document_type), \
             patch.object(control_server, "NATIVE_CALL", native):
            response = await control_server.call_tool("advanced_extrude", {"expected_document": path})
        return json.loads(response[0].text), sw, native

    async def test_assembly_is_rejected_before_part_checkpoint_or_mutation(self):
        result, sw, native = await self.invoke(2)
        self.assertFalse(result["success"])
        self.assertFalse(result["changed"])
        sw._create_checkpoint.assert_not_called()
        native.assert_not_awaited()

    async def test_lost_native_response_does_not_claim_unchanged_geometry(self):
        result, sw, native = await self.invoke(1, native_error=True)
        self.assertFalse(result["success"])
        self.assertTrue(result["changed"])
        self.assertTrue(result["recovery"]["human_action_required"])
        self.assertFalse(result["recovery"]["state_known"])
        self.assertEqual(result["artifacts"][0]["path"], "owned-checkpoint")
        sw._create_checkpoint.assert_called_once()
        native.assert_awaited_once()


if __name__ == "__main__":
    unittest.main()
