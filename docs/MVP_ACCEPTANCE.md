# 第一阶段 MVP 验收 — 2026-10-03

**规格书第 34–35 节 Part 闭环通过。** 本次执行 20 个原生建模/文件操作步骤，另有尺寸修改、
重复请求与故障注入检查；逐步参数、结果和验证保存在 [report.json](../examples/golden-plate/report.json)。

## 成品

- [最终 120 mm 原生零件](../examples/golden-plate/Plate120.SLDPRT)
- [120 mm STEP](../examples/golden-plate/Plate120.step)
- [120 mm STL](../examples/golden-plate/PlateBody.stl)
- [初始 100 mm 原生零件](../examples/golden-plate/Plate100.SLDPRT)
- [100 mm STEP](../examples/golden-plate/Plate100.step)
- [等轴测截图](../examples/golden-plate/isometric.png)

验收打开的工作文档为同目录下 `GoldenPlate_dac57a795fb049a39cb0ff5fbca80463.SLDPRT`；
`Plate120.SLDPRT` 是已验证的最终导出副本。使用唯一文件名避免 SOLIDWORKS 同名文档混淆。

## 实测结果

| 检查 | 初始模型 | WIDTH 修改后 |
| --- | --- | --- |
| 原生实体范围 mm | 100×60×8.000012 | 120×60×8.000012 |
| 允许长度绝对误差 | 0.01 mm | 0.01 mm |
| 实体数 | 1 | 1 |
| 孔 | 4×Ø6，中心 (±40, ±20) mm | 数量、直径与孔心不变 |
| 外角圆角 | 4×R3 | 4×R3，中心 X 从 ±47 变为 ±57 mm |
| 体积 mm³ | 47033.4646 | 56633.4646 |
| 原生特征错误 / 警告 | 0 / 0 | 0 / 0 |
| 保存重开、原生/STEP/STL 导出 | 通过 | 通过 |

基础轮廓和四孔草图完全定义；基础轮廓 remaining DOF = 0，没有使用 Fixed 关系伪装参数化。
体积与扣除四孔及四角材料的解析预期一致。孔和圆角由原生圆柱面参数检查。

范围使用 `IBody2.GetExtremePoint` 的原生极值点。
官方说明 `GetBodyBox` 是近似值，不能作为精确比较依据，因此未采用它判定板厚。
[GetBodyBox 文档](https://help.solidworks.com/2022/english/api/sldworksapi/SOLIDWORKS.Interop.sldworks~SOLIDWORKS.Interop.sldworks.IBody2~GetBodyBox.html)

## 尺寸修改和恢复

1. `set_dimension` 将 BaseProfile 的宽度尺寸从 100 改为 120 mm，尺寸与几何后置条件通过。
2. 再次请求 120 mm 返回 `success=true, changed=false`，没有额外 setter 或 checkpoint。
3. 请求 130 mm，同时故意要求错误的 999 mm 几何范围。操作检测到失败，恢复旧值 120 mm。
4. 恢复后独立回读尺寸、文档/配置、特征集、实体数、范围与体积，全部与修改前一致。
5. 保存后关闭本次工作文档并重开，120 mm 模型仍通过。恢复证据与物理副本保留在本次目录。

这证明本次参数失败路径已恢复；不等同于任意工具或未知弹窗都能自动恢复。

## 环境、测试与 MCP

- SOLIDWORKS 2026 SP0.0 / COM revision 34.0.0；用户指定快捷方式启动。
- 上游原源码未修改，155 项原测试通过；新增 31 项回归测试通过。
- Python 3.12.10 x64、MCP 1.30.0、60 包依赖锁，安装脚本重复执行与 LFS 校验通过。
- [生产策略入口 smoke](../examples/golden-plate/mcp-smoke.json)：
  stdio 初始化、79 工具发现、真实 `set_dimension` 重复请求与未授权删除拒绝通过。
- [原生圆柱验收](../examples/validation/cylinder-report.json)：
  Ø50×10 mm、一个实体、体积、保存重开与三种格式导出通过。
- [基线证据](../examples/validation/baseline-report.json) 与 [原测试输出](../examples/bracket/upstream-tests.txt)。

## 交付范围

收尾首次独立重启连接 COM 后停留启动 splash、窗口无响应。
[末次启动诊断](../examples/golden-plate/handoff-reopen.json)
记录该失败。新增原生窗口响应/no-splash 门禁，最长等待 120 秒，回归测试通过。
新门禁下独立快捷方式启动成功；短暂未知窗口阻止了第一次打开请求，随后它自行消失。
UI_READY 后[再次打开成品并回读](../examples/golden-plate/handoff-verified.json)
通过，120×60×8 mm、单实体、零重建错误；最新 MCP smoke 也通过。
未点击或绕过未知窗口。早期失败记录保留，不能据成功重试认定系统启动根因已修复。
按用户随后明确的收尾要求，SOLIDWORKS 已通过原生 `ExitApp` 关闭；成品文件和验收证据保留。

本次交付基线审计、专用验证式尺寸 contract、Part Golden Workflow、薄 MCP 策略入口。
多客户端共享 STA Hub、装配/Mate 和工程图尚未实现；没有注册全局 MCP 配置；工程现已整理为独立 GitHub 仓库。
临时资源按 [工程规则](../AGENTS.md) 清理；详细运行状态留在本地 work/。
