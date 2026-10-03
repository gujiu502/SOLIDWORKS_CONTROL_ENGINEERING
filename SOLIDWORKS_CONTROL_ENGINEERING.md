# SolidWorks MCP 自动化控制工程规格书

> 项目状态：新工程  
> 文档版本：v1.0  
> 目标平台：Windows 10/11 x64 + SOLIDWORKS 2025/2026  
> 主控制方式：MCP + SOLIDWORKS COM API  
> 默认单位：mm / degree  
> 核心原则：**优先复用成熟工程，禁止为了“自己实现”而重写已有稳定能力。**

---

# 0. 项目目标

本工程目标是建立一套可由 AI Agent、Claude Code、Codex、Cursor 或其他 MCP Client 控制 SOLIDWORKS 的可靠自动化系统。

系统必须能够：

- 连接或启动本机 SOLIDWORKS。
- 新建、打开、保存、另存、关闭零件、装配体、工程图。
- 创建并编辑草图、尺寸与约束。
- 建立和修改常用 3D Feature。
- 创建、修改和检查装配体与 Mate。
- 测量模型几何并读取 Feature Tree、Body、Sketch、Dimension、Mate 等结构化状态。
- 读取重建错误并进行自动验证。
- 每次高风险修改前建立 checkpoint，失败时可回滚。
- 导出 STL、STEP、IGES、Parasolid、PDF、DXF、DWG 等。
- 给 AI 返回截图，但截图不能作为唯一验证依据。
- 支持较长的多步骤 CAD Agent 任务。
- 未来可加入机械设计知识库、标准件、设计规则、工程图自动化与 Simulation/PDM 适配层。

最终目标不是“能控制鼠标画图”的 Demo，而是：

> **让 AI 以接近工程师操作方式，通过可靠 API、结构化状态、事务、验证与回滚控制 SOLIDWORKS。**

---

# 1. 固定工程原则

以下原则为本项目最高优先级约束。

## 1.1 有成熟方案就不重写

实现任何功能前按以下顺序处理：

1. 检查主底座是否已经存在。
2. 检查 SOLIDWORKS 官方 API 是否直接提供。
3. 检查其他成熟开源 SolidWorks MCP / Add-in 是否已有稳定实现。
4. 检查成熟 Python / .NET 库是否已有封装。
5. 只有前四项都不满足时才允许自己写。
6. 自研部分必须限制为最小差异代码。

禁止：

- 因为“比较容易理解”而重写已有模块。
- 因为“代码不够漂亮”而替换已经稳定工作的核心。
- 重写 SolidWorks 几何内核。
- 用自己的几何计算替代 SolidWorks 已经提供的可靠结果。
- 用鼠标模拟替代已有 COM API。

## 1.2 Fork → 修改 → 集成

首选开发方式：

```text
成熟项目
   ↓
Fork / Clone
   ↓
跑通原项目测试
   ↓
建立 baseline
   ↓
增加 Adapter / Tool / Verification
   ↓
回归测试
   ↓
Checkpoint
   ↓
下一阶段
```

任何大型修改前必须证明现有实现无法满足需求，否则禁止替换。

## 1.3 Read Before Write

修改任何核心文件前：

1. 阅读目标文件。
2. 阅读调用它的上层模块。
3. 阅读它调用的下层模块。
4. 搜索同类实现。
5. 查看测试。
6. 确认当前数据流。
7. 再修改。

禁止 Agent 在不了解现有架构的情况下直接大范围重构。

## 1.4 不破坏稳定核心

优先使用：Adapter、Wrapper、Plugin、Hook、Tool Registry、Compatibility Layer、Independent Worker、Sidecar Service。

避免直接侵入核心。

## 1.5 CAD 操作必须“执行 + 回读 + 验证”

禁止：

```text
API 返回 True
→ 直接认定成功
```

正确流程：

```text
Intent
  ↓
Precondition
  ↓
Checkpoint
  ↓
Execute
  ↓
Rebuild
  ↓
Readback
  ↓
Geometry Verify
  ↓
Invariant Verify
  ↓
Commit
```

失败：

```text
Verify Failed
  ↓
Rollback / Restore Checkpoint
  ↓
Diagnostic
```

---

# 2. 已确认的现成技术底座

## 2.1 主底座

推荐主工程：

```text
https://github.com/czuryk/SolidworksMCP
```

采用原因：

- MIT License。
- 面向 SOLIDWORKS 2025 / 2026。
- 已有 Windows COM 控制和 MCP。
- 已有 documents、sketches、features、bodies、reference geometry、view、probes、export。
- 已有事务式 CAD Plan、checkpoint、invariant、rollback、idempotency。
- 已有参数化草图、constraints、dimensions、equations、persistent IDs、Degree of Freedom 检查。
- 已有 multibody clearance / interference、geometry verification、structured diagnostics 与测试套件。

