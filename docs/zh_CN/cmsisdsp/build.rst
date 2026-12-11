.. _sec-build:

集成与构建
==========

CMSIS-DSP 的源码是纯 C，可直接把 ``Source/`` 下需要的 ``.c`` 加入工程编译，也可预先编译成静态库。构建的关键在于按目标内核设置正确的编译宏，让源码选中对应的优化路径。

集成方式
--------

最简单的集成是直接包含源码：

.. code-block:: c
   :caption: 应用代码示例

   #include "arm_math.h"

   int main(void)
   {
       float32_t a[4] = {1, 2, 3, 4};
       float32_t b[4] = {5, 6, 7, 8};
       float32_t dst[4];
       arm_add_f32(a, b, dst, 4);
       return 0;
   }

编译时把 ``Include/`` 加入头文件搜索路径，并把用到的 ``Source/<族>/<算法>.c`` 加入源文件列表。每个内核一个 ``.c``，可以只编译实际用到的函数，从而减小代码体积。目录中的 ``<函数族>.c``（如 ``BasicMathFunctions.c``）是聚合文件，用 ``#include`` 把该族所有实现汇总成一个编译单元，适合一次性编译整族。

构建宏
------

.. list-table:: 常用构建宏
   :header-rows: 1
   :widths: 38 62

   * - 宏
     - 作用
   * - ``ARM_MATH_DSP``
     - 启用 Cortex-M 的 DSP 扩展指令（SMLAL、QADD 等）
   * - ``ARM_MATH_MVEI`` / ``ARM_MATH_MVEF``
     - 启用 Helium 整数 / 浮点向量扩展（Cortex-M55/M85）
   * - ``ARM_MATH_NEON``
     - 启用 Cortex-A 的 Neon 向量扩展
   * - ``ARM_MATH_LOOPUNROLL``
     - 允许标量路径做循环展开，一次处理 4 个元素
   * - ``ARM_MATH_AUTOVECTORIZE``
     - 关闭手写 SIMD 内核，交给编译器自动向量化
   * - ``ARM_MATH_L1_CACHE_SIZE`` 等
     - 声明各级缓存大小，供 NEON 路径分块使用

这些宏决定源码里条件编译走哪条分支。若宏与目标内核不匹配，最常见的症状是编译报「未定义的 intrinsic」，或链接时找不到 ``arm_xxx_*`` 符号——后者通常是因为忘了把对应 ``.c`` 加入工程。

浮点 ABI
--------

Cortex-M4/M7 等带 FPU 的内核还需配合编译器的浮点 ABI 选项。使用硬件 FPU 时应启用 ``-mfpu=fpv4-sp-d16 -mfloat-abi=hard``（以 M4 为例），使 ``float32_t`` 走硬件指令。若与库预编译版本的 ABI 不一致，会出现链接错误或运行期 HardFault。

半精度支持
----------

f16 系列函数需要工具链支持 ``__fp16`` 类型。CMSIS-DSP 通过 ``arm_math_types_f16.h`` 与 ``dsp/*_f16.h`` 声明这些接口，对应源码在 ``Source/`` 各族的 ``*_f16.c`` 中。若编译器不支持半精度，应把这些文件排除出构建。

中文注释与编码
--------------

本仓库的核心源码已加入中文注释，全部以 UTF-8 编码保存。在 Windows 简体中文环境（GBK 代码页）用 MSVC 编译时，建议加 ``/utf-8`` 参数：

.. code-block:: text

   cl /utf-8 ...

否则 MSVC 会对含中文的源文件报 C4819 警告。该警告不影响代码语义，但加上 ``/utf-8`` 可让编译输出保持干净。GCC / Clang 默认按 UTF-8 处理源文件，无需额外参数。

移植检查清单
------------

.. list-table:: 移植检查项
   :header-rows: 1
   :widths: 10 90

   * - 序号
     - 检查项
   * - 1
     - 确认目标内核与 ``ARM_MATH_*`` 宏匹配（DSP / MVE / Neon / 标量）
   * - 2
     - 确认浮点 ABI 与编译器选项一致（硬浮点 / 软浮点）
   * - 3
     - 确认状态缓冲区长度满足函数注释要求（如 FIR 的 ``numTaps + blockSize - 1``）
   * - 4
     - 检查所有返回 ``arm_status`` 的函数调用是否检查了错误码
   * - 5
     - FFT / 滤波器实例是否已完成初始化，且使用了正确的预置实例或已填充旋转因子

.. note::

   源码中的中文注释只影响编辑器显示与警告级别，不参与编译产物。若在某些旧工具链下出现编码警告，可暂时关闭对应源文件的中文注释，或统一用 ``/utf-8`` 编译选项。
