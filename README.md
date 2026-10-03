# SOLIDWORKS Control Engineering

复用 [czuryk/SolidworksMCP](https://github.com/czuryk/SolidworksMCP)，已在 SOLIDWORKS 2026 SP0.0
完成规格书第 34–35 节的第一阶段 Part MVP：真实建模、参数修改、几何回读、失败回滚和文件导出。
上游源码保持不变，新增代码限定在启动兼容、策略适配和专用 `set_dimension`。

## 参考图与建模示例

根据下面的支架图建立可编辑的 SOLIDWORKS 零件，包含圆弧座、半圆通槽、
四个安装孔、耳板孔、底座圆角和顶部矩形凹槽。
原图为 360×270 像素；无法辨认的尺寸按比例估算，当前模型为 77×38×50 mm。

| 用户提供的参考图 | 完成模型的预览图 |
| --- | --- |
| ![支架参考图](examples/bracket/reference.jpg) | ![SOLIDWORKS 支架模型](examples/bracket/model-isometric.png) |

[示例说明与尺寸](examples/bracket/README.md) ·
[可编辑 SLDPRT](examples/bracket/SaddleBracket.SLDPRT) ·
[STEP](examples/bracket/SaddleBracket.step)

## 项目规则

[AGENTS.md](AGENTS.md) 是工程执行规则；
[SOLIDWORKS_CONTROL_ENGINEERING.md](SOLIDWORKS_CONTROL_ENGINEERING.md) 是完整工程规格书。
[全局规则快照](docs/rules/GLOBAL_AGENT_RULES.md) 保留通用工作方式，快照中的路径是原机器示例。
建模复用固定上游、使用原生 COM、保持单一 STA 调用者，并以文档身份、
检查点和原生几何回读验证结果；未知弹窗要求人工处理。

## 已验证结果（2026-10-03）

- 固定上游 6.5.31 / `38468b32890a9fc4c4aeec50fa97f679496c4524`，MIT；Git LFS 校验通过。
- Python 3.12.10 x64 / MCP 1.30.0，60 包依赖锁；安装脚本重复执行通过。
- 原项目 155 项测试、新增 31 项测试全部通过。
- 原服务器 82 项工具可发现；策略入口提供 79 项工具，包含 `set_dimension`，关闭任意 Python 与异步 jobs。
- 原生圆柱示例：Ø50×10 mm、单实体、体积、保存重开、SLDPRT/STEP/STL 导出通过。
- Golden Plate：100×60×8 mm、4×Ø6 孔、孔心 (±40, ±20)、外角 R3；两张草图完全定义、实体数 1、重建错误 0。
- WIDTH 100→120 mm 后孔位、圆角、体积和实体数正确；重复设置不再修改；故意令后置条件失败后恢复到 120 mm，尺寸和几何回读通过。
- 保存重开与真实 MCP stdio 调用通过。截图作为辅助证据，验收依据是原生几何与尺寸回读。

[验收报告](docs/MVP_ACCEPTANCE.md) · [基线审计](BASELINE_REPORT.md) · [上游工具清单](docs/TOOL_INVENTORY.md)

## 安装与验收

PowerShell 在项目根目录运行：

```powershell
.\scripts\setup.ps1
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe scripts\baseline.py --live
.\.venv\Scripts\python.exe scripts\live_example.py
.\.venv\Scripts\python.exe scripts\golden_plate.py
```

最后一条输出本次 UUID 目录。使用实际输出的 UUID 运行策略服务器集成检查：

```powershell
.\.venv\Scripts\python.exe scripts\mcp_smoke.py <本次运行的UUID>
```

需 Git/Git LFS、Python 3.12 x64、uv 和交互式 SOLIDWORKS 会话。
`setup.ps1` 不丢弃现有 checkout 修改；`-SkipModels` 跳过模型下载，图像向量化不属于本次验收。
每次真实建模只创建独立新文档与 UUID 输出，不覆盖现有 CAD 文件。

## 启动方式与 MCP 配置

启动器先附着已有 COM 会话。不存在会话时，使用用户指定的快捷方式：

```text
C:\ProgramData\Microsoft\Windows\Start Menu\Programs\SOLIDWORKS 2026\SOLIDWORKS Design 2026.lnk
```

该方式已用于本次成功会话；此前直接激活 EXE/COM 的启动曾出现 .NET 加载失败弹窗。
收尾时独立重启曾停留 splash 且主窗口无响应，启动助手过早发出 CAD 调用是待防护风险。
启动器现要求主窗口响应且 splash 消失，最长等待 120 秒后明确失败，不把 COM 已注册等同于可操作。
新门禁下快捷方式启动及连接成功；短暂出现的未知窗口令操作停止，随后窗口自行消失。
UI_READY 后保存成品重新打开、原生范围/实体数/错误回读及 MCP smoke 再验通过，未执行弹窗点击。
未知弹窗仍会阻塞操作，需要人工处理；不会自动点击。

策略 MCP 入口：

```powershell
.\.venv\Scripts\python.exe scripts\control_server.py
```

`config/mcp.client.json` 是已实测的本机客户端配置，含绝对路径。尚未写入全局 Codex MCP 配置。
迁移机器后重新运行 smoke 或按当前项目路径更新配置。
`scripts/upstream_server.py` 保留原始工具，仅用于开发基线，仍包含任意代码工具。

共享设置在 `config/environment.json`，COM 注册表用于发现类型库/安装路径。
可在忽略版本控制的 `config/environment.local.json` 中覆盖 `exe_path`、`launch_shortcut`、`part_template`。

## 修改与恢复边界

`set_dimension` 仅处理已保存 Part 中驱动式线性尺寸：校验文档身份、mm→m 转换、物理 checkpoint、
原生 setter、重建、尺寸/精确实体范围/体积/特征错误回读。失败时有限次恢复旧尺寸并验证几何；
恢复不确定时如实报告并保留 checkpoint。操作成功后仍需显式保存。

原工具沿用已有实现，策略入口增加参数 schema、嵌套计划/重试权限检查、默认禁止覆盖与破坏操作、
已保存 Part 身份检查和几何 mutation 前 checkpoint。它们尚未全部具备 `set_dimension` 的统一验证/恢复 contract。
原生调用失去响应时会报告状态不确定，不声称恢复成功。

当前同步服务器内串行执行 COM；跨多个 MCP 进程的共享 STA Hub、Assembly/Mate、Drawing、
完整生产权限与长任务协调属于后续阶段。SOLIDWORKS 2025 和 CUDA 图像向量化尚未实测。
`scripts/car_from_reference.py` 是已取消汽车任务的未完成原型，不属于已验收模型示例。

## 目录与资源

```text
upstream/SolidworksMCP/   固定上游，独立 Git 仓库、原授权与模型声明
src/solidworks_control/  策略与专用验证式尺寸操作
scripts/                 安装、兼容、MCP 入口及真实验收
tests/                   兼容、权限、验证与恢复回归测试
config/                  共享配置、来源及本机 MCP 示例
docs/                    工具映射和验收报告
examples/                可随仓库查看的原图、建模预览、CAD 示例及验证证据
artifacts/               CAD 成品、截图、结构化报告及诊断证据（忽略 Git）
checkpoints/             策略入口的物理恢复副本（忽略 Git）
work/                    本地任务检查点与资源清理记录（忽略 Git）
```

公开示例保留成品、参考图和检查证据；完整运行报告、恢复副本和任务记录留在本地。
按执行规则，保存并验证交付文件后关闭本次任务打开的 CAD/预览窗口；
临时资源只在所有权明确时清理，保留其他用户程序和共享服务。