因此：

> **不得先自己实现一个新的 SolidWorks MCP Server。**

第一阶段必须先 fork 此工程并跑通。

## 2.2 第二参考工程

```text
https://github.com/Slacker-LLC/solidworks-mcp
```

重点参考：

- 大量现成 MCP tools。
- 草图、Solid Features、Reference Geometry、Assemblies、Drawings。
- Screenshot feedback。

使用方式：参考/移植成熟能力，不为统一代码风格而整仓重写。

## 2.3 第三参考工程

```text
https://github.com/just1step/solidworks-mcp
```

重点参考：

```text
Client
  ↓
Proxy
  ↓
Hub
  ↓
Shared SOLIDWORKS COM/STA Session
  ↓
MCP Tools
```

此结构适合解决多 MCP Client、COM STA 线程约束、单会话所有权和客户端断开后的会话保持。

## 2.4 轻量参考工程

```text
https://github.com/Christancho-co/solidworks-mcp
```

重点参考：

- Python + pywin32。
- 单一 COM thread。
- mm → SOLIDWORKS SI metre 转换。
- localized plane 处理。
- modal dialog 避免。
- 参数修改。

---

# 3. 官方 API 路线

SOLIDWORKS 官方 API 是 COM Programming Interface。

本项目 API 优先级：

```text
SOLIDWORKS COM API
        ↓
官方 Add-in API
        ↓
Document Manager API（适合的离线元数据场景）
        ↓
宏 / VBA 兼容层
        ↓
UI Automation
```

UI Automation 只能是最后 fallback。

---

# 4. 禁止以鼠标模拟作为主控制方式

禁止主架构依赖 PyAutoGUI、坐标点击、OCR 找按钮、图片模板匹配、SendKeys 或快捷键宏。

原因：UI 语言、DPI、分辨率、工作区、版本和对话框状态都会变化，而且缺乏可靠 readback。

允许 UI Automation 的条件：

```text
官方 API 无入口
AND
现成可靠实现不存在
AND
该功能确实必要
```

并且必须：

```text
Detect UI State
→ Perform UI Action
→ Readback through API
→ Verify
```

---

# 5. 推荐总架构

```text
┌──────────────────────────────────────────────┐
│               AI / MCP CLIENT                │
│ Claude Code / Codex / Cursor / Other Agent   │
└──────────────────────┬───────────────────────┘
                       │ MCP
┌──────────────────────▼───────────────────────┐
│                MCP GATEWAY                   │
│ Schema / Validation / Policy / Permissions   │
└──────────────────────┬───────────────────────┘
                       │
┌──────────────────────▼───────────────────────┐
│             CAD ORCHESTRATOR                 │
│ Plan / Transaction / Retry / Checkpoint      │
│ Invariant / Budget / Rollback                │
└─────────────┬──────────────┬─────────────────┘
              │              │
              │              └───────────────┐
              ▼                              ▼
┌─────────────────────────┐       ┌─────────────────────────┐
│   SOLIDWORKS ADAPTER    │       │      VERIFICATION       │
│ COM / Add-in / API      │       │ Geometry / Tree / Mass  │
└────────────┬────────────┘       │ Measure / Screenshot    │
             │                    └────────────┬────────────┘
             ▼                                 │
┌─────────────────────────┐                    │
│  COM STA SESSION/HUB    │◄───────────────────┘
│ Single Owner Thread     │
└────────────┬────────────┘
             ▼
┌─────────────────────────┐
│      SOLIDWORKS.EXE     │
└─────────────────────────┘
```

---

# 6. 进程与线程原则

SOLIDWORKS COM 自动化必须被视为 STA / single-owner resource。

推荐：

```text
SolidWorksSessionHub
    └─ Dedicated COM STA Thread
```

其他线程只能：

```text
enqueue request
→ STA executes
→ result future
```

禁止不同 MCP Client 同时直接持有 SolidWorks COM 对象。

---

# 7. 工程目录

推荐保留主项目结构，并渐进式扩展：

