.. _sec-overview:

设计与数据类型
==============

CMSIS-DSP 的全部设计都围绕一个目标展开：在资源受限的 MCU 上，用同一套 API 获得尽可能高的运算吞吐。为达成这一点，它把「数据怎么表示」「内核怎么写」两件事彻底分开——数据类型层只定义数值格式与实例结构，算法层则针对每种架构写多个实现版本，由编译宏在预处理期选定。理解这条分层，是读懂任何一份源码的前提。

源码目录布局
------------

库的根目录里，与使用者直接相关的只有 ``Include/`` 与 ``Source/`` 两处：

.. list-table:: 核心目录
   :header-rows: 1
   :widths: 24 76

   * - 目录
     - 作用
   * - ``Include/``
     - 公共头文件。``arm_math.h`` 是总入口，``arm_math_types.h`` 定义数据类型，``arm_math_memory.h`` 提供 SIMD 内存辅助，``dsp/`` 下按函数族分文件声明 API
   * - ``Source/``
     - 实现源码。按函数族分子目录（如 ``BasicMathFunctions/``、``TransformFunctions/``），每个算法通常一个 ``.c`` 文件
   * - ``Include/dsp/`` 与 ``Source/<族>/``
     - 二者一一对应；头文件里的一个函数声明，在源文件里往往有 MVE、Neon、标量三份实现

``arm_math.h`` 本身不含任何算法，它按依赖顺序把类型头、内存头与 15 个函数族头包含进来。因此应用代码只写 ``#include "arm_math.h"`` 就能调用全库 API。

数据类型
--------

库的数值类型集中在 ``arm_math_types.h``，分为定点与浮点两大家族。

.. list-table:: 标量数据类型
   :header-rows: 1
   :widths: 20 19 61

   * - 类型
     - 底层 C 类型
     - 含义
   * - ``q7_t``
     - ``int8_t``
     - 1.7 定点，取值范围 [-1, 1)，精度 2^-7
   * - ``q15_t``
     - ``int16_t``
     - 1.15 定点，定点路径最常用的格式，精度 2^-15
   * - ``q31_t``
     - ``int32_t``
     - 1.31 定点，精度最高的常用定点格式
   * - ``q63_t``
     - ``int64_t``
     - 1.63 定点，主要作乘累加累加器，防止中间结果溢出
   * - ``float32_t``
     - ``float``
     - 单精度浮点，Cortex-M FPU 与 Cortex-A Neon 上的默认选择
   * - ``float64_t``
     - ``double``
     - 双精度浮点，用于高精度场合

后缀 ``q15``、``f32`` 等直接写在函数名末尾，例如 ``arm_add_q15`` ``arm_add_f32`` 分别表示处理 Q15 与 f32 的向量加法。同一算法的不同数据类型版本在源码里是彼此独立的 ``.c`` 文件，而非同一份代码的宏展开。

.. note::

   定点数的取值范围是 [-1, 1)：最大值对应 ``0x7FFF``（Q15），最小负值对应 ``0x8000``。所有定点乘法的结果都需要左移一位并做饱和处理，才能回到原来的 Q 格式；库内通过 ``__SSAT`` 等内联函数完成这一步。

数值范围宏
----------

头文件为每种类型成对定义了最大值与绝对最大值，供饱和运算与边界检查复用：

.. code-block:: c
   :caption: arm_math_types.h 中的范围宏

   #define Q31_MAX   ((q31_t)(0x7FFFFFFFL))
   #define Q15_MAX   ((q15_t)(0x7FFF))
   #define Q7_MAX    ((q7_t)(0x7F))
   #define Q31_MIN   ((q31_t)(0x80000000L))
   #define Q15_MIN   ((q15_t)(0x8000))
   #define Q7_MIN    ((q7_t)(0x80))

注意 ``*_MIN`` 是负数最小值，而 ``*_ABSMIN`` 是绝对值下界 0。写饱和逻辑时不要混用这两组宏。

错误码
------

返回 ``arm_status`` 的函数用统一的错误码表示结果：

.. c:enum:: arm_status

   .. c:enumerator:: ARM_MATH_SUCCESS

      0，操作成功。

   .. c:enumerator:: ARM_MATH_ARGUMENT_ERROR

      -1，一个或多个参数不合法。

   .. c:enumerator:: ARM_MATH_LENGTH_ERROR

      -2，数据缓冲区长度不正确。

   .. c:enumerator:: ARM_MATH_SIZE_MISMATCH

      -3，矩阵尺寸与运算不兼容，例如做 A×B 时 A 的列数不等于 B 的行数。

   .. c:enumerator:: ARM_MATH_NANINF

      -4，运算中产生了 NaN 或无穷大。

   .. c:enumerator:: ARM_MATH_SINGULAR

      -5，输入矩阵是奇异矩阵，无法求逆。

   .. c:enumerator:: ARM_MATH_TEST_FAILURE

      -6，测试失败。

   .. c:enumerator:: ARM_MATH_DECOMPOSITION_FAILURE

      -7，矩阵分解失败。

矩阵求逆、Cholesky 分解、FFT 初始化等会返回该类型；调用后应立即检查，不要把错误码当成正常结果继续参与运算。

