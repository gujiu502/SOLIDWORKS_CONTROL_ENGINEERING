"""Baseline launcher. Only apply installation discovery/configuration."""
from bootstrap import load_upstream, ensure_shortcut_session

load_upstream()
from solidworks_mcp.server import run

if __name__ == "__main__":
    # Baseline protocol-only probes do not launch a GUI; live clients request this explicitly.
    import os
    if os.environ.get("SOLIDWORKS_LIVE_PROBE") == "1":
        ensure_shortcut_session()
    run()