```text
SolidWorks-Control/
│
├─ src/
│  └─ solidworks_control/
│     ├─ server/
│     │  ├─ mcp_server.py
│     │  ├─ tool_registry.py
│     │  ├─ schemas.py
│     │  └─ permissions.py
│     ├─ session/
│     │  ├─ hub.py
│     │  ├─ com_sta.py
│     │  ├─ lifecycle.py
│     │  └─ modal_guard.py
│     ├─ automation/
│     │  ├─ application.py
│     │  ├─ documents.py
│     │  ├─ selection.py
│     │  ├─ sketches.py
│     │  ├─ dimensions.py
│     │  ├─ equations.py
│     │  ├─ features.py
│     │  ├─ reference_geometry.py
│     │  ├─ bodies.py
│     │  ├─ assemblies.py
│     │  ├─ mates.py
│     │  ├─ drawings.py
│     │  ├─ properties.py
│     │  ├─ materials.py
│     │  ├─ measure.py
│     │  ├─ mass_properties.py
│     │  ├─ export.py
│     │  └─ view.py
│     ├─ orchestration/
│     │  ├─ plan.py
│     │  ├─ transaction.py
│     │  ├─ checkpoint.py
│     │  ├─ rollback.py
│     │  ├─ retry.py
│     │  ├─ invariants.py
│     │  └─ idempotency.py
│     ├─ verification/
│     │  ├─ rebuild.py
│     │  ├─ sketch.py
│     │  ├─ feature_tree.py
│     │  ├─ body.py
│     │  ├─ dimension.py
│     │  ├─ assembly.py
│     │  ├─ interference.py
│     │  ├─ geometry.py
│     │  ├─ mass.py
│     │  ├─ export.py
│     │  └─ screenshot.py
│     ├─ compatibility/
│     │  ├─ sw2025.py
│     │  ├─ sw2026.py
│     │  ├─ localized_names.py
│     │  └─ enums.py
│     ├─ diagnostics/
│     │  ├─ logger.py
│     │  ├─ trace.py
│     │  ├─ error_report.py
│     │  └─ health.py
│     └─ utils/
│        ├─ units.py
│        ├─ ids.py
│        ├─ paths.py
│        └─ json.py
├─ tests/
│  ├─ unit/
│  ├─ integration/
│  ├─ live_solidworks/
│  ├─ regression/
│  ├─ fixtures/
│  └─ golden_models/
├─ examples/
├─ scripts/
├─ docs/
├─ artifacts/
├─ checkpoints/
├─ logs/
├─ config/
├─ AGENTS.md
├─ pyproject.toml
├─ README.md
└─ SOLIDWORKS_CONTROL_ENGINEERING.md
```

不要一次性为了目录漂亮而移动原项目全部文件，原则是渐进式迁移，不做 Big Bang Refactor。

---

# 8. MCP Tool 设计原则

工具必须：

```text
Typed
Bounded
Inspectable
Verifiable
Idempotent where possible
```

禁止给 LLM 默认暴露：

```text
execute_python(code)
execute_powershell(command)
execute_vba(any_code)
execute_csharp(any_code)
```

---

# 9. Environment Tools

```text
get_capabilities
get_environment_status
get_solidworks_version
get_active_document
get_session_health
get_modal_state
```

建议返回：

```json
{
  "solidworks_running": true,
  "version": "2026",
  "revision": "...",
  "active_document": "...",
  "document_type": "part",
  "units": "mm",
  "rebuild_errors": 0,
  "modal_dialog": false
}
```

---

# 10. Document Tools

必须包含：

```text
new_part
new_assembly
new_drawing
open_document
save_document
save_as
close_document
get_document_info
list_open_documents
activate_document
```

任何 mutation 前必须确认 document identity、document type 和 save state。

---

# 11. Selection Tools

SolidWorks 很多 API 强依赖 selection，因此必须独立封装：

```text
clear_selection
select_by_id
select_feature
select_body
select_face
select_edge
select_vertex
select_sketch
select_plane
select_component
get_current_selection
```

不要把 selection 隐藏在 feature tool 内部到无法诊断。

---

# 12. Persistent Entity Identity

禁止 Agent 只依赖：

```text
Face<1>
Edge<4>
Sketch3
Boss-Extrude2
```

因为重建后 topology/name 可能变化。

对象标识应综合 persistent reference、feature path、entity type、geometric signature、body identity、location、normal、radius、area、adjacency。

示例：

```json
{
  "entity_id": "face_xxx",
  "type": "planar_face",
  "persistent_ref": "...",
  "body": "MainBody",
  "centroid_mm": [40, 25, 10],
  "normal": [0, 0, 1],
  "area_mm2": 4000
}
```

---

# 13. Sketch / Constraint / Dimension Tools

草图至少包含：

```text
start_sketch
start_sketch_on_plane
start_sketch_on_face
finish_sketch
sketch_point
sketch_line
sketch_centerline
sketch_circle
sketch_arc
sketch_rectangle
sketch_slot
sketch_polygon
sketch_ellipse
sketch_spline
list_sketch_entities
get_sketch_state
get_sketch_dof
```

约束：

```text
coincident
horizontal
vertical
parallel
perpendicular
tangent
concentric
equal
symmetric
midpoint
fixed
collinear
```

尺寸：

