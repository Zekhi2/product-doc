PCB & 3D Printing: From Schematic to Finished Product
=====================================================

本章讲解自制一块 PCB 并把它做成成品的完整流程：从需求分析与主控选型开始，依次完成原理图设计、PCB 布局布线、生产文件导出与下单打样、元器件采购与焊接、Fusion 360 外壳设计，最后通过装配测试验证功能并规划迭代改版。全流程以嘉立创 EDA（专业版）为主线工具，Altium Designer 与 KiCad 的常见操作对照见附录 A，分阶段检查清单见附录 B。

.. list-table::
   :header-rows: 1
   :widths: 20 26 54

   * - 环节
     - 工具
     - 说明
   * - 原理图 / PCB 设计
     - 嘉立创 EDA（专业版）
     - 主线工具；元件库与立创商城 SKU 绑定，支持一键下单
   * - 备选 EDA
     - Altium Designer / KiCad
     - 行业主流与开源代表，操作对照见附录 A
   * - 外壳设计
     - Fusion 360
     - 导入 PCB 的 STEP 模型建模外壳，配合 3D 打印 / CNC
   * - PCB 制造
     - 嘉立创打样
     - 小尺寸 1 至 6 层可免费打样，高多层付费
   * - 元器件采购
     - 立创商城
     - BOM 智能配单，与嘉立创 EDA 原理图直接关联
   * - 贴片焊接
     - 嘉立创 SMT / 手焊
     - 经济型、标准型贴片产线，或电烙铁 + 热风枪手工焊接

.. note::

   **阅读约定**：文中菜单位置以嘉立创 EDA 专业版、Altium Designer 24、KiCad 8 为例，不同版本入口名称可能略有差异；价格、交期与工艺能力等商务、工艺信息以厂商官网实时公布为准。

.. toctree::
   :maxdepth: 2

   overview
   requirement
   schematic
   layout
   fabrication
   assembly
   enclosure
   testing
   appendix_eda
   appendix_checklist
