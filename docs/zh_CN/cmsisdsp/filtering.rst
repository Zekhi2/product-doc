.. _sec-filtering:

滤波
====

滤波函数族包含有限冲激响应（FIR）滤波、无限冲激响应（IIR）双二阶级联滤波、自适应滤波等。所有滤波器都遵循「初始化实例 → 逐块处理」的两段式流程。

FIR 滤波器
----------

.. c:struct:: arm_fir_instance_f32

   .. c:member:: uint16_t numTaps

      滤波器抽头数，即系数个数。

   .. c:member:: float32_t *pState

      指向状态（延迟线）缓冲区，长度必须为 ``numTaps + blockSize - 1``，由调用方分配。

   .. c:member:: const float32_t *pCoeffs

      指向系数数组，长度 ``numTaps``。

.. c:function:: void arm_fir_init_f32(arm_fir_instance_f32 *S, uint16_t numTaps, const float32_t *pCoeffs, float32_t *pState, uint32_t blockSize)

   初始化 FIR 实例，把系数与状态缓冲区指针填入结构体，并把状态区清零。

.. c:function:: void arm_fir_f32(const arm_fir_instance_f32 *S, const float32_t *pSrc, float32_t *pDst, uint32_t blockSize)

   对 ``blockSize`` 个输入样本做 FIR 滤波，输出同样长度的结果。核心是卷积 ``y[n] = Σ h[k] · x[n-k]``。

每次调用处理一块数据：先把新样本移入状态缓冲区尾部，再对每个输出点累加 ``numTaps`` 个「系数 × 历史样本」的乘积。处理完一块后，状态缓冲区滚动更新，下一块数据能接上历史样本，因此长信号可以分块流式处理。

``arm_fir_f32.c`` 的实现按抽头数分派：Helium 路径有 ``arm_fir_f32_1_4_mve`` ``arm_fir_f32_5_8_mve`` 等专用函数，针对短滤波器特化；标量路径用循环展开减少控制开销。

IIR 双二阶级联
--------------

高阶 IIR 滤波器在数值上不稳定，工程中普遍把它分解成若干双二阶（Biquad）节级联。直接 I 型结构的差分方程为：

.. code-block:: none

   y[n] = b0*x[n] + b1*x[n-1] + b2*x[n-2] - a1*y[n-1] - a2*y[n-2]

.. c:function:: void arm_biquad_cascade_df1_f32(const arm_biquad_casd_df1_inst_f32 *S, const float32_t *pSrc, float32_t *pDst, uint32_t blockSize)

   对输入逐样本、逐级应用双二阶差分方程。状态数组按级存放历史输入/输出样本，长度为 ``4 * numStages``。

定点版本（q15/q31）还额外提供``postShift`` 参数：由于定点乘法会引入缩放，级间输出需要右移 ``postShift`` 位回到正确量程，防止级联过程溢出。浮点版本的 ``postShift`` 通常为 0。

其它滤波器
----------

.. list-table:: 滤波族主要接口
   :header-rows: 1
   :widths: 42 58

   * - 函数族
     - 说明
   * - ``arm_fir_decimate_*``
     - FIR 抽取滤波，滤波后按因子降采样
   * - ``arm_fir_interpolate_*``
     - FIR 插值滤波，先插零再平滑
   * - ``arm_fir_lattice_*``
     - 格型 FIR 滤波器
   * - ``arm_biquad_cascade_df2T_*``
     - 转置直接 II 型双二阶级联，数值特性优于直接 I 型
   * - ``arm_lms_*`` / ``arm_lms_norm_*``
     - LMS 与归一化 LMS 自适应滤波

.. note::

   状态缓冲区的长度必须与初始化时传入的 ``blockSize`` 一致。若实际处理时改变块大小而状态区没重新分配，会造成越界访问或滤波结果不连续。
