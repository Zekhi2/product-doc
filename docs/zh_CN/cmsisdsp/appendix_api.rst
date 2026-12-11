.. _sec-appendix-api:

附录 A　API 速查表
==================

本附录按函数族列出公共接口，签名中的 ``*`` 表示同一函数有多个数据类型版本（q7 / q15 / q31 / f32 / f64 / f16）。函数签名、参数与行为细节见正文各章，这里只做速查。

基本数学
--------

.. list-table::
   :header-rows: 1
   :widths: 50 50

   * - 接口
     - 说明
   * - ``void arm_add_*(...)``
     - 向量加法，pDst = pSrcA + pSrcB
   * - ``void arm_sub_*(...)``
     - 向量减法
   * - ``void arm_mult_*(...)``
     - 向量逐元素乘法
   * - ``void arm_scale_*(...)``
     - 向量乘标量
   * - ``void arm_offset_*(...)``
     - 向量加常数
   * - ``void arm_abs_*(...)`` / ``arm_negate_*(...)``
     - 绝对值 / 取负
   * - ``void arm_dot_prod_*(...)``
     - 向量点积
   * - ``void arm_and_*/or_*/not_*/xor_*(...)``
     - 定点向量按位逻辑运算
   * - ``void arm_clip_*(...)``
     - 逐元素裁剪到区间

矩阵
----

.. list-table::
   :header-rows: 1
   :widths: 58 42

   * - 接口
     - 说明
   * - ``arm_status arm_mat_add_*(...)``
     - 矩阵加法
   * - ``arm_status arm_mat_sub_*(...)``
     - 矩阵减法
   * - ``arm_status arm_mat_mult_*(...)``
     - 矩阵乘法
   * - ``arm_status arm_mat_trans_*(...)``
     - 矩阵转置
   * - ``arm_status arm_mat_vec_mult_*(...)``
     - 矩阵向量乘
   * - ``arm_status arm_mat_inverse_*(...)``
     - 矩阵求逆，奇异时返回 ``ARM_MATH_SINGULAR``
   * - ``arm_status arm_mat_cholesky_*(...)``
     - Cholesky 分解
   * - ``arm_status arm_mat_solve_lower_triangular_*(...)``
     - 解下三角线性方程组

快速数学
--------

.. list-table::
   :header-rows: 1
   :widths: 44 56

   * - 接口
     - 说明
   * - ``float32_t arm_sin_f32(float32_t x)``
     - 正弦近似，x 为弧度
   * - ``float32_t arm_cos_f32(float32_t x)``
     - 余弦近似
   * - ``void arm_sin_cos_*(...)``
     - 一次算出正弦与余弦
   * - ``float32_t arm_sqrt_f32(float32_t x)``
     - 平方根
   * - ``float32_t arm_atan2_f32(float32_t y, float32_t x)``
     - 反正切

变换
----

.. list-table::
   :header-rows: 1
   :widths: 61 39

   * - 接口
     - 说明
   * - ``void arm_cfft_f32(const arm_cfft_instance_f32 *S, float32_t *p1, uint8_t doIFFT, uint8_t bitReverseFlag)``
     - 复数 FFT，就地运算
   * - ``arm_status arm_cfft_init_f32(arm_cfft_instance_f32 *S, uint16_t fftLen)``
     - 初始化复数 FFT 实例
   * - ``void arm_rfft_fast_f32(...)``
     - 实数 FFT 快速版本
   * - ``arm_status arm_rfft_fast_init_f32(...)``
     - 初始化实数 FFT 实例
   * - ``arm_status arm_dct4_init_f32(...)`` / ``void arm_dct4_f32(...)``
     - DCT 初始化与变换
   * - ``arm_status arm_mfcc_init_f32(...)`` / ``void arm_mfcc_f32(...)``
     - MFCC 初始化与计算

滤波
----

.. list-table::
   :header-rows: 1
   :widths: 57 43

   * - 接口
     - 说明
   * - ``void arm_fir_init_f32(...)``
     - 初始化 FIR 实例与状态区
   * - ``void arm_fir_f32(...)``
     - FIR 滤波处理
   * - ``void arm_biquad_cascade_df1_init_f32(...)``
     - 初始化双二阶级联实例
   * - ``void arm_biquad_cascade_df1_f32(...)``
     - IIR 双二阶级联处理
   * - ``void arm_biquad_cascade_df2T_f32(...)``
     - 转置直接 II 型级联处理
   * - ``void arm_lms_init_f32(...)`` / ``arm_lms_f32(...)``
     - LMS 自适应滤波
   * - ``void arm_lms_norm_init_f32(...)`` / ``arm_lms_norm_f32(...)``
     - 归一化 LMS 自适应滤波

统计
----

.. list-table::
   :header-rows: 1
   :widths: 44 56

   * - 接口
     - 说明
   * - ``void arm_mean_*(...)``
     - 均值
   * - ``void arm_var_*(...)``
     - 方差，浮点版两遍算法
   * - ``void arm_std_*(...)``
     - 标准差
   * - ``void arm_rms_*(...)``
     - 均方根
   * - ``void arm_max_*(...)`` / ``arm_min_*(...)``
     - 极值及其下标
   * - ``void arm_energy_*(...)`` / ``void arm_power_*(...)``
     - 能量 / 平均功率

支持
----

.. list-table::
   :header-rows: 1
   :widths: 44 56

   * - 接口
     - 说明
   * - ``void arm_copy_*(...)``
     - 向量拷贝
   * - ``void arm_fill_*(...)``
     - 向量填充
   * - ``void arm_sort_init_f32(...)`` / ``arm_sort_f32(...)``
     - 排序初始化与处理
   * - ``void arm_q15_to_float(...)`` 等
     - 数据类型转换，自动饱和

插值与距离
----------

.. list-table::
   :header-rows: 1
   :widths: 49 51

   * - 接口
     - 说明
   * - ``float32_t arm_linear_interp_f32(const arm_linear_interp_instance_f32 *S, float32_t x)``
     - 一维线性插值
   * - ``float32_t arm_bilinear_interp_f32(...)``
     - 二维双线性插值
   * - ``arm_status arm_spline_init_f32(...)`` / ``arm_spline_f32(...)``
     - 三次样条插值
   * - ``void arm_distance_euclidean_*(...)``
     - 欧氏距离
   * - ``void arm_distance_cosine_*(...)``
     - 余弦距离
   * - ``uint32_t arm_dtw_buffer_size(...)`` / ``arm_dtw_distance_*(...)``
     - DTW 缓冲区查询与距离计算

机器学习
--------

.. list-table::
   :header-rows: 1
   :widths: 63 37

   * - 接口
     - 说明
   * - ``void arm_svm_linear_init_f32(...)`` / ``arm_svm_linear_predict_f32(...)``
     - 线性 SVM 初始化与预测
   * - ``void arm_svm_rbf_init_f32(...)`` / ``arm_svm_rbf_predict_f32(...)``
     - RBF 核 SVM
   * - ``void arm_svm_polynomial_init_f32(...)`` / ``arm_svm_polynomial_predict_f32(...)``
     - 多项式核 SVM
   * - ``void arm_gaussian_naive_bayes_init_f32(...)``
     - 初始化高斯朴素贝叶斯实例
   * - ``uint32_t arm_gaussian_naive_bayes_predict_f32(...)``
     - 返回后验概率最大的类别下标