```text
add_dimension
set_dimension
get_dimension
list_dimensions
rename_dimension
```

AI 应优先通过尺寸和约束建立模型，而不是通过固定坐标把模型“画死”。

关键生产模型默认应达到 Fully Defined；如果仍有 DOF，应 WARN/FAIL，除非任务明确允许 under-defined sketch。

---

# 14. Feature Tools

第一阶段至少：

```text
extrude
cut_extrude
revolve
revolved_cut
fillet
chamfer
shell
draft
hole
mirror
linear_pattern
circular_pattern
```

第二阶段：

```text
sweep
loft
boundary
rib
wrap
dome
split
combine
move_copy_body
```

---

# 15. Reference Geometry / Body Tools

Reference Geometry：

```text
create_plane
create_axis
create_point
create_coordinate_system
list_planes
list_axes
list_reference_geometry
```

Body：

```text
list_bodies
get_body_info
rename_body
hide_body
show_body
get_body_volume
get_body_area
get_body_bounding_box
combine_bodies
split_body
```

所有 multibody Feature 必须明确：

```text
scope_bodies
expected_body_count
expected_merge_bodies
```

不能依赖当前 UI selection 猜测。

---

# 16. Assembly / Mate Tools

Assembly：

```text
create_assembly
insert_component
replace_component
remove_component
suppress_component
unsuppress_component
fix_component
float_component
list_components
get_component_transform
move_component
```

Mate：

```text
coincident
concentric
distance
angle
parallel
perpendicular
tangent
lock
width
gear
```

并提供：

```text
add_mate
delete_mate
list_mates
get_mate_status
find_broken_mates
```

成功必须验证 rebuild、mate status、component transform 与 remaining DOF。

---

# 17. Drawing Tools

第二阶段加入：

```text
new_drawing
insert_model_view
insert_projected_view
insert_section_view
insert_detail_view
add_dimension_to_drawing
add_note
add_balloon
add_center_mark
add_centerline
insert_bom
update_bom
export_pdf
export_dxf
```

---

# 18. Properties / Material / Configurations / Equations

Properties：

```text
get_custom_properties
set_custom_property
delete_custom_property
get_configuration_properties
set_configuration_property
```

推荐标准字段：PartNumber、Description、Material、Revision、Designer、Project、Mass、ManufacturingProcess。

Material：

```text
list_materials
get_material
set_material
```

Configurations：

```text
list_configurations
create_configuration
delete_configuration
activate_configuration
get_configuration_dimensions
set_configuration_dimension
```

优先 Configuration / Equation / Design Table，不要为每个尺寸变化复制独立零件。

Equation：

```text
list_equations
add_equation
set_equation
delete_equation
rebuild
```

推荐语义变量：WIDTH、HEIGHT、THICKNESS、HOLE_D、PITCH、FILLET_R。

---

# 19. Measurement / Probe

```text
measure_distance
measure_angle
measure_radius
measure_diameter
measure_area
measure_volume
get_bounding_box
get_mass_properties
```

所有结果必须包含单位和 tolerance。

---

# 20. Verification Engine

这是整个工程最重要的模块之一。每次操作至少需要一种独立验证方式。

## 20.1 Rebuild Verification

检查 ForceRebuild、rebuild status、feature errors、feature warnings。

## 20.2 Feature Tree Verification

比较 before tree / after tree。比如执行 extrude 后：

```text
feature_count +1
new_feature.type == extrude
new_feature not suppressed
```

## 20.3 Geometry Verification

创建 100 × 50 × 10 mm block 后验证：

```text
body_count == 1
bbox ~= [100,50,10]
volume ~= 50000 mm³
```

## 20.4 Dimension Verification

执行 WIDTH = 120 后验证：

```text
dimension readback == 120
rebuild success
bbox width == 120 ± tolerance
```

## 20.5 Hole Verification

验证 cylindrical face、diameter、axis location、body count、volume change。

## 20.6 Assembly Verification

验证 component exists、mate exists、mate solved、component transform、unexpected interference。

---

# 21. Screenshot Feedback

截图可以用于 Agent visual inspection、视角与明显异常检查，但：

> **截图属于辅助证据，不属于最终几何真值。**

正确判断顺序：

```text
API structural state
→ geometric measurement
→ rebuild status
→ screenshot
```

建议工具：

```text
capture_view
capture_isometric
capture_front
capture_top
capture_right
capture_section
```

---

# 22. 单位系统与 Tolerance

Agent-facing 默认：length=mm、angle=degree、mass=gram/kg。

SOLIDWORKS COM 内部通常使用 SI（长度 metre、角度 radian），统一转换必须集中在：

```text
utils/units.py
```

禁止每个 tool 自己手写 `value / 1000`。

统一 tolerance：

