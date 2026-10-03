"""Load the pinned upstream checkout with machine configuration, without edits."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UPSTREAM = ROOT / "upstream" / "SolidworksMCP"
UPSTREAM_COMMIT = "38468b32890a9fc4c4aeec50fa97f679496c4524"


def running_cad_pids() -> set[int]:
    import win32process
    from solidworks_mcp.automation.com_utils import _exe_name_for_pid
    return {pid for pid in win32process.EnumProcesses() if _exe_name_for_pid(pid) == "sldworks.exe"}


def session_identity(app) -> dict:
    """Read the exact native CAD process identity without launching a process."""
    import win32api
    import win32process
    from solidworks_mcp.automation.com_utils import com_get
    pid = int(com_get(app, "GetProcessID"))
    handle = win32api.OpenProcess(0x1000, False, pid)
    try:
        return {"pid": pid,
                "started_epoch": win32process.GetProcessTimes(handle)["CreationTime"].timestamp(),
                "exe": win32process.GetModuleFileNameEx(handle, 0)}
    finally:
        handle.Close()


def session_is_owned(resources: list[dict], actual: dict) -> bool:
    """PID reuse, a different executable, or an attached user session deny shutdown."""
    return any(r.get("task_owned") is True and r.get("pid") == actual["pid"] and
               abs(r.get("started_epoch", -1) - actual["started_epoch"]) < .01 and
               os.path.normcase(r.get("exe", "").replace("/", "\\")) ==
               os.path.normcase(actual["exe"].replace("/", "\\")) for r in resources)


def load_upstream() -> dict:
    if not (UPSTREAM / "solidworks_mcp_server.py").is_file():
        raise RuntimeError("Run scripts/setup.ps1 to restore the upstream checkout")
    sys.path.insert(0, str(UPSTREAM))
    sys.path.insert(0, str(ROOT / "src"))
    from solidworks_mcp.config import get_config
    from solidworks_mcp.utils.sw_finder import SolidWorksFinder

    settings = json.loads((ROOT / "config" / "environment.json").read_text("utf-8"))
    local = ROOT / "config" / "environment.local.json"
    if local.exists():
        settings.update(json.loads(local.read_text("utf-8")))
    if settings.get("exe_path", "auto") == "auto":
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, r"SldWorks.Application\CLSID") as key:
                clsid = winreg.QueryValue(key, None)
            with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, rf"CLSID\{clsid}\LocalServer32") as key:
                candidate = winreg.QueryValue(key, None).strip('"')
            if Path(candidate).is_file():
                settings["exe_path"] = candidate
        except FileNotFoundError:
            # Preserve the upstream discovery fallback on an unregistered machine.
            pass
    exe = settings.get("exe_path", "auto")
    if exe != "auto" and exe not in SolidWorksFinder.COMMON_PATHS:
        SolidWorksFinder.COMMON_PATHS.insert(0, exe)
    get_config().update(**{k: v for k, v in settings.items() if k != "launch_shortcut"})
    from runtime_compat import install_welcome_compat, install_plane_compat, install_origin_compat
    install_welcome_compat()
    install_plane_compat()
    install_origin_compat()
    from runtime_compat import install_sketch_rebuild_compat
    install_sketch_rebuild_compat()
    return settings


def _shortcut_ui_status() -> dict:
    """Read native window readiness without invoking a potentially blocked COM server."""
    import ctypes
    from ctypes import wintypes
    import win32gui
    import win32process
    from solidworks_mcp.automation.com_utils import _exe_name_for_pid

    windows = []
    def inspect(hwnd, unused):
        if win32gui.IsWindowVisible(hwnd):
            windows.append((hwnd, win32process.GetWindowThreadProcessId(hwnd)[1],
                            win32gui.GetWindowText(hwnd), win32gui.GetClassName(hwnd)))
    win32gui.EnumWindows(inspect, None)
    mains = [w for w in windows if w[2].upper().startswith("SOLIDWORKS")
             and w[3].startswith("Afx:") and _exe_name_for_pid(w[1]) == "sldworks.exe"]
    pids = {w[1] for w in mains}
    splash = any(w[1] in pids and w[2].lower() == "splash" for w in windows)
    probe = ctypes.windll.user32.SendMessageTimeoutW
    probe.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM,
                      wintypes.UINT, wintypes.UINT, ctypes.POINTER(ctypes.c_size_t)]
    probe.restype = wintypes.LPARAM
    responsive = bool(mains) and all(probe(w[0], 0, 0, 0, 2, 1000, ctypes.byref(ctypes.c_size_t())) for w in mains)
    return {"running": bool(mains), "responsive": bool(responsive), "startup_splash": splash}


def ensure_shortcut_session(timeout_seconds: float = 120) -> None:
    """Attach first; if absent, launch the user-selected shortcut rather than COM activation."""
    import time
    import os
    import pythoncom
    pythoncom.CoInitialize()
    deadline = time.monotonic() + timeout_seconds
    launched = False
    while True:
        status = _shortcut_ui_status()
        try:
            pythoncom.GetActiveObject("SldWorks.Application")
            attached = True
        except pythoncom.com_error:
            attached = False
        if attached and status["responsive"] and not status["startup_splash"]:
            return
        if not attached and not status["running"] and not launched:
            settings = load_upstream()
            shortcut = settings.get("launch_shortcut")
            if not shortcut or not Path(shortcut).is_file():
                raise RuntimeError("Set launch_shortcut to the approved SOLIDWORKS shortcut")
            os.startfile(shortcut)
            launched = True
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError(f"SOLIDWORKS is not ready within {timeout_seconds:g} seconds: {status}")
        time.sleep(min(2, remaining))
