CMSIS-DSP 信号处理库源码手册
============================

CMSIS-DSP 是 Arm 为 Cortex-M 与 Cortex-A 处理器提供的信号处理与机器学习算法库。它用一套统一的 C 接口覆盖基本数学、矩阵、变换、滤波、统计、插值和经典机器学习等十余个函数族，并为每种算法提供 f64 / f32 / f16 / q31 / q15 / q7 多种数据类型的实现。库内每个内核都按目标架构提供标量、DSP 扩展、Helium(MVE) 与 Neon 等多个版本，编译期由宏选择，应用代码无需改动。

本手册面向需要阅读、移植或二次开发这套源码的嵌入式工程师。它不从算法公式堆起，而是先建立「数据类型—实例结构体—处理函数」这条贯穿全库的主线，再按函数族逐个说明入口、参数约定与实现要点，最后给出集成与构建注意事项。书中函数签名与行为以源码 ``V1.10.0`` 为准。

.. list-table:: 本手册覆盖的能力
   :header-rows: 1
   :widths: 18 30 52

   * - 能力
     - 入口
     - 说明
   * - 基础运算
     - ``arm_add_*`` / ``arm_mat_mult_*``
     - 向量加减乘、点积、矩阵乘等逐元素与线性代数运算
   * - 变换
     - ``arm_cfft_*`` / ``arm_rfft_*``
     - 复数与实数 FFT、DCT、MFCC 等频域分析
   * - 滤波
     - ``arm_fir_*`` / ``arm_biquad_*``
     - FIR、IIR 双二阶级联与自适应滤波
   * - 统计
     - ``arm_mean_*`` / ``arm_std_*``
     - 均值、方差、极值、能量等统计量
   * - 机器学习
     - ``arm_svm_*`` / ``arm_gaussian_naive_bayes_*``
     - 距离度量、SVM 分类与高斯朴素贝叶斯

.. note::

   **阅读约定**：文中形如 ``pSrcA`` 的标识符与 ``ARM_MATH_MVEF`` 这类宏都直接取自源码；函数名后缀 ``f32`` / ``q15`` 等表示其处理的数据类型。「实例结构体」指每个算法族中保存配置与状态的 ``arm_xxx_instance_*`` 结构，使用前必须先初始化。示例代码默认已包含 ``#include "arm_math.h"``。

全书结构如下：「设计与数据类型」建立数据格式与架构选择的概念；「基本数学与矩阵」和「快速数学」讲最基础的两族内核；「变换」「滤波」「统计与支持」「插值与距离」「机器学习」各章分别对应一个或一组函数族；「集成与构建」给出宏配置与移植要点；附录 A 是按族分组的 API 速查表，附录 B 汇总术语。

.. toctree::
   :maxdepth: 2

   overview
   basic_math
   fast_math
   transform
   filtering
   statistics_support
   interpolation_distance
   machine_learning
   build
   appendix_api
   appendix_glossary
