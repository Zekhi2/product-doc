.. _sec-appendix-api:

附录 A　API 速查表
==================

本附录按模块分组列出核心公共接口，与 ``nimble-main`` 源码一一对应。签名、参数与行为细节见正文各章，这里只做速查。

Schema 与码本
-------------

.. list-table::
   :header-rows: 1
   :widths: 48 52

   * - 接口
     - 说明
   * - ``validate_schema(schema)``
     - 校验字段类型/描述/选项/额外键；``parallel_schema`` 上限 26，``extended_schema`` 上限 255
   * - ``parse_schema(text)``
     - 解析 JSON 文本，拒绝重复键与非有限数
   * - ``choices_for(field)``
     - 取字段候选；boolean 缺省 ``[False, True]``
   * - ``choice_key(value)``
     - 布尔值规范化为 ``"true"``/``"false"``，其它值原样返回
   * - ``codes_for(count, tokenizer=None)``
     - 取长度为 count 的候选码列表
   * - ``extended_codes(tokenizer)``
     - 构造并缓存 255 码本（单 token 大写字母）

Prompt 构造
-----------

.. list-table::
   :header-rows: 1
   :widths: 48 52

   * - 接口
     - 说明
   * - ``prepare_prompts(tokenizer, context, schema, max_input_tokens, system_role=True)``
     - 构造共享前缀 + 每字段后缀的 token 布局
   * - ``safe_json(value)``
     - JSON 序列化并转义尖括号，防止控制标记注入
   * - ``candidate_suffix(tokenizer, tail, codes)``
     - 校验并返回候选码在回答边界处的 token id
   * - ``PromptBuilder(model_path, tokenizer)``
     - 根据发布契约选出匹配的 prompt 构造器
   * - ``PreparedPrompts``
     - 含 names/choices/prefix_ids/suffix_ids/full_ids/candidate_ids 的数据结构

打分后端
--------

.. list-table::
   :header-rows: 1
   :widths: 48 52

   * - 接口
     - 说明
   * - ``ParallelScorer(...)``
     - MLX 后端；``score(context, schema, mode, field_batch_size)``
   * - ``ParallelScorer.evaluate(prepared, mode, field_batch_size)``
     - 返回候选 logits 与计时/显存统计
   * - ``broadcast_cache(prefix_cache, batch_size)``
     - 把共享前缀 cache 广播为多份分支 cache
   * - ``candidate_projection(hidden, weight, token_ids)``
     - 只投影候选输出行（FP32）
   * - ``CudaCandidateScorer(...)``
     - CUDA/ROCm 后端；每字段独立 prefill
   * - ``physical_weight(module)`` / ``execution_device(module)``
     - 处理 accelerate 卸载到主机内存的权重
   * - ``QwenEnumScorer(...)``
     - 原生 Qwen（Metal），约束解码逐字段打分
   * - ``TokenSetConstraint(token_ids)``
     - LogitsProcessor，屏蔽非候选 token
   * - ``decode_choice(model, inputs, token_ids, eos_id, pad_id)``
     - 解码 1 个 token，返回选中 id、原始 logits 与候选概率
   * - ``summarize_logits(logits, no_id, yes_id, input_tokens)``
     - 二分类概率汇总，区分标签概率与全词表概率

温度与契约
----------

.. list-table::
   :header-rows: 1
   :widths: 48 52

   * - 接口
     - 说明
   * - ``fitted_temperature(model_id, revision)``
     - 查表返回该 checkpoint 的拟合温度
   * - ``resolve_temperature(...)``
     - 按身份解析最终温度，处理 v2 覆盖
   * - ``served_temperature(ready)``
     - 服务启动时从 ``READY.json`` 解析温度
   * - ``candidate_schema.codes_for(count, tokenizer=None)``
     - 契约版候选码，>26 需要 tokenizer
   * - ``candidate_schema.source_hashes()``
     - 返回三个 schema 模块的 sha256
   * - ``encoding_contract(tokenizer)``
     - 生成完整编码契约（码本/token id/源码哈希）
   * - ``validate_contract(contract, tokenizer)``
     - 校验契约，返回该 checkpoint 的 prompt 构造器

在线服务
--------

.. list-table::
   :header-rows: 1
   :widths: 48 52

   * - 接口
     - 说明
   * - ``NimbleCompiler(tokenizer, max_prompt_tokens)``
     - 把 openjev 请求编译为训练 prompt
   * - ``NimbleCompiler.prepare(request)``
     - 输出 ``PreparedRequest``
   * - ``serialize(value)``
     - 字符串直用，其它类型转紧凑 JSON
   * - ``make_app(settings, service)``
     - 构造带 Nimble 补充路由的 HTTP app
   * - ``server.main()``
     - 启动 SGLang 后端与 API，并监听进程状态

兼容性
------

.. list-table::
   :header-rows: 1
   :widths: 48 52

   * - 接口
     - 说明
   * - ``compat.model_key(value)``
     - 把旧标识 ``openjeff`` 映射为 ``nimble``
   * - ``compat.response_path(directory)``
     - 在新旧响应文件名间选择存在的那个
   * - ``compat.evaluation_settings(saved)``
     - 只规范化重命名的元数据，保留数据集指纹
   * - ``compat.published_model_class(module)``
     - 兼容下载包里冻结的旧类名
