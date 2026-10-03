"""Policy adapter for the upstream MCP server, retaining its COM and tool implementations."""
from __future__ import annotations

import asyncio
import json
import os
import uuid

from bootstrap import ROOT, ensure_shortcut_session, load_upstream

load_upstream()
from mcp.types import TextContent, Tool
from jsonschema import Draft202012Validator
from solidworks_mcp import server as upstream
from solidworks_mcp.tool_registry import MUTATING_TOOLS
from solidworks_control.policy import DISABLED, validate_request
from solidworks_control.verified import VerifiedDimension
from solidworks_mcp.automation.com_utils import com_get

NATIVE_LIST = upstream.list_tools
NATIVE_CALL = upstream.call_tool
OWNER_LOCK = asyncio.Lock()
CHECKPOINTS = ROOT / "checkpoints"
GEOMETRY_MUTATIONS = MUTATING_TOOLS - {"create_new_part", "create_new_assembly", "open_document",
    "save_document", "close_document", "export_file", "export_bundle", "set_units", "fix_freeze_bar",
    "recover_environment"} - DISABLED
DIMENSION_TOOL = Tool(name="set_dimension", description="Edit one driving linear dimension in the active saved part. "
    "Requires document identity, creates a physical checkpoint, rebuilds, reads exact extents and errors, "
    "and verifies recovery on failure. Changes remain in memory until save_document.",
    inputSchema={"type": "object", "additionalProperties": False, "required": ["dimension", "value_mm", "expected_document"],
        "properties": {"dimension": {"type": "string", "minLength": 1},
            "value_mm": {"type": "number", "exclusiveMinimum": 0},
            "expected_document": {"type": "string"},
            "expected_bbox_mm": {"type": "array", "minItems": 3, "maxItems": 3,
                                  "items": {"type": "number", "exclusiveMinimum": 0}}}})
SETTER = VerifiedDimension(upstream.sw_automation, CHECKPOINTS)


@upstream.server.list_tools()
async def list_tools():
    tools = [tool.model_copy(deep=True) for tool in await NATIVE_LIST() if tool.name not in DISABLED]
    for tool in tools:
        properties = tool.inputSchema.setdefault("properties", {})
        properties.update({"confirm_destructive": {"type": "boolean", "default": False},
                           "overwrite": {"type": "boolean", "default": False}})
        if tool.name in GEOMETRY_MUTATIONS:
            properties["expected_document"] = {"type": "string", "description": "Absolute saved active document path"}
            required = tool.inputSchema.setdefault("required", [])
            if "expected_document" not in required:
                required.append("expected_document")
    return tools + [DIMENSION_TOOL]


@upstream.server.call_tool()
async def call_tool(name: str, arguments: dict):
    async with OWNER_LOCK:
        native_mutation_started = False
        checkpoint = None
        try:
            tools = {tool.name: tool for tool in await list_tools()}
            if name not in tools:
                raise ValueError("Tool is disabled or unknown")
            Draft202012Validator(tools[name].inputSchema).validate(arguments)
            validate_request(name, arguments, set(tools), CHECKPOINTS)
            if name == "set_dimension":
                result = SETTER.set_dimension(**arguments)
                return [TextContent(type="text", text=json.dumps(result, ensure_ascii=False, default=str))]
            args = dict(arguments)
            expected = args.pop("expected_document", None)
            if name in GEOMETRY_MUTATIONS:
                sw = upstream.sw_automation
                doc, error = sw.get_active_doc()
                if error:
                    raise RuntimeError(error["message"])
                path = sw._get_doc_path(doc)
                if not path or os.path.normcase(os.path.abspath(path)) != os.path.normcase(os.path.abspath(expected)):
                    raise ValueError("Active document identity differs from expected_document")
                if int(com_get(doc, "GetType")) != 1:
                    raise ValueError("Geometry mutations currently support saved Part documents only")
                blocked = sw.ui_preflight(name, args, mutating=True)
                if blocked:
                    raise RuntimeError(blocked["message"])
                checkpoint_path = CHECKPOINTS / uuid.uuid4().hex / "before.SLDPRT"
                checkpoint = sw._create_checkpoint(doc, name, {"path": str(checkpoint_path)}, sw._transaction_snapshot(doc))
                if not checkpoint.get("success"):
                    raise RuntimeError("Required physical checkpoint failed")
            if name == "run_transaction":
                args.setdefault("save_policy", {"save_after_success": False})
            if name == "close_document" and args.get("save"):
                saved = upstream.sw_automation.save_document()
                if not saved.get("success"):
                    raise RuntimeError("Document save failed; document remains open")
                args["save"] = False
            native_mutation_started = name in GEOMETRY_MUTATIONS
            response = await NATIVE_CALL(name, args)
            if checkpoint is not None:
                response.append(TextContent(type="text", text=json.dumps({"policy_checkpoint": checkpoint,
                                                                          "expected_document": expected})))
            return response
        except Exception as exc:
            return [TextContent(type="text", text=json.dumps({"success": False, "changed": native_mutation_started,
                "tool": name, "error": {"type": type(exc).__name__, "message": str(exc)},
                "verification": {"passed": False}, "warnings": [], "artifacts": [checkpoint] if checkpoint else [],
                "recovery": {"human_action_required": native_mutation_started,
                             "state_known": not native_mutation_started}}, ensure_ascii=False))]


if __name__ == "__main__":
    ensure_shortcut_session()
    upstream.run()