```yaml
geometry:
  length_abs_mm: 0.01
  angle_abs_deg: 0.01
  volume_relative: 0.001
  area_relative: 0.001
```

所有几何比较走 TolerancePolicy，禁止直接 `a == b`。

---

# 23. Transaction / Checkpoint / Rollback

复杂修改统一：

```text
begin_transaction
  ↓
checkpoint
  ↓
operation 1
  ↓
verify
  ↓
operation 2
  ↓
verify
  ↓
final rebuild
  ↓
final invariants
  ↓
commit
```

失败：rollback。

Checkpoint 至少两级：

### Logical checkpoint

记录 document、active configuration、feature tree hash、dimension values、body metrics。

### Physical checkpoint

必要时保存临时 SLDPRT/SLDASM：

```text
checkpoints/
  task_<uuid>/
    before.sldprt
    state_before.json
    state_after.json
```

---

# 24. Idempotency / Semantic Naming

Agent 很可能重复调用，所以 `set_dimension WIDTH 100` 重复执行不能产生新 Feature。

创建型工具尽可能提供：

```text
operation_id
semantic_name
if_exists
```

例如：

```json
{
  "name": "MountHole_A",
  "diameter_mm": 6,
  "if_exists": "update"
}
```

AI 创建对象推荐使用：

```text
BaseProfile
BaseThickness
MotorMountHole
BearingPocket
OuterFillet
```

而不是只依赖 Sketch17、Boss-Extrude8。

---

# 25. Modal Dialog 防护

执行前：

```text
modal_preflight
```

执行中：operation-scoped watchdog。

禁止看到弹窗就自动点 Yes。

未知弹窗：

```text
STOP
return diagnostic
human inspection required
```

只有明确识别且白名单化的对话框才允许自动处理。

---

# 26. Save Safety / 文件覆盖

新文档第一次 mutation 前二选一：

```text
absolute save_path
```

或：

```text
allow_unsaved_document=true
```

默认 `allow_unsaved_document=false`。

禁止 Agent 在用户真实原文件上无 checkpoint 地试错。

文件覆盖默认：

```text
overwrite = false
```

如果文件已存在则 FAIL，除非用户或 policy 明确 `overwrite=true`。

---

# 27. Export Tools

```text
export_step
export_iges
export_stl
export_parasolid
export_dxf
export_dwg
export_pdf
export_image
```

导出后验证：file exists、file size > minimum、timestamp updated；关键格式可选 re-open / parse。

---

# 28. 日志与 Diagnostic Bundle

每个操作输出结构化日志：

```json
{
  "task_id": "...",
  "transaction_id": "...",
  "tool": "extrude",
  "document": "...",
  "duration_ms": 531,
  "arguments": {},
  "api_result": {},
  "verification": {},
  "status": "success"
}
```

日志级别：INFO、WARNING、ERROR、CAD_TRACE、VERIFY、RECOVERY。

失败时生成：

```text
diagnostics/
  <task-id>/
    error.json
    environment.json
    feature_tree.json
    dimensions.json
    selection.json
    rebuild.json
    screenshot.png
    recent.log
```

这样 Agent 才能基于证据修复，而不是看到一个 COMException 就乱试。

---

# 29. Tool Result Schema

成功：

```json
{
  "success": true,
  "changed": true,
  "tool": "set_dimension",
  "target": "WIDTH",
  "result": {},
  "verification": {
    "passed": true,
    "checks": []
  },
  "warnings": [],
  "artifacts": [],
  "recovery": null
}
```

失败：

```json
{
  "success": false,
  "changed": false,
  "error": {
    "type": "GeometryVerificationError",
    "message": "...",
    "recoverable": true
  },
  "verification": {
    "passed": false
  },
  "recovery": {
    "checkpoint_restored": true
  }
}
```

---

# 30. Agent 执行模型与 CAD Plan

LLM 不应该盲目连续调用几十个低级 CAD 命令。

推荐：

```text
User Intent
   ↓
Inspect Current Model
   ↓
Create Plan
   ↓
Validate Plan
   ↓
Transaction
   ↓
Execute Small Step
   ↓
Readback
   ↓
Verify
   ↓
Next Step
```

Plan 示例：

```json
{
  "goal": "create motor mounting plate",
  "units": "mm",
  "expected_final_state": {
    "body_count": 1,
    "bbox": [100, 80, 5]
  },
  "steps": [
    {"id": "base", "operation": "create_parametric_rectangle"},
    {"id": "extrude", "operation": "extrude"},
    {"id": "holes", "operation": "create_hole_pattern"}
  ]
}
```

每步可定义 precondition、postcondition、rollback strategy、budget。

---

# 31. 不允许无限重试

