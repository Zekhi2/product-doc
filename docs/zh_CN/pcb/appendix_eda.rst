附录 A：三款 EDA 工具操作对照表
===============================

下表按工作流顺序整理嘉立创 EDA（专业版）、Altium Designer 24、KiCad 8 的常见操作入口。快捷键以各软件默认设置为准，可在设置中自定义。

工程与元件库
------------

.. list-table:: 工程与元件库操作对照
   :header-rows: 1
   :widths: 16 28 28 28

   * - 操作
     - 嘉立创 EDA（专业版）
     - Altium Designer
     - KiCad 8
   * - 新建工程
     - 文件 → 新建 → 工程
     - File → New → Project
     - File → New Project
   * - 搜索元件
     - 左侧元件库面板（Shift + F）
     - Components 面板搜索
     - 原理图按 A 打开符号选择器
   * - 放置元件
     - 放置 → 元件
     - Place → Part（P, P）
     - 添加符号（A）
   * - 自建符号 / 封装
     - 库 → 新建符号 / 封装
     - File → New → SchLib / PcbLib
     - File → New → Symbol / Footprint 库
   * - 3D 模型关联
     - 封装编辑器内设置 3D 模型
     - 封装编辑器 3D Body
     - 封装编辑器 3D 模型（STEP / WRL）

原理图绘制
----------

.. list-table:: 原理图绘制操作对照
   :header-rows: 1
   :widths: 16 28 28 28

   * - 操作
     - 嘉立创 EDA（专业版）
     - Altium Designer
     - KiCad 8
   * - 放置导线
     - 放置 → 导线（W）
     - Place → Wire（P, W）
     - 添加导线（W）
   * - 网络标签
     - 放置 → 网络标签（N）
     - Place → Net Label（P, N）
     - 添加网络标签（L）
   * - 电源 / 地符号
     - 放置 → 电源端口
     - Place → Power Port（P, O）
     - 添加电源符号（P）
   * - 悬空脚处理
     - 放置 → 不连接标志
     - Place → Directives → No ERC
     - 添加不连接标志（Q）
   * - 电气规则检查
     - 设计 → 检查 ERC
     - Project → Validate PCB Project
     - 检查 → 电气规则检查

PCB 设计
--------

.. list-table:: PCB 设计操作对照
   :header-rows: 1
   :widths: 16 28 28 28

   * - 操作
     - 嘉立创 EDA（专业版）
     - Altium Designer
     - KiCad 8
   * - 原理图转 PCB
     - 设计 → 原理图转 PCB
     - Design → Update PCB Document（D, U）
     - Tools → Update PCB from Schematic（F8）
   * - 交互式布线
     - 布线菜单 → 交互式布线
     - Route → Interactive Routing（P, T）
     - 布线（X）
   * - 放置过孔
     - 放置 → 过孔（布线中切换）
     - Place → Via（P, V），布线中按 2
     - 布线中按 V 放置过孔
   * - 铺铜（覆铜）
     - 放置 → 铺铜区域（选网络）
     - Place → Polygon Pour（P, G）
     - 添加填充区（B）
   * - 设计规则检查
     - 设计 → 检查 DRC
     - Tools → Design Rule Check（T, D）
     - 检查 → 设计规则检查
   * - 3D 视图
     - 视图 → 3D 视图
     - 数字键 3 切换 3D 模式
     - View → 3D Viewer（Alt + 3）

生产与输出文件
--------------

.. list-table:: 生产与输出文件对照
   :header-rows: 1
   :widths: 18 28 27 27

   * - 输出物
     - 嘉立创 EDA（专业版）
     - Altium Designer
     - KiCad 8
   * - Gerber（含钻孔）
     - 文件 → 导出 → PCB 制造文件；或文件 → PCB 制板一键下单
     - File → Fabrication Outputs → Gerber Files
     - File → Fabrication Outputs → Gerbers
   * - BOM 表
     - 文件 → 导出 → BOM 表（可关联立创商城）
     - Reports → Bill of Materials
     - Tools → Bill of Materials
   * - 贴片坐标文件
     - 文件 → 导出 → 坐标文件（SMT 用）
     - File → Assembly Outputs → Pick and Place
     - File → Fabrication Outputs → Pos 文件
   * - 3D 模型（STEP）
     - 文件 → 导出 → 3D 模型（STEP）
     - File → Export → STEP 3D
     - File → Export → STEP
