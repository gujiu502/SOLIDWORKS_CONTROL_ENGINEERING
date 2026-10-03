# 参数修改与恢复验收示例

![四孔圆角板](isometric.png)

100×60×8 mm、四个Ø6安装孔、四角R3的原生零件，通过驱动尺寸修改为120 mm宽。
刻意给出错误几何后置条件后，恢复旧尺寸并通过原生回读。

[初始原生零件](Plate100.SLDPRT) · [最终原生零件](Plate120.SLDPRT) ·
[STEP](Plate120.step) · [STL](PlateBody.stl) · [验收说明](../../docs/MVP_ACCEPTANCE.md)

JSON文件为实际验收证据，包含原机器的运行路径与时间。
重新生成会在本地artifacts/中建立新的UUID输出，原成品和恢复副本不会被覆盖。
