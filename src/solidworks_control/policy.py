"""Fail-closed policy at the existing MCP dispatch boundary, including nested plans."""
from __future__ import annotations

from pathlib import Path

DISABLED = {"execute_python", "execute_python_async", "get_job_result", "list_jobs"}
WRITE_PATHS = {"filepath", "save_path", "sldprt_path", "step_path"}


def validate_request(name: str, arguments: dict, allowed: set[str], checkpoint_root: Path) -> None:
    if name in DISABLED or name not in allowed:
        raise ValueError(f"Tool is disabled or unknown: {name}")
    if name == "delete_feature" and not arguments.get("confirm_destructive"):
        raise ValueError("Feature deletion requires confirm_destructive=true")
    if name == "close_document" and not arguments.get("save", False) and not arguments.get("confirm_destructive"):
        raise ValueError("Closing without save requires confirm_destructive=true")
    if arguments.get("overwrite") and not arguments.get("confirm_destructive"):
        raise ValueError("Overwrite requires confirm_destructive=true")
    for key in WRITE_PATHS:
        target = arguments.get(key)
        if not target:
            continue
        path = Path(target)
        if not path.is_absolute():
            raise ValueError(f"{key} must be absolute")
        if name == "open_document":
            continue
        if path.exists() and not arguments.get("overwrite", False):
            raise ValueError(f"Target already exists: {path}; overwrite defaults to false")
    if name in {"take_screenshot", "section_screenshot", "export_sketch_geometry", "render_sketch_svg"}:
        target = arguments.get("path")
        if target and (not Path(target).is_absolute() or
                       (Path(target).exists() and not arguments.get("overwrite", False))):
            raise ValueError("Artifact path must be absolute and must not exist without overwrite permission")
    checkpoint = arguments.get("checkpoint", {})
    if checkpoint.get("mode") == "none":
        raise ValueError("Production transactions require a physical checkpoint")
    if checkpoint.get("path"):
        path = Path(checkpoint["path"]).resolve()
        if not path.is_relative_to(checkpoint_root.resolve()) or path.exists():
            raise ValueError("Checkpoint must be a new file inside the project checkpoints directory")
    if arguments.get("on_failure") == "leave_partial":
        raise ValueError("Production transactions require rollback on failure")
    if arguments.get("save_policy", {}).get("save_checkpoint") is False:
        raise ValueError("Physical checkpoint cannot be disabled")
    transaction = arguments.get("transaction", {})
    if transaction.get("checkpoint_before") is False or transaction.get("rollback_on_failure") is False:
        raise ValueError("Transaction checkpoint and rollback cannot be disabled")
    if arguments.get("guard_policy", "operation_scoped") != "operation_scoped" or arguments.get(
            "solve", {}).get("dimension_guard_policy", "operation_scoped") != "operation_scoped":
        raise ValueError("Dimension preferences must be restored within the operation")
    operations = arguments.get("operations", [])
    if len(operations) > 100:
        raise ValueError("At most 100 operations are allowed")
    for operation in operations:
        if not isinstance(operation, dict) or not isinstance(operation.get("op"), str):
            raise ValueError("Each plan step must declare a tool operation")
        validate_request(operation["op"], operation.get("args", {}), allowed, checkpoint_root)
    for node in arguments.get("nodes", []):
        validate_request(node["op"], node.get("args", {}), allowed, checkpoint_root)
    retry = arguments.get("retry_operation")
    if retry:
        validate_request(retry["op"], retry.get("args", {}), allowed, checkpoint_root)
