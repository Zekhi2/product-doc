.. _sec-transform:

变换
====

变换函数族包含复数 FFT（CFFT）、实数 FFT（RFFT）、离散余弦变换（DCT）与 MFCC 梅尔倒谱系数提取。FFT 是其中使用最广、源码也最复杂的一个。

FFT 实例与初始化
----------------

FFT 用 ``arm_cfft_instance_f32`` 保存配置：

.. c:struct:: arm_cfft_instance_f32

   .. c:member:: uint16_t fftLen

      FFT 长度，必须是 2 的幂。

   .. c:member:: const float32_t *pTwiddle

      指向旋转因子表，由 ``arm_common_tables.h`` 声明的那些常量数组提供。

   .. c:member:: const uint16_t *pBitRevTable

      指向位反转排列表，用于输入/输出的码位倒置重排。

   .. c:member:: uint16_t twidCoefModifier

      旋转因子表的步长因子，不同长度复用同一张表时靠它跳步取用。

   .. c:member:: uint16_t bitRevFactor

      位反转表的步长因子，含义同上。

调用方有三种方式获得实例：

.. code-block:: c
   :caption: 三种 FFT 初始化方式

   /* 方式一：使用预置常量实例，最省事 */
   arm_cfft_f32(&arm_cfft_sR_f32_len1024, buf, 0, 1);

   /* 方式二：运行时初始化自定义长度 */
   arm_cfft_init_f32(&fftInst, 1024);

   /* 方式三：手工填字段（不推荐） */

预置实例定义在 ``arm_const_structs.h`` 声明、源码 CommonTables/ 目录实现的常量对象中，覆盖 f64 / f32 / q31 / q15 四种类型、长度 16 至 4096。

复数 FFT 处理函数
-----------------

.. c:function:: void arm_cfft_f32(const arm_cfft_instance_f32 *S, float32_t *p1, uint8_t doIFFT, uint8_t bitReverseFlag)

   就地计算复数 FFT。``p1`` 是交错的 ``[实,虚,实,虚,...]`` 序列，长度 ``2 * fftLen``。``doIFFT`` 为 1 时做逆变换，``bitReverseFlag`` 为 1 时执行位反转重排（正向变换通常在输出端重排，逆向在输入端）。

实数 FFT
--------

实数序列的 N 点 FFT 可以利用共轭对称性折算成 N/2 点复数 FFT，运算量与存储都减半。RFFT 用独立的实例结构体与初始化函数：

.. code-block:: c
   :caption: 实数 FFT 典型用法

   arm_rfft_fast_instance_f32 S;
   arm_rfft_fast_init_f32(&S, 1024);
   arm_rfft_fast_f32(&S, input, output, 0);  /* 0=正向, 1=逆向 */

``arm_rfft_fast_f32`` 内部先把 N 个实数打包成 N/2 个复数，调用复数 FFT，再把结果的对称两半拆回 N+2 个实数输出（含直流与 Nyquist 分量单独存放）。

算法内核：蝶形运算
------------------

``arm_cfft_f32.c`` 的主体是基-4 蝶形。源码里能看到两类关键函数：

.. list-table:: FFT 内核函数
   :header-rows: 1
   :widths: 53 47

   * - 函数
     - 作用
   * - ``_arm_radix4_butterfly_f32``
     - 基-4 蝶形：把 4 个复数按旋转因子两两组合，递归/迭代分解到最小长度
   * - ``arm_cfft_radix4by2_f32``
     - 基-4 与基-2 混合级，处理长度不是 4 的幂的分解
   * - ``_arm_radix4_butterfly_inverse_f32``
     - 逆变换版本，旋转因子取共轭并在末尾乘 1/N

Helium 路径对应带 ``_mve`` 后缀的同名函数，用向量 intrinsic 一次处理 4 个复数。每级蝶形都要按旋转因子表做复数乘法 ``(a+bi)(c+di)``，这正是 ``arm_common_tables.h`` 中那些常量表的用途。

DCT 与 MFCC
-----------

离散余弦变换（DCT）用 ``arm_dct4_*`` 系列，实例结构体保存长度、归一化因子与内部 FFT 实例；DCT 本身通过一次 N 点 FFT 加预处理实现。MFCC（``arm_mfcc_*``）在 DCT 基础上叠加 Mel 滤波器组，是语音识别常用的前端特征。

.. note::

   FFT 的输入长度必须是 2 的幂。初始化函数会校验长度并填入对应的旋转因子与位反转表；若长度不合法，实例结构体将处于未定义状态，后续变换结果不可预期。
