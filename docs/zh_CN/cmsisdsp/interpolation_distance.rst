.. _sec-interpolation-distance:

插值与距离
==========

插值函数族根据离散表格估计中间点的值，距离函数族计算向量间的相似度。二者是许多信号处理和机器学习流程的前后处理环节。

线性插值
--------

.. c:struct:: arm_linear_interp_instance_f32

   .. c:member:: size_t nValues

      表中的格点数量。

   .. c:member:: float32_t Xstart

      表格对应的第一个 x 坐标。

   .. c:member:: float32_t Xspacing

      相邻格点的 x 间隔。

   .. c:member:: const float32_t *pYData

      指向 y 值表的指针，由调用方提供。

.. c:function:: float32_t arm_linear_interp_f32(const arm_linear_interp_instance_f32 *S, float32_t x)

   计算 ``x`` 处的线性插值。先把 ``x`` 减去 ``Xstart`` 再除以 ``Xspacing`` 得到浮点表下标，整数部分定位相邻两点 ``y0`` ``y1``，小数部分 ``fract`` 作加权 ``y0 + (y1-y0)*fract``。

双线性插值处理二维表格（``arm_bilinear_interp_*``），三次样条插值（``arm_spline_*``）用分段三次多项式获得更平滑的曲线。表越大精度越高，但占用的 Flash 也越多。

距离度量
--------

.. list-table:: 距离函数
   :header-rows: 1
   :widths: 43 57

   * - 函数族
     - 说明
   * - ``arm_distance_euclidean_*``
     - 欧氏距离 ``sqrt(Σ(a-b)²)``
   * - ``arm_distance_manhattan_*``
     - 曼哈顿距离 ``Σ|a-b|``
   * - ``arm_distance_cosine_*``
     - 余弦距离，衡量方向差异而非绝对大小
   * - ``arm_correlation_distance_*``
     - 相关系数距离，对均值偏移不敏感

这些函数是 K-Means、KNN 等聚类与分类算法的基础内核。

动态时间规整
------------

动态时间规整（DTW）用于比较长度不同或时间轴错位的序列，常见于语音识别。库提供 ``arm_dtw_*`` 系列，支持多种局部约束窗口：

.. code-block:: c

   typedef enum {
     ARM_DTW_RECTANGLE,   /* 矩形窗口 */
     ARM_DTW_SAKOE_CHIBA, /* Sakoe-Chiba 带 */
     ARM_DTW_ITAKURA      /* Itakura 平行四边形 */
   } arm_dtw_window;

DTW 需要一个 ``dist`` 距离矩阵作为临时空间，其大小与两序列长度乘积相关。库提供 ``arm_dtw_buffer_size`` 查询所需字节数：

.. code-block:: c
   :caption: DTW 缓冲区查询与调用

   uint32_t sz = arm_dtw_buffer_size(ARM_MATH_F32, lenA, lenB);
   void *buf = malloc(sz);
   arm_dtw_distance_f32(A, B, lenA, lenB, buf, &distance);

窗口约束通过限制可达的矩阵区域，在保证匹配质量的同时显著降低计算量。