任何 recovery 都必须有限，例如：

```text
max_retries = 2
```

失败两次后 STOP 并生成 diagnostic bundle。

---

# 32. 版本与多语言兼容

支持目标：SOLIDWORKS 2025 / 2026。

版本差异统一封装到：

```text
compatibility/
```

不要让 `if sw_version == ...` 散布所有业务模块。

不要依赖 UI 文本 `Front Plane`、`Top Plane`、`Right Plane`、`Sketch1`；应使用 logical alias、feature type、tree position、persistent reference。

MCP 对外统一：

```text
plane="front"
```

Adapter 自己解析实际本地化名称。

---

# 33. 安全权限层

### Read

```text
inspect
measure
list
capture
```

### Safe Write

```text
dimension modification
feature creation
mate creation
```

### Destructive

```text
delete feature
delete component
overwrite file
close without save
```

Destructive 操作必须显式授权，例如 `confirm_destructive=true`。

生产 Tool Registry 不允许默认注册 run_macro_code、run_vba、run_python、run_powershell、run_csharp。调试需要时放在 `developer_mode=true` 后面。

---

# 34. 第一阶段 MVP

第一阶段不要追求“SOLIDWORKS 所有 API”。完成以下闭环即验收：

1. 连接 SOLIDWORKS。
2. 新建 Part。
3. Front Plane 建 Sketch。
4. Rectangle。
5. 添加 width / height dimension。
6. 检查 sketch DOF。
7. Extrude。
8. Rebuild。
9. 测量 bounding box。
10. 创建 hole。
11. Cut Through All。
12. 再测量。
13. 修改 width 参数。
14. Rebuild。
15. 验证实体宽度变化。
16. 保存 SLDPRT。
17. 导出 STEP。
18. 获取 isometric screenshot。
19. 自动生成 operation report。
20. 故意制造失败并验证 rollback。

---

# 35. MVP Golden Model

固定测试：

```text
Plate
100 × 60 × 8 mm

4 holes
Ø6 mm

hole centres
±40 mm X
±20 mm Y

outer fillet
R3
```

验收：

```text
body_count = 1
bbox = 100 × 60 × 8
hole_count = 4
hole_diameter = 6
fillet = 3
rebuild_errors = 0
```

修改：

```text
WIDTH 100 → 120
```

必须验证：

```text
bbox_x = 120
hole pattern still valid
body_count still 1
rebuild_errors = 0
```

---

# 36. Assembly Golden Model

第二个测试：

```text
BasePlate
Shaft
Bearing
```

装配：

```text
Base fixed
Bearing mounted
Shaft concentric
```

验证 component_count、mate_count、mate_status、shaft axis、remaining DOF、interference。

---

# 37. 测试分层

```text
Level 1  Pure unit tests
Level 2  Mock COM tests
Level 3  Windows COM integration
Level 4  Live SolidWorks geometry tests
Level 5  Agent end-to-end task tests
```

普通 CI 跑 unit/schema/plan/unit conversion/mock COM；真实 SolidWorks integration test 在专用 Windows runner 或本机执行。

任何修改不能破坏 golden models。

---

# 38. Agent Benchmark

不要只测 tool call success rate，要测最终 CAD correctness。

指标：

```text
Task success
Geometry correctness
Parametric edit survival
Rebuild success
Rollback success
Average tool calls
Average retries
Unknown modal count
Manual intervention count
```

评价分“表面质量”和“核心成功率”，核心成功率优先：尺寸、约束、参数修改、rebuild、mate、导出与恢复能力才是关键。

---

# 39. 性能与 Cache

避免每个小操作都 full model serialize、full screenshot、full feature tree。

区分：

```text
每 step：fast verification
checkpoint：deep verification
final：full verification
```

允许 cache：capabilities、version、template paths、material library metadata、稳定 feature metadata。

不应长时间 cache：current selection、active document、face IDs、current transforms。

建议生成 ModelStateHash，基于 document、configuration、feature tree、key dimensions、body count、bbox、volume。

---

# 40. Human-in-the-Loop

以下情况停止自动化：

```text
unknown modal dialog
corrupted document
unexpected rebuild cascade
ambiguous entity selection
destructive overwrite without permission
massive feature deletion
external reference missing
```

返回 `human_action_required`。

如果用户说“把那个孔改成 8mm”而存在多个同类孔，不要随机选；先列候选对象，只有能根据上下文唯一定位时才继续。

---

# 41. Tool 粒度

不应该全是低级 `select/click/call`，也不能只有 `make_me_a_gearbox()`。

推荐两层：

### Primitive Tools

```text
sketch_line
add_dimension
extrude
add_mate
```

### Verified Workflows

```text
create_parametric_plate
create_hole_pattern
create_shaft
create_mounting_boss
insert_and_mate_component
```

