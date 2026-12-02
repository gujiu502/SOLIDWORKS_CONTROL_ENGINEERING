# SOLIDWORKS MCP 启动前检查

在项目副本中运行 `python scripts/doctor.py`。自动化可以加 `--json`，读取每项的状态和进程退出码。检查 Windows、64 位 Python、固定上游源码是否存在、MCP 1.x 及关键依赖和基础 JSON 配置。

检查不启动 CAD，也不读取打开的文档。依赖缺失时，先在工程副本配置 `scripts/setup.ps1` 和项目环境。

本次 Windows 夹具中，31 项单元测试通过；上游 stdio 协议完成初始化、列出 82 个工具并返回能力数据。未打开 SOLIDWORKS 或实测 CAD 模型与 COM 修改。