实例结构体：全库的统一范式
--------------------------

几乎所有算法族都采用「实例结构体 + 处理函数」两段式：

.. code-block:: c
   :caption: 以矩阵为例的实例结构体

   typedef struct
   {
     uint16_t numRows;
     uint16_t numCols;
     float32_t *pData;
   } arm_matrix_instance_f32;

实例结构体保存三类信息：算法配置（如滤波器抽头数 ``numTaps``、FFT 长度 ``fftLen``）、系数指针（如滤波器 ``pCoeffs``、FFT 旋转因子 ``pTwiddle``）与状态缓冲区指针（如滤波器延迟线 ``pState``）。使用前必须先调用对应的 ``arm_xxx_init_*`` 函数填充这些字段，再由 ``arm_xxx_*`` 处理函数逐块喂入数据。

这种拆分带来的好处是状态显式、可重入：同一份算法代码可以同时服务多个滤波器实例，只要各自持有独立的实例结构体与状态缓冲区。代价则是调用方必须自己分配并维护状态缓冲区，其长度通常在函数注释中给出（例如 FIR 为 ``numTaps + blockSize - 1``）。

数据类型与架构标识
------------------

库内还定义了两组枚举供缓冲区尺寸查询函数使用：

.. code-block:: c

   typedef enum {
     ARM_MATH_F16 = 16, ARM_MATH_F32 = 32, ARM_MATH_F64 = 64,
     ARM_MATH_Q7  = 7,  ARM_MATH_Q15 = 15, ARM_MATH_Q31 = 31
   } arm_math_datatype;

   typedef enum {
     ARM_MATH_SCALAR_ARCH          = 1,
     ARM_MATH_DSP_EXTENSIONS_ARCH  = 2,
     ARM_MATH_HELIUM_ARCH          = 3,
     ARM_MATH_NEON_ARCH            = 4
   } arm_math_target_arch;

同一算法在不同数据类型、不同架构下需要的临时缓冲区大小不同。DTW 等需要大临时空间的函数提供 ``arm_xxx_buffer_size(datatype, arch, ...)`` 形式的查询接口，调用方按返回值分配即可，不必自己推算。

架构相关的多版本实现
--------------------

打开任意一份内核源码，例如 ``arm_add_f32.c``，都会看到被条件编译切分的多份实现：

.. code-block:: c
   :caption: arm_add_f32.c 的分支结构

   #if defined(ARM_MATH_MVEF) && !defined(ARM_MATH_AUTOVECTORIZE)
       /* Helium 版本：vld1q / vaddq / vst1q 一次处理 4 个 f32 */
   #else
       #if defined(ARM_MATH_NEON)
           /* Neon 版本 */
       #else
           #if defined(ARM_MATH_LOOPUNROLL) && !defined(ARM_MATH_AUTOVECTORIZE)
               /* 标量 + 循环展开：一次算 4 个点 */
           #else
               /* 纯标量版本 */
           #endif
       #endif
   #endif

无论走哪条路径，函数签名与语义完全一致。各版本共享的主体思路是：主循环处理 4 的倍数个元素，尾部循环用按位与（``blockSize & 0x3``）或取模处理剩余不足 4 个的元素。读源码时先找到自己目标平台对应的分支，再对照标量版本理解算法，效率最高。

内存辅助层
----------

``arm_math_memory.h`` 提供了一次读写多个定点数的辅助函数，用宏屏蔽不同架构的非对齐访问能力：

.. list-table:: 典型 SIMD 辅助
   :header-rows: 1
   :widths: 32 68

   * - 辅助函数
     - 作用
   * - ``read_q15x2`` / ``read_q15x2_ia``
     - 读两个 Q15 打包成一个 Q31；``_ia`` 后缀表示读后指针自增 2
   * - ``write_q15x2_ia``
     - 把一个 Q31 拆成两个 Q15 写入，并把指针后移 2
   * - ``read_q7x4`` / ``read_q7x4_ia``
     - 读四个 Q7 打包成一个 Q31；四个 Q7 正好凑满一个 32 位字
   * - ``__SIMD32(addr)``
     - 把地址 reinterpret 成 32 位字指针，一次读写两个 Q15 或四个 Q7

在支持非对齐访问的内核上，这些函数直接 ``memcpy`` 4 字节；否则用移位加拼接手工完成。定点内核的性能很大程度建立在这一层之上。

常量表与预置实例
----------------

旋转因子、位反转表与正余弦表是只读数据，统一声明在 ``arm_common_tables.h``，定义在各算法的 ``.c`` 中，放在 Flash 里由多个函数复用。为免去用户手工填表的麻烦，``arm_const_structs.h`` 声明了一批已初始化好的常量实例，例如 ``arm_cfft_sR_f32_len1024``：

.. code-block:: c
   :caption: 使用预置实例做 1024 点复数 FFT

   arm_cfft_f32(&arm_cfft_sR_f32_len1024, fftBuf, 0, 1);

变量名中的 ``sR`` 表示实部与虚部交错存放，``len1024`` 为 FFT 长度（必须是 2 的幂）。预置实例覆盖 f64 / f32 / q31 / q15 四种类型、长度 16 至 4096。
