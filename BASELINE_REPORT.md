# Baseline audit — 2026-10-03

## 判定

**Phase 0 基线及第 34–35 节第一阶段 Part MVP 已通过真实验收。**
工程采用固定上游本地克隆；本项目以独立 GitHub 仓库发布，并通过安装脚本恢复上游。
没有修改上游生产代码。
完整成品与恢复证据见 [MVP 验收报告](docs/MVP_ACCEPTANCE.md)。

| Gate | 实测结果 | 证据 |
| --- | --- | --- |
| 来源/授权 | czuryk/SolidworksMCP 6.5.31，MIT，commit `38468b32890a9fc4c4aeec50fa97f679496c4524` | `config/upstream.json`、上游 LICENSE、Git HEAD |
| 原源码 | `git -C upstream/SolidworksMCP status --short` 输出为空 | 上游独立 Git 工作区 |
| 依赖 | Python 3.12.10 x64、MCP 1.30.0，完整 60 包锁 | `requirements.lock.txt` |
| Git LFS | 两个 line-art checkpoint 已下载；不再是指针文件 | `git lfs pull`、LFS 文件校验 |
| 原项目 tests | 最新 155/155 通过；新增 31/31 通过 | `examples/bracket/upstream-tests.txt`、`tests/` |
| MCP | 原入口 82 tools；策略入口 79 tools；stdio 与真实尺寸操作通过 | `artifacts/baseline/report.json`、Golden `mcp-smoke.json` |
| COM | 连接 revision 34.0.0，typed library 与 modeler 可用 | 初次 live MCP 返回 |
| Modal | 用户处理弹窗并改用指定快捷方式后真实会话 UI_READY | 当前 baseline；早期 modal 诊断仍保留 |
| Native example | Ø50×10 圆柱、单实体、体积、重开与三种格式导出通过 | `artifacts/live-example/315bec5de206448d9636fa695aecc35e/report.json` |
| Golden Plate / dimension edit / rollback | 两张完全定义草图、四孔 R3 板、100→120、失败恢复与导出通过 | `artifacts/golden-plate/dac57a795fb049a39cb0ff5fbca80463/report.json` |
| 收尾独立重启 | 早期无响应；增加就绪门禁后独立启动、保存成品回读与最新 MCP smoke 通过 | Golden `handoff-reopen.json`（失败）、`handoff-verified.json`（成功） |

## 安装过程中已解决的问题

1. 上游 `mcp>=1.0.0` 会解析到 MCP 2.3.0，其低级 `Server` 没有 `list_tools()` decorator，导致测试导入失败。
   项目 requirements 将主版本限制为 `<2`，锁定已测试的 1.30.0。上游保持不变。
2. 上游 finder 未覆盖本机 `D:\solid\SOLIDWORKS` 路径，导致 `swconst.tlb` 发现失败；原测试出现 2 errors、2 failures。
   薄启动器读取已注册 COM server 的可执行路径，提供给原 finder 和配置；既有类型库生成流程恢复正常。
3. 当前 Python launcher 无法使用所列出的 3.11 环境，`uv venv --python 3.11` 也因缓存目录状态报错。
   使用可运行的 Python 3.12.10 x64 建立隔离环境，满足上游 Python ≥3.10 条件。

## 早期启动阻塞（已解除）

SOLIDWORKS 窗口显示：**“载入 Microsoft .NET Framework 失败。”**
已通过 Win32 `PrintWindow` 捕获窗口内容；没有点击“确定”、关闭弹窗或安装系统组件。
当时弹窗阻塞主窗口，验收停止。用户处理并明确指定 Start Menu 快捷方式；
启动器已改为先附着现有会话、无会话时启动该 `.lnk`，成功完成全部真实建模。
未诊断或声称修复 Windows .NET 根因。

原 `get_environment_status` 在 `modal_dialog.modal=true` 时仍返回 `[SUCCESS]`。
因此项目验收脚本检查结构化 `modal_dialog`，不会把该返回误判为可建模状态。
复跑失败的 `test_batch_dimensions_one_rebuild_and_setting_restore` 使用 FakeAutomation，
但未隔离其真实 modal detector；这项失败如实保留，没有删测试、mock 成功或吞掉失败。

## 完整调用链与可复用点

```text
MCP Client
  -> stdio / mcp.server.Server("SolidworksMCP")
  -> server.list_tools: legacy schemas + NEW_TOOLS + augment_tool_schemas
  -> server.call_tool: runtime.begin_tool / UI preflight / unsaved guard
  -> direct legacy dispatch OR dispatch_new_tool(signature filtering)
  -> SolidWorksAutomation: existing operation mixins
  -> runtime / transactions / parametric / native feature implementation
  -> com_get / typed wrappers / symbolic swconst / UnitConverter
  -> Windows COM -> interactive SOLIDWORKS process
  -> existing readback / rollback / structured errors / telemetry
  -> server.format_result -> MCP TextContent
```

复用现有 `UnitConverter`、typed makepy wrapper、modal detection、`DimensionInputGuard`、
`create_parametric_sketch`、`advanced_extrude/advanced_cut`、body metrics、
`run_transaction/execute_cad_plan`、checkpoint manifest、`export_bundle` 和截图实现。
没有另建 MCP server、几何引擎或原有自动化模块。

全部 82 项工具的 schema、实际 MRO 实现文件和行号见
[工具清单](docs/TOOL_INVENTORY.md) 与 [JSON 清单](docs/tool-inventory.json)。
上游 registry 标记 51 项 mutating；源码标记扫描只作为导航证据，不能替代行为验收。

