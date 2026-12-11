.. _sec-statistics-support:

统计与支持
==========

统计函数族从向量中提取均值、方差、极值、能量等标量；支持函数族提供拷贝、填充、类型转换与排序等基础设施。二者常被其它算法在内部调用。

统计量
------

.. list-table:: 常用统计函数
   :header-rows: 1
   :widths: 30 70

   * - 函数族
     - 说明
   * - ``arm_mean_*``
     - 算术平均值 ``Σx / blockSize``
   * - ``arm_var_*``
     - 方差，浮点版用两遍算法避免相减抵消误差
   * - ``arm_std_*``
     - 标准差，实现为 ``sqrt(var)``
   * - ``arm_rms_*``
     - 均方根 ``sqrt(Σx² / blockSize)``
   * - ``arm_max_*`` / ``arm_min_*``
     - 极值及其下标
   * - ``arm_energy_*``
     - 能量 ``Σx²``
   * - ``arm_power_*``
     - 平均功率 ``Σx² / blockSize``

``arm_mean_f32.c`` 的实现展示了向量化与标量两条路径：Helium 版本把 4 路累加放进 ``f32x4_t`` 向量，循环结束后用 ``vecAddAcrossF32Mve`` 横向求和；标量版本用循环展开一次累加 4 个元素。两者最后都执行 ``sum / blockSize``。

.. c:function:: void arm_mean_f32(const float32_t *pSrc, uint32_t blockSize, float32_t *pResult)

   求 ``blockSize`` 个浮点数的均值，结果写入 ``pResult``。``blockSize`` 必须大于 0，否则会除零。

方差的两遍算法
--------------

浮点版方差与标准差采用两遍（two-pass）算法：第一遍算均值，第二遍累加 ``(x - mean)²``。这避免了教科书公式 ``E[x²] - E[x]²`` 在大直流分量下的相减抵消——当信号均值远大于方差时，两个接近的大数相减会丢失全部有效位。

``arm_std_f32.c`` 因此非常简短：

.. code-block:: c

   float32_t var;
   arm_var_f32(pSrc, blockSize, &var);
   arm_sqrt_f32(var, pResult);

定点版由于数值行为不同，仍用教科书公式 ``sqrt((Σx² - (Σx)²/n) / (n-1))``，但需注意动态范围，必要时先用 ``arm_scale_*`` 缩小输入。

支持函数
--------

.. c:function:: void arm_copy_f32(const float32_t *pSrc, float32_t *pDst, uint32_t blockSize)

   拷贝 ``blockSize`` 个浮点数。同样采用「SIMD → 循环展开 → 尾部补齐」的标准结构。

.. c:function:: void arm_fill_f32(float32_t value, float32_t *pDst, uint32_t blockSize)

   用同一个值填满向量。

数据类型转换是支持族的重要组成部分，覆盖浮点与定点之间的双向转换、q31 与 q15 互转等。转换函数统一做饱和处理：超出目标格式范围的值取边界值而不是回绕。

排序函数
--------

排序族提供 ``arm_sort_f32`` 与 ``arm_sort_init_f32``，支持多种算法与升降序：

.. code-block:: c

   typedef enum {
     ARM_SORT_BITONIC,      /* 位排序网络 */
     ARM_SORT_BUBBLE,       /* 冒泡排序 */
     ARM_SORT_INSERTION,    /* 插入排序 */
     ARM_SORT_QUICK         /* 快速排序 */
   } arm_sort_alg;

   typedef enum {
     ARM_SORT_DESCENDING,
     ARM_SORT_ASCENDING
   } arm_sort_dir;

实例结构体 ``arm_sort_instance_f32`` 保存算法、方向与临时缓冲区指针。位排序网络需要 ``blockSize`` 大小的临时空间，初始化时由调用方提供。除全排序外，库还提供 ``arm_sort_indices_*`` 只返回排序后的下标，以及归并排序 ``arm_merge_sort_*``。

.. note::

   极值函数同时返回值与下标，下标通过额外指针参数返回；若不需要下标，某些版本允许传入 ``NULL``。具体是否支持请对照函数声明处的注释。
