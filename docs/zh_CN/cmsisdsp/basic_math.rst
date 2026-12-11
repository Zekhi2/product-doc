.. _sec-basic-math:

基本数学与矩阵
==============

基本数学函数族与矩阵函数族是所有其它算法的基础。它们的接口遵循最简单的约定：输入指针、输出指针、元素个数，除特殊说明外都支持原地运算（输入与输出指针相同）。

向量逐元素运算
--------------

``basic_math_functions.h`` 声明的函数对两个等长向量逐元素计算，命名格式为 ``arm_<运算>_<类型>``：

.. list-table:: 常用逐元素运算
   :header-rows: 1
   :widths: 26 34 40

   * - 运算
     - 函数族
     - 数学含义
   * - 加法
     - ``arm_add_*``
     - ``pDst[n] = pSrcA[n] + pSrcB[n]``
   * - 减法
     - ``arm_sub_*``
     - ``pDst[n] = pSrcA[n] - pSrcB[n]``
   * - 乘法
     - ``arm_mult_*``
     - ``pDst[n] = pSrcA[n] * pSrcB[n]``
   * - 尺度
     - ``arm_scale_*``
     - ``pDst[n] = pSrc[n] * scale``
   * - 偏移
     - ``arm_offset_*``
     - ``pDst[n] = pSrc[n] + value``
   * - 绝对值 / 取负
     - ``arm_abs_*`` / ``arm_negate_*``
     - ``pDst[n] = |pSrc[n]|`` / ``-pSrc[n]``

每族都有 q7 / q15 / q31 / f32 / f64 五个版本（部分运算缺少 f64）。定点版本的两个输入与输出必须使用同一 Q 格式。

.. c:function:: void arm_add_f32(const float32_t *pSrcA, const float32_t *pSrcB, float32_t *pDst, uint32_t blockSize)

   浮点向量加法，把两个长度为 ``blockSize`` 的向量逐元素相加写入 ``pDst``。三个指针可以指向同一缓冲区以实现原地运算。

源码实现：三路分支
------------------

``arm_add_f32.c`` 是理解全库实现范式的最佳样本。它在源码中按构建宏分成三条路径，但函数签名与结果完全一致：

.. list-table:: arm_add_f32 的实现分支
   :header-rows: 1
   :widths: 30 70

   * - 分支
     - 做法
   * - ``ARM_MATH_MVEF``
     - Helium 版本，``vld1q`` 载入、``vaddq`` 相加、``vst1q`` 存回，一次处理 4 个 f32；尾部用谓词 ``vctp32q`` 遮掩写入
   * - ``ARM_MATH_NEON``
     - Neon 版本，intrinsic 名称带 ``_f32`` 后缀，同样一次 4 个，尾部交给标量循环
   * - 标量
     - 默认开启 ``ARM_MATH_LOOPUNROLL`` 时一次展开 4 个赋值，否则单条赋值循环

主循环只处理 4 的倍数部分：``blkCnt = blockSize >> 2U``；尾部用 ``blockSize & 0x3`` 处理剩下 1 至 3 个元素。这种「主循环 + 尾部」的结构在所有内核里反复出现。

点积
----

.. c:function:: void arm_dot_prod_f32(const float32_t *pSrcA, const float32_t *pSrcB, uint32_t blockSize, float32_t *result)

   计算 ``result = Σ pSrcA[n] * pSrcB[n]``。结果通过指针返回而非作为函数值，这是全库统一的 ABI 风格。

定点版本的点积累加在 ``q63_t`` 累加器中，循环结束后按 31 位饱和移位回到目标 Q 格式，因此不会因为长向量而溢出。

位运算与裁剪
------------

基本数学族还包含一组针对定点数的按位逻辑运算：``arm_and_*`` ``arm_or_*`` ``arm_not_*`` ``arm_xor_*``，对两个定点向量的每个机器字直接做位运算。裁剪函数 ``arm_clip_*`` 把每个元素限制在 ``[min, max]`` 区间内，超出部分取边界值。

矩阵实例与运算
--------------

矩阵用 ``arm_matrix_instance_<类型>`` 结构体表示，数据按行优先连续存放：

.. c:struct:: arm_matrix_instance_f32

   .. c:member:: uint16_t numRows

      矩阵行数。

   .. c:member:: uint16_t numCols

      矩阵列数。第 i 行第 j 列元素位于 ``pData[i * numCols + j]``。

   .. c:member:: float32_t *pData

      指向矩阵数据的指针，由调用方分配。

.. c:function:: arm_status arm_mat_mult_f32(const arm_matrix_instance_f32 *pSrcA, const arm_matrix_instance_f32 *pSrcB, arm_matrix_instance_f32 *pDst)

   计算 ``C = A * B``。若 ``A->numCols != B->numRows``，返回 ``ARM_MATH_SIZE_MISMATCH``；否则返回 ``ARM_MATH_SUCCESS``。结果矩阵尺寸为 ``A->numRows × B->numCols``，其 ``pData`` 必须由调用方预先分配好。

实现采用三重循环，最内层按行优先顺序读取 B 的一列与 A 的一行做累加。标量版本将最内层展开 4 次，向量化版本则用 FPU/Neon 一次处理多个乘加。

除了乘法，矩阵族还提供加减、转置、求逆、Cholesky 分解、LU 分解、矩阵向量乘等。所有分解类函数都会检查矩阵是否为方阵、是否奇异，并在失败时返回对应错误码。

.. note::

   矩阵函数不会为 ``pData`` 分配内存。调用方须按 ``numRows * numCols * sizeof(类型)`` 自行申请，并保证输入输出缓冲区不重叠——源码不做重叠检查。
