# 圆弧座支架：参考图与模型

| 原始参考图 | SOLIDWORKS 实际建模预览 |
| --- | --- |
| ![原始支架图](reference.jpg) | ![完成模型](model-isometric.png) |

参考图由用户提供；模型预览直接从 SOLIDWORKS 导出。
原图仅360×270像素，部分标注无法辨认。因此以下尺寸为本次估算值，
用于外形复现和后续编辑，不能据此认定原图的制造尺寸已经准确识别。

| 项目 | 模型尺寸 / mm |
| --- | ---: |
| 底座宽度、前后长度、总高度 | 77、50、38 |
| 底座厚度 | 8 |
| 外圆弧、底部半圆槽 | R22、R14 |
| 四个底座安装孔 | Ø8；中心X=±30，Z=12.5、37.5 |
| 耳板圆顶半径、厚度、孔径 | R8、8、Ø8 |
| 耳板孔中心高度 | 30 |
| 底座外角圆角 | R4 |
| 顶部凹槽 | 18×12，底面高度16 |

## 文件与验证

- [SaddleBracket.SLDPRT](SaddleBracket.SLDPRT)：可编辑原生特征树。
- [SaddleBracket.step](SaddleBracket.step)：通用实体交换格式。
- [BracketBody.stl](BracketBody.stl)：网格导出。
- [正视图](model-front.png)。
- [验证摘要与SHA-256](verification.json)、[上游155项测试记录](upstream-tests.txt)。

保存后重新打开交付零件，检查单一实体、无重建错误和77×38×50 mm精确范围。
原生圆柱面参数确认四个底座孔、耳板孔与R14半圆通槽；
原生平面参数确认凹槽底面高度16 mm、面积216 mm²。
STEP含1个实体及1个闭合壳；STL含1304个三角面。
完整逐步结果、失败尝试和恢复副本保留于本机artifacts/。

## 重新生成

先按根目录README安装环境，并确认交互式SOLIDWORKS可以正常启动。
在项目根目录的PowerShell依次运行：

```powershell
.\.venv\Scripts\python.exe scripts\bracket_from_reference.py --phase base
# 将首条命令打印的RUN_ID填入变量
$bracketRunId = '首条命令输出的UUID'
.\.venv\Scripts\python.exe scripts\bracket_from_reference.py --phase details --run-id $bracketRunId
.\.venv\Scripts\python.exe scripts\bracket_from_reference.py --phase finish --run-id $bracketRunId
.\.venv\Scripts\python.exe scripts\finalize_bracket.py $bracketRunId
```

每次生成使用独立输出目录。收尾脚本只关闭本次模型文档，并仅在运行报告确认
PID、启动时间和可执行路径匹配、没有其他打开文档时退出任务启动的CAD进程。
原本已打开的SOLIDWORKS进程保留；未知弹窗停止自动执行并要求人工处理。
