.. _sec-scoring:

打分后端
========

拿到 ``PreparedPrompts`` 后，三套后端分别在不同的硬件上完成同一件事：读取模型在候选 token 上的 logits，除以温度后做 softmax，得到每个候选的概率。它们共享 schema 校验与 prompt 构造，只在「怎么拿到 logits」上分化。

共同外壳
--------

无论哪套后端，``score`` 的返回值都有相同形状：

.. code-block:: python
   :caption: score 返回值结构

   {
     "model": "...", "revision": "...", "backend": "mlx"|"cuda",
     "temperature": 2.179, "temperature_fitted": True,
     "context": "原始上下文",
     "output": {"priority": "HIGH", "requires_review": True},
     "fields": {
       "priority": {
         "value": "HIGH",
         "scores": {"HIGH": 0.93, "LOW": 0.07},
         "logits": {"HIGH": 3.1, "LOW": 0.2},
         "candidate_token_ids": [...],
         "code_to_choice": {"A": "HIGH", "B": "LOW"},
       }
     },
     "metrics": {...},
   }

``output`` 是给应用用的「字段名 → 答案」字典；``fields`` 带完整概率、logits 与解码元信息，供调试与阈值判断。

MLX 后端（Apple Silicon）
-------------------------

.. py:class:: ParallelScorer

   Apple Silicon 上的高性能后端。一次 prefill 共享前缀，再把各字段后缀广播成 batch 并行评分。

   构造参数包括 ``model_path``、``max_input_tokens``、``temperature``、``model_id``、``revision``、``allow_uncalibrated``。不传 ``model_path`` 时加载本地缓存里的 Qwen3.5-4B 基线模型——**注意这不是 Nimble 模型**，要使用 Nimble 必须传入合并后的权重目录。

   .. py:method:: evaluate(prepared, mode="parallel", field_batch_size=None)

      返回候选 logits 与计时统计，三种模式使用完全相同的完整 prompt：

      .. list-table:: 三种评估模式
         :header-rows: 1
         :widths: 20 80

         * - 模式
           - 行为
         * - ``parallel``
           - 一次前缀 prefill，批量后缀；默认模式
         * - ``cached_serial``
           - 一次前缀 prefill，逐字段后缀
         * - ``independent``
           - 每字段完整重算 prompt，用作正确性基线

   .. py:method:: score(context, schema, mode=None, field_batch_size=None)

      主入口：准备 prompt → 评估 logits → 除以温度 softmax → 组装结果。

共享 cache 的广播
~~~~~~~~~~~~~~~~~

``broadcast_cache`` 把前缀 cache 复制成 batch_size 份：``KVCache`` 与 ``ArraysCache`` 各自处理，用 ``mx.broadcast_to`` 扩展每一维。关键约束是**分支更新绝不能污染前缀对象**——每份是独立 cache，字段之间才不会串味。

.. warning::

   广播后的 cache 可能共享底层存储，append 时会物化成 batch 大小的数组，因此这不是零分配的 cache。Gemma 的旋转 cache 不支持广播，会自动退化为 ``independent`` 模式。

候选投影
~~~~~~~~

``candidate_projection`` 只计算候选 token 对应的输出矩阵行：从 LM head 权重里取出候选行，转 FP32 后与隐藏状态相乘。不做全词表投影，既快又避免量化权重的精度损失。要求 LM head 权重未量化（float32/float16/bfloat16）。

CUDA 后端（NVIDIA / AMD GPU）
-----------------------------

.. py:class:: CudaCandidateScorer

   CUDA / ROCm 上的后端，对应 MLX 的 ``independent`` 模式：每个字段独立 prefill 完整 prompt。权重保持加载时的 dtype（默认 BF16），只在候选输出行上做 FP32 投影。

   显存不够时用 ``device_map`` 从主机内存流式加载权重。此时模块上的 ``weight`` 会变成 meta tensor，真实值在 ``_hf_hook.weights_map`` 里；``physical_weight`` 负责把它取回，否则候选投影会读到空指针。

.. warning::

   在 Gemma 3 的 512 token 滑动窗口上，Torch 2.8 的优化 SDPA 曾产出错误结果。源码对 Gemma 强制使用 ``eager`` 注意力（已与 CPU 和 math-only SDPA 对照验证），其余情况用 ``sdpa``。BF16 不被 GPU 支持时需显式传 ``dtype="float16"``。

``score`` 还记录每个字段的 ``prompt_token_sha256``，便于事后核对「打分时用的 prompt」是否与训练一致。

原生 Qwen 后端（Metal，约束解码）
---------------------------------

.. py:class:: QwenEnumScorer

   在 Apple Metal 上用**约束解码**打分：把输出强制限制在候选 token 上，只生成 1 个 token，读取其 logits。仅支持 ``enum`` 字段、最多 26 个候选；布尔字段需转成枚举处理。

   .. py:class:: TokenSetConstraint

      一个 ``LogitsProcessor``：把非候选 token 的 logit 设为 ``-inf``，候选位置保留原值。它不重新计算 logits，因此约束前后的概率分布一致。

   构造时强制所有参数都在 ``mps`` 设备上，并禁止 ``PYTORCH_ENABLE_MPS_FALLBACK=1``，确保真的走原生 GPU 而不是 CPU 回退。

   每次 ``decode_choice`` 都新建 ``GenerationConfig``（``max_new_tokens=1``、贪婪、无采样），避免 checkpoint 自带的惩罚参数改变分数。解码后有三道校验：

   1. 选中的 token 必须在候选集合内；
   2. 约束后有限 logits 的个数恰等于候选数；
   3. 候选位置的 logits 与原始 logits 逐值相等，softmax 结果一致。

二分类 logits
~~~~~~~~~~~~~

``binary_logits.summarize_logits`` 提供事实核查场景的概率汇总，它刻意区分两种口径：

.. list-table:: 两种概率口径
   :header-rows: 1
   :widths: 32 68

   * - 字段
     - 含义
   * - ``support_probability``
     - 只在 ``No`` / ``Yes`` 两个标签间归一化，表示"选哪个"
   * - ``yes_probability_full_vocab``
     - 在整个词表上归一化，表示 Yes token 独占多少概率质量

``qwen_native.py`` 是配套验证脚本：加载官方未量化的 Qwen3.5-4B（BF16）到 Metal，测速并确认参数全在 GPU 上，再对两条声明做事实核查。它不参与训练/推理主链路。

基线模型说明
------------

``parallel_scorer`` 与 ``enum_scorer`` 的默认模型是 Qwen3.5-4B / 4B 基线，**不是 Nimble 微调模型**。Nimble 是 Qwen3.5-9B 上的 LoRA adapter，必须先按 README 的步骤下载并合并权重，再把合并目录传给 scorer。MLX 后端不支持量化权重，也不支持直接加载 LoRA 文件夹。
