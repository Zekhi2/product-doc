.. _sec-calibration:

概率温度
========

打分器计算的是 ``softmax(candidate_logits / T)``。温度 ``T`` 是一个标量，只改变概率分布的「锐度」，**不改变 argmax**——选中的答案与 ``T`` 无关，只有概率数值会变。由于 Nimble 的输出包含概率，标定过的 ``T`` 能让概率更接近「答对的实际频率」。

为什么需要标定
--------------

模型原始 logits 的温度通常与真实正确率不匹配。源码用留出数据拟合出一个 ``T``：在 300 个训练外样本上最小化 log loss，再在另外 300 个不同来源的样本上验收。对原始 Bespoke-Nimble-9B 的某个 checkpoint，ECE 从 0.128 降到 0.066，log loss 从 0.692 降到 0.555，准确率保持不变。

.. note::

   ``T`` 与具体 checkpoint 绑定。换一个权重版本必须重新拟合，不能借用别的模型的温度。文档里只写短哈希（如 ``93ec5d6``）是**不够**的，必须是完整的 revision 哈希才能匹配。

已拟合的温度
------------

.. list-table:: 温度配置
   :header-rows: 1
   :widths: 40 20 40

   * - checkpoint
     - 温度
     - 说明
   * - ``Bespoke-Nimble-9B`` @ ``93ec5d6f…``
     - 2.179078721266035
     - 原始发布版，按完整 revision 匹配
   * - ``Bespoke-Nimble-9B-v2``
     - 2.179078721266035
     - 从 v1 沿用的**发布默认值**，非独立拟合
   * - 其它模型
     - 1.0
     - 未标定时退化为原始温度

v2 的特殊性
-----------

v2 不在 ``FITTED_TEMPERATURES`` 表里，而是用 ``V2_TEMPERATURE`` 作为发布默认值。源码通过两种方式识别 v2：模型名等于 ``bespokelabs/Bespoke-Nimble-9B-v2``，或 adapter 权重的 SHA-256 等于 ``V2_ADAPTER_SHA256``（合并后本地目录靠 ``READY.json`` 里的 adapter 哈希识别）。

.. warning::

   v2 默认使用 2.179。若显式传 ``temperature=1.0`` 想用原始概率，必须**同时**传 ``allow_uncalibrated=True``；只传温度参数会抛错。其它正温度值可直接作为显式覆盖。

解析规则
--------

.. py:function:: resolve_temperature(model_id, revision, temperature=None, *, model_path=None, adapter_sha256=None, allow_uncalibrated=False)

   按 checkpoint 身份解析出最终温度：

   1. 若给了 ``model_path`` 且目录里有 ``READY.json``，从里面读 ``adapter_sha256``；
   2. 用权重哈希优先于别名/revision 确定身份：``LATEST_ADAPTER_SHA256`` → 最新发布，``ADAPTER_REVISIONS`` → 已拟合 adapter；
   3. 判断是否 v2，选出默认温度（v2 用 ``V2_TEMPERATURE``，否则查 ``FITTED_TEMPERATURES``，都没有则 1.0）；
   4. 显式传入的 ``temperature`` 覆盖默认值；
   5. 校验值是正的有限数，v2 + T=1.0 + 未 ``allow_uncalibrated`` 时抛错。

.. py:function:: served_temperature(ready)

   服务启动时从 ``READY.json`` 解析温度。 ``deploy/modal_app.py`` 记录 Hub revision， ``merge_local_adapter.py`` 记录 adapter SHA-256，两种都能识别； ``base_revision`` 始终是 Qwen 基座版本， **不用于** 选择温度。

身份识别陷阱
------------

.. code-block:: none
   :caption: 三种标识的优先级

   adapter 权重 SHA-256   <- 最可靠，直接指向权重
   Hub revision           <- 次之，但文档修订可能导致别名漂移
   模型名 / 别名            <- 最弱，可能过期

源码反复强调不要把 ``base_revision`` （Qwen 基座版本）当成 adapter 身份——每次合并适配器时它都一样，无法区分不同训练结果。真正区分 checkpoint 的是 adapter 的 SHA-256。