高级 workflow 仍由可验证 primitive 组成。

---

# 42. Future 模块

## 42.1 机械设计知识层

CAD 控制稳定后再增加 `design_rules/`，例如 bearing fits、shaft tolerances、bolt clearance、thread standards、sheet metal bend rules、minimum wall thickness、3D print/CNC rules。

不要一开始把“控制 SOLIDWORKS”和“机械工程推理”混成同一模块。

## 42.2 标准件

优先复用 SOLIDWORKS Toolbox，不自己重新生成所有 ISO bolts、nuts、washers、bearings、profiles。

## 42.3 Simulation

后期独立 `simulation_adapter/`，处理 study、material、fixture、load、mesh、run、result extraction。

## 42.4 PDM

后期独立 `pdm_adapter/`，CAD Core 不依赖 PDM。

---

# 43. 开发阶段

## Phase 0 — Baseline

```text
Fork czuryk/SolidworksMCP
↓
不改代码
↓
安装依赖
↓
启动 SolidWorks
↓
跑 tests
↓
跑官方 example
↓
记录 baseline
```

没有通过 baseline，不允许进入 Phase 1。

## Phase 1 — Stabilize Core

COM session、STA owner、unit conversion、document identity、logging、error schema、modal guard。

## Phase 2 — Verification

加入 rebuild verification、feature tree verification、bbox、volume、dimension readback、body count。目标是每个 mutation 都有至少一个 postcondition。

## Phase 3 — Parametric Modeling

完善 dimensions、constraints、equations、fully-defined sketch、semantic names。

## Phase 4 — Assembly

components、transforms、mates、DOF、interference。

## Phase 5 — Drawing / Export

drawing、BOM、PDF、DXF、STEP。

## Phase 6 — Agent Orchestration

CAD Plan、transaction、checkpoint、rollback、retry、budget。

## Phase 7 — UX

可选 Tray Hub、Task Panel、SolidWorks Add-in UI、operation history、approval。

---

# 44. 每阶段开发方法

固定流程：

```text
1. 定义目标
2. 搜索现成实现
3. 找决定性技术约束
4. 建立 baseline
5. 最小修改
6. 单元测试
7. Live SolidWorks test
8. 验证输出
9. Checkpoint / commit
10. 下一模块
```

---

# 45. Git / Agent 修改规则

一个 commit 只完成一个逻辑变化，例如：

```text
feat: add verified dimension update
test: add bounding-box regression
fix: restore COM preference after dimension call
```

禁止 `update everything`。

Codex / Claude Code 必须：

1. 先搜索。
2. 再阅读。
3. 列出复用点。
4. 优先 patch。
5. 不做无关重构。
6. 不删除测试来让 CI 通过。
7. 不吞掉失败。
8. 不使用 broad `except Exception: pass`。
9. 每项 CAD mutation 新增验证。
10. 每次修改后跑相关 tests。

---

# 46. AGENTS.md 推荐规则

项目根目录应创建 `AGENTS.md`，至少包含：

```markdown
# SolidWorks Control Agent Rules

- Reuse before implementing.
- Read before writing.
- Do not replace existing working CAD logic without evidence.
- Prefer SOLIDWORKS documented API.
- Never use mouse automation where COM API exists.
- Keep COM access on the designated STA owner.
- Every mutation requires readback and verification.
- A successful HRESULT/API return is not sufficient evidence.
- Preserve units at API boundaries.
- Preserve compatibility with supported SOLIDWORKS versions.
- Unknown modal dialogs must stop execution.
- Never silently overwrite user CAD files.
- Always run relevant tests after changes.
- Do not delete tests to make a change pass.
- Keep changes scoped and reversible.
```

---

# 47. 给 Codex / Claude Code 的前三条任务

## Task 1 — Baseline Audit

```text
Do not implement new CAD features yet.

First audit the existing repository.

1. Read README, configuration, MCP server, tool registry,
   automation layer, transaction/checkpoint code and tests.
2. Map the complete call path:
   MCP client -> tool -> orchestration -> COM -> SolidWorks.
3. Identify all places that mutate CAD state.
4. Identify which mutations already perform readback verification.
5. Run the existing test suite without changing production code.
6. Produce BASELINE_REPORT.md.
7. Do not refactor anything until the baseline is complete.
```

## Task 2 — Verified Mutation Contract

```text
Implement a verified mutation contract without rewriting existing tools.

Every CAD-changing tool must eventually expose:
- execution result
- rebuild result
- structured readback
- postcondition checks
- warnings
- recovery/checkpoint state

Start with set_dimension only.
Do not generalize prematurely.
Add tests.
Run the live SolidWorks acceptance case.
```

