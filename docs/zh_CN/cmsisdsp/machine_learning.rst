.. _sec-machine-learning:

机器学习
========

CMSIS-DSP 提供一组可在 MCU 上实时运行的经典机器学习内核：支持向量机（SVM）、高斯朴素贝叶斯、偏最小二乘与相关的最小二乘解算。它们都不需要训练——训练在 PC 上完成，MCU 只做推理。

支持向量机
----------

SVM 函数族提供四种核函数，每种核都遵循「init 初始化实例 → predict 分类」的模式：

.. list-table:: SVM 核与接口
   :header-rows: 1
   :widths: 24 38 38

   * - 核
     - 初始化
     - 预测
   * - 线性
     - ``arm_svm_linear_init_f32``
     - ``arm_svm_linear_predict_f32``
   * - 多项式
     - ``arm_svm_polynomial_init_f32``
     - ``arm_svm_polynomial_predict_f32``
   * - RBF
     - ``arm_svm_rbf_init_f32``
     - ``arm_svm_rbf_predict_f32``
   * - Sigmoid
     - ``arm_svm_sigmoid_init_f32``
     - ``arm_svm_sigmoid_predict_f32``

.. c:struct:: arm_svm_linear_instance_f32

   .. c:member:: uint32_t nbOfSupportVectors

      支持向量个数。

   .. c:member:: uint32_t vectorDimension

      特征维度。

   .. c:member:: const float32_t *supportVectors

      指向训练得到的支持向量矩阵。

   .. c:member:: const float32_t *dualCoefficients

      每个支持向量对应的对偶系数。

   .. c:member:: float32_t intercept

      决策偏置。

   .. c:member:: const int32_t *classes

      两个类别的标签。

.. c:function:: void arm_svm_linear_predict_f32(const arm_svm_linear_instance_f32 *S, const float32_t *in, int32_t *pResult)

   对每个支持向量计算与输入 ``in`` 的内积，乘以对应对偶系数后累加，再加 ``intercept`` 得到决策值。决策值为正判为 ``classes[0]``，否则判为 ``classes[1]``，结果写入 ``pResult``。

非线性核（多项式、RBF、Sigmoid）的决策过程类似，只是在内积之后再套一层核函数映射。训练阶段产出的模型参数通过 init 函数填入实例结构体。

高斯朴素贝叶斯
--------------

.. c:struct:: arm_gaussian_naive_bayes_instance_f32

   .. c:member:: uint32_t nbOfClasses

      类别数量。

   .. c:member:: uint32_t vectorDimension

      特征维度。

   .. c:member:: const float32_t *theta

      各类别、各特征的均值，按 ``类别 × 维度`` 排列。

   .. c:member:: const float32_t *sigma

      各类别、各特征的方差。

   .. c:member:: const float32_t *classPriors

      各类先验概率，加和通常为 1。

.. c:function:: uint32_t arm_gaussian_naive_bayes_predict_f32(const arm_gaussian_naive_bayes_instance_f32 *S, const float32_t *in, float32_t *pOutputProbabilities)

   对每个类别，累加对数先验与每个特征的高斯对数似然 ``-0.5*log(2πσ²) - (x-μ)²/(2σ²)``。取对数把连乘变成连加，避免大量小概率相乘导致下溢。返回后验得分最高的类别下标；若 ``pOutputProbabilities`` 非空，还会写出各类别的概率。

源码 ``arm_gaussian_naive_bayes_predict_f32.c`` 的 Helium 路径用 ``arm_vec_math.h`` 中的向量归约函数一次处理多个特征，标量路径则逐特征累加。

其它机器学习内核
----------------

.. list-table:: 其它内核
   :header-rows: 1
   :widths: 43 57

   * - 函数族
     - 说明
   * - ``arm_svm_*`` 的 f16 版本
     - 半精度输入，适合存储受限的模型
   * - ``arm_gaussian_naive_bayes_*`` 的 f16 版本
     - 同上
   * - ``arm_pls_*``
     - 偏最小二乘回归
   * - ``arm_sefr_*``
     - 谱回归相关的最小二乘解算

.. note::

   所有机器学习内核都假定模型参数已经训练好，并常驻 Flash。实例结构体里的指针一般直接指向常量数组，避免把模型复制到 RAM。移植模型时须确保参数排列顺序与库约定一致——尤其是 ``theta`` 的 ``类别 × 维度`` 布局。