## 已有 mutation 验证覆盖

| 操作族 | 原有证据 | 尚缺的保证 |
| --- | --- | --- |
| create_parametric_sketch / add_dimensions_batch | named entities、尺寸 SystemValue 回读、solver status、拓扑、重建、偏好恢复、sketch 删除回读 | 部分读取默认值可掩盖 API 读取失败；批量尺寸失败回滚需独立再验收 |
| advanced_extrude / advanced_cut | typed COM、feature faces、bbox、body count、scope、dead feature 删除 | 单次 primitive 不统一带物理 checkpoint / 完整错误扫描 |
| revolve / shell / fillet / chamfer / reference / pattern / mirror | `_verify_and_finish` feature faces 或总 face 变化、body count、实际名称回读 | 不全部包含完整几何后置条件或参数恢复 |
| legacy draw / sketch / extrude / cut | 草图 Normal To 与 pixel fit、部分特征/实体检查 | 镜头验证不能证明尺寸、约束或几何正确 |
| rename / visibility / appearance | 部分名称与外观回读 | 不统一提供验证 contract |
| documents / save / close / export_file | 新文档返回、部分 save errors/warnings | 覆盖保护、保存后文件验证、close 前保存失败检查 |
| transactions / plans / model graph | 保存副本、feature/body snapshot、invariants、预算、白名单、恢复状态 | snapshot 没有关键尺寸和配置；名称等价不能证明尺寸/几何恢复 |
| export_bundle | staging、文件检验、STEP/STL/native 验证、原子提交、默认不覆盖、偏好恢复 | 保留复用，不替换；新增格式须单独验证 |
| arbitrary Python / async jobs | 异常结果、watchdog、有限 runtime | 默认暴露任意代码；jobs 每个线程拥有独立 COM 会话，非全局 STA owner |

## 最小差异实现与剩余门禁

1. 已完成原 tests、live MCP probe、native cylinder acceptance。
2. 已用薄 policy adapter 关闭默认 arbitrary-code/async 工具，检查嵌套 plan/retry/model graph 的破坏操作及覆盖权限。
   现有同步 stdio dispatch 在事件循环线程执行，但不能据此认定多个 Client 或 async jobs 共用单一 owner。
3. 已增加专用 `set_dimension`：身份与保存态前置检查、物理 checkpoint、官方尺寸 setter、rebuild、
   尺寸与精确实体范围回读、feature error 检查；失败恢复旧尺寸并验证，恢复不确定时保留副本并要求人工处理。
   上游没有专用 `set_dimension` MCP tool，禁止用任意 Python 工具替代生产接口。
4. 已复用参数化 sketch/features/fillet/export，完成 100×60×8 / 4×Ø6 / R3 Golden Plate，
   WIDTH 100→120 后检查 holes、单实体、重建、导出，并注入失败验证恢复。
5. Assembly/Mate/Drawings 目前只见新建 assembly 和 enums，尚未见完整 tool 覆盖；真实 MVP 稳定后再参考指定仓库移植。

其他静态发现：plane 常量为 English `Front Plane/Top Plane/Right Plane`；
`connect_solidworks` 和 `get_environment_status` 会调用 freeze-bar 修复，但未标记 mutating。
视角/选择与部分磁盘导出也不属于 registry 中的 geometry mutations。
生产权限分类仍需按真实副作用完善；现有策略不等同于完整生产沙箱。

## 2026 SP0 与本机语言兼容

兼容代码只在启动后包裹既有实现，未修改上游 checkout：

- 精确识别主窗口启用且 owner chain 正确的 `swWelcomeScreen` 非模态欢迎窗；未知或主窗口被禁用的弹窗仍阻塞。
- 默认三个 `RefPlane` 根据标准模板顺序解析 Front/Top/Right 的本地化名称，缺失时拒绝猜测。
- 原点通过原生坐标及 `EXTSKETCHPOINT` 类型选择，避免依赖英文 `Origin`。
- 本机 `EditRebuild3` 结束草图编辑后，限定本次草图名、仅一次重新激活，再继续原视图/求解验证。
- 实体范围使用原生 `GetExtremePoint`；本机近似 `GetBodyBox` 曾报 8.1077 mm 板厚，不能用于尺寸验收。
- 每个文档使用唯一文件名；保存后关闭本次已保存文档并重开，防止同名文档和旧 COM body 包装影响导出。
- 收尾独立启动发现 COM 可连接时主窗口仍无响应；启动器增加原生窗口响应与 splash 就绪门禁，120 秒超时明确失败。

兼容、错误恢复与策略边界均有回归测试；非标准模板和其他 SOLIDWORKS 版本需另行实测。

## 验收输出及权限边界

`live_example.py` 只创建独立新文档，使用 UUID 输出目录，保留失败报告和部分文件。
验收已检查重建、特征树增长、一个实体、50×50×10 mm bbox、π×25²×10 mm³ 体积，
checkpoint、SLDPRT/STEP/STL 导出与辅助 screenshot。
真实成功路径已通过。失败报告和有用诊断保留，临时测试文档按已确认的所有权清理。

开发基线 launcher 暴露原始上游工具，不是生产服务器；未修改全局 Codex MCP 配置。
策略 launcher 沿用上游 server/COM，加串行锁与最小策略；跨进程共享 STA Hub 尚未实现。
SOLIDWORKS 2025 没有在本机实测；CUDA 深度图像向量化亦未做验收。