## Task 3 — Golden Workflow

```text
Build one full end-to-end golden workflow:

100 x 60 x 8 mm parametric plate
4 x Ø6 mounting holes
R3 external fillet

Requirements:
- semantic dimensions
- fully constrained sketch where practical
- verified extrusion
- verified hole geometry
- verified fillet
- zero rebuild errors
- STEP export
- screenshot artifact
- operation report
- change WIDTH 100 -> 120 and verify the model remains valid
```

---

# 48. Definition of Done

一个 tool 只有满足以下条件才算完成：

```text
[ ] schema defined
[ ] input validation
[ ] unit handling
[ ] precondition
[ ] COM implementation
[ ] rebuild handling
[ ] structured readback
[ ] postcondition
[ ] error mapping
[ ] logging
[ ] unit tests
[ ] live test
[ ] rollback behavior considered
[ ] documentation
```

---

# 49. 整体工程验收标准

工程达到 v1.0 时至少满足：

```text
≥ 95% golden task pass rate
0 silent file overwrite
0 unbounded retry loops
0 cross-thread COM calls
all production mutations verified
all destructive operations explicit
all known unit conversions centralized
known modal dialogs guarded
unknown modal dialogs fail safe
SOLIDWORKS 2025 acceptance test
SOLIDWORKS 2026 acceptance test
```

并且：

> **AI 创建的模型必须可以继续手动编辑。**

不接受只有最终 mesh 或固定几何、完全失去参数化能力的结果。

---

# 50. 最终推荐技术栈

主路线：

```text
Python 3.11+
MCP Python SDK / FastMCP-compatible server
pywin32
SOLIDWORKS COM API
pytest / unittest
structured schemas
structured JSON logs
```

如果后续需要更深度 SOLIDWORKS 内部 UI 集成：

```text
C# .NET Add-in
SOLIDWORKS API SDK
```

推荐最终结构：

```text
AI / MCP
   ↓
Python Orchestrator
   ↓
SolidWorks Session Hub
   ↓
COM API
   ↓
SOLIDWORKS
```

必要时增加 Thin C# Companion Add-in，而不是推倒重写。

---

# 51. 为什么暂时不直接改成纯 C# Add-in

官方 C# Add-in 很强，但本工程 AI 控制入口是 MCP，而 Python 主底座已经存在成熟开源实现。

依照本项目最高原则：

> **先复用已经存在的 SolidWorks MCP，而不是为了技术洁癖重新用 C# 写一遍。**

只有以下情况才添加 C# Add-in：

- Python COM 存在无法稳定解决的接口问题。
- 需要 SOLIDWORKS 内部 Task Pane。
- 需要更稳定的事件订阅。
- 需要进程内高性能调用。
- 某 API 仅在 Add-in 环境表现可靠。

采用：

```text
Python MCP Orchestrator
+
Thin C# Companion Add-in
```

---

# 52. 当前结论

本项目不从零开始。

直接路线：

```text
czuryk/SolidworksMCP
        ↓ Fork
Baseline tests
        ↓
保留现成 COM / MCP / transaction / verification
        ↓
补强 STA Hub
        ↓
补强 typed tool schema
        ↓
补强 readback / invariant / rollback
        ↓
参考 Slacker-LLC 工具覆盖
        ↓
参考 just1step Hub architecture
        ↓
Golden CAD benchmark
        ↓
Assembly / Drawing
        ↓
Production
```

这是本工程默认架构，后续修改不得违反“成熟能力优先复用”的总原则。

---

# 53. 参考资料

## SOLIDWORKS 官方

- SOLIDWORKS API Help 2026  
  https://help.solidworks.com/2026/english/SolidWorks/sldworks/c_solidworks_api.htm

- SOLIDWORKS API Getting Started Overview 2026  
  https://help.solidworks.com/2026/english/api/sldworksapiprogguide/GettingStarted/SolidWorks_API_Getting_Started_Overview.htm

- COM vs Dispatch  
  https://help.solidworks.com/2026/english/api/sldworksapiprogguide/Overview/COM_vs_Dispatch.htm

## 现成项目

- 主底座  
  https://github.com/czuryk/SolidworksMCP

- 工具覆盖参考  
  https://github.com/Slacker-LLC/solidworks-mcp

- Hub / Proxy / STA 架构参考  
  https://github.com/just1step/solidworks-mcp

- 轻量 COM 实现参考  
  https://github.com/Christancho-co/solidworks-mcp

---

# 54. 一句话执行规则

> **先检查 SOLIDWORKS 官方 API 和现成开源实现；能调用就调用，能移植就移植，只有没有成熟实现时才写最小新代码；任何 CAD 修改必须经过回读、几何验证和可恢复 checkpoint。**
