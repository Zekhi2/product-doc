.. _sec-overview:

设计与数据结构
==============

Nimble 的目标是把「模型的下一次 token 概率」直接变成「类型化决策」。围绕这个目标，源码做了三个关键选择：**候选先编码成单 token**、**共享前缀只 prefill 一次**、**提示词实现与 adapter 用哈希绑定**。这三点决定了后面每个模块的设计，先在本章立住。

决策模型
--------

Nimble 处理的输入是「上下文 + schema」，输出是每个字段的答案与概率。

.. list-table:: 字段类型
   :header-rows: 1
   :widths: 16 40 44

   * - 类型
     - 定义
     - 返回
   * - ``enum``
     - 给出 1~255 个非空字符串选项
     - 选中的一个字符串 + 每个选项的概率
   * - ``boolean``
     - 真假二选一，``choices`` 可省略（默认 ``[False, True]``）
     - 布尔值 + ``true``/``false`` 的概率

一个典型的 schema 与输出：

.. code-block:: python
   :caption: schema 与返回值

   schema = {
       "priority": {
           "type": "enum",
           "choices": ["HIGH", "LOW"],
           "description": "Urgency based on current business impact.",
       },
       "requires_review": {
           "type": "boolean",
           "description": "Whether customers cannot complete a purchase.",
       },
   }
   result = scorer.score("The payment service is down.", schema)
   # result["output"] == {"priority": "HIGH", "requires_review": True}

schema 必须是**扁平**的：只有一层字段名到字段定义的映射，没有嵌套字段。每个字段定义允许 ``type``、``description``、``choices``、``choice_descriptions`` 四个键，多一个都会在校验阶段被拒绝。

候选码与单 token 约束
---------------------

Nimble 不给每个选项生成一段文本，而是给每个选项分配一个**单 token 的码**，然后只读模型在答案位置对这些码的 logits。因此「一个候选 = 一个 token」是整套方法的地基。

.. list-table:: 两档候选码本
   :header-rows: 1
   :widths: 14 30 56

   * - 候选数
     - 码本
     - 实现
   * - ≤ 26
     - 大写字母 ``A`` … ``Z``
     - ``parallel_schema``，旧版提示词，字节级冻结
   * - 27~255
     - 26 字母 + 词表中 2~3 位纯大写字母 token
     - ``extended_schema``，扩展提示词

.. warning::

   码必须是**一个普通 token**，且不能是特殊 token。构造 prompt 时会在真实的「助手回答边界」逐个验证：把 ``tail + code`` 一起编码，检查 code 部分恰好是 1 个 token 且前缀不变。若 tokenizer 把某个码切碎，会直接抛错，而不是悄悄产出错误概率。

共享前缀与字段后缀
------------------

一个 schema 有多个字段，它们的上下文完全相同，只有末尾「Requested field: <字段名>」不同。源码把每个字段的完整 prompt 拆成：

.. code-block:: none
   :caption: prompt 的两段式结构

   [共享前缀 prefix_ids]  ← 上下文 + schema + 提示词，所有字段完全一致
   [字段后缀 suffix_ids]  ← 该字段名 + 助手回答模板，每字段不同

后端因此可以只做一次前缀 prefill，把 KV cache 广播成多份，再各自追加后缀。这就是 ``ParallelScorer`` 快的原因：上下文只读一次。

.. note::

   BPE 可能跨越文本边界合并 token。源码取所有完整 prompt 的**逐 token 最长公共前缀**作为 ``prefix_ids``，宁可把前缀截短，也不让边界处出现「不同字段编码不同」的情况——否则共享 cache 会给出错误结果。

模块地图
--------

.. list-table:: 核心模块
   :header-rows: 1
   :widths: 32 68

   * - 模块
     - 职责
   * - ``nimble.compat``
     - 读取重命名前的历史产物，把旧标识 ``openjeff`` 映射为 ``nimble``，不改磁盘文件
   * - ``nimble.paths``
     - 以 ``__file__`` 定位仓库根，避免依赖当前工作目录
   * - ``nimble.scoring.parallel_schema``
     - 旧版（≤26）schema 校验与共享前缀 prompt 构造，不依赖 ML 运行时
   * - ``nimble.scoring.extended_schema``
     - 扩展（≤255）码本与 prompt 构造，单独成文件以保护旧契约哈希
   * - ``nimble.scoring.serving_schema``
     - 门面：按最宽字段自动选旧版或扩展版构造器
   * - ``nimble.scoring.parallel_scorer``
     - MLX 后端，共享前缀 + 批量字段打分
   * - ``nimble.scoring.cuda_scorer``
     - CUDA/ROCm 后端，每字段独立 prefill
   * - ``nimble.scoring.enum_scorer``
     - 原生 Qwen（Metal），约束解码取 logits
   * - ``nimble.scoring.calibration``
     - 按 checkpoint 身份解析概率温度
   * - ``nimble.training.candidate_schema``
     - 版本化编码契约，训练时写入、推理时校验
   * - ``nimble.serving.compiler`` / ``server``
     - 请求编译与 HTTP 服务编排

「只读 logits、不生成文本」是理解全部源码的钥匙：无论哪套后端，最后一步都是「候选 logits → 除以温度 → softmax → 概率」，区别只在怎么拿到这些 logits。
