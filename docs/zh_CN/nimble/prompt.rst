.. _sec-prompt:

Prompt 构造
===========

Prompt 构造是把「上下文 + schema」变成后端可直接消费的 token 布局的过程。它是整条链路上最关键的一步：决定了能否共享 prefill、候选码是否真的是单 token、以及线上线下的 prompt 是否一致。

PreparedPrompts 结构
--------------------

``prepare_prompts`` 返回一个 ``PreparedPrompts``，包含六个列表：

.. py:class:: PreparedPrompts

   .. py:attribute:: names
      字段名列表，顺序与 schema 一致。

   .. py:attribute:: choices
      每字段的候选项列表，与 ``names`` 对齐。

   .. py:attribute:: prefix_ids
      所有字段共享的 token 前缀。

   .. py:attribute:: suffix_ids
      每字段各自的 token 后缀。

   .. py:attribute:: full_ids
      每字段完整 prompt 的 token 序列（用于独立模式）。

   .. py:attribute:: candidate_ids
      每字段候选码在回答边界处的 token id 列表。

构造流程
--------

.. code-block:: none
   :caption: prepare_prompts 的处理步骤

   校验 schema 与 context 非空
     -> 为每字段分配码本（A-Z 或扩展码）
     -> 渲染字段列表为 JSON（含 code/value/description）
     -> 拼成 content + "Requested field: <占位标记>"
     -> tokenizer.apply_chat_template 渲染成完整 chat
     -> 按占位标记切成 start / end
     -> 每字段 prompt = start + 字段名 + end
     -> 逐 token 求最长公共前缀
     -> 在回答边界验证候选码是单 token

字段列表的 JSON 里，每个选项被展开成如下结构：

.. code-block:: json
   :caption: 选项展开后的结构

   {"code": "A", "value": "HIGH", "description": "..."}

``code`` 是模型要输出的字母， ``description`` 来自 ``choice_descriptions`` （可选）。

占位标记切分
------------

源码用一个永远不会出现在真实字段里的标记 ``__PARALLEL_FIELD_TARGET__`` 作为切分点：

.. code-block:: python
   :caption: 占位标记与切分

   marker = "__PARALLEL_FIELD_TARGET__"
   content = safe_json({"context": context, "schema": fields}) + "\n\nRequested field: " + marker
   template = tokenizer.apply_chat_template(messages, tokenize=False,
                                            add_generation_prompt=True,
                                            enable_thinking=False)
   start, end = template.rsplit(marker, 1)
   prompts = [start + safe_json(name) + end for name in names]

这样所有 chat 控制 token（如 ``<|im_start|>``）都保留在模板里不被破坏，只有字段名替换占位符。

.. note::

   ``safe_json`` 会把 ``<`` 与 ``>`` 转成 ``\\u003c`` / ``\\u003e``。这不只是为了 JSON 合法性：若上下文里出现 ``</s>`` 之类的文本，未转义时会被误认为 chat 模板的控制标记，导致 prompt 结构被破坏。

最长公共前缀
------------

得到每字段的完整 token 序列 ``full_ids`` 后，源码逐 token 求它们的公共前缀：

.. code-block:: python
   :caption: 求共享前缀

   prefix = tokenizer.encode(start, add_special_tokens=False)
   for ids in full_ids:
       n = 0
       while n < min(len(prefix), len(ids)) and prefix[n] == ids[n]:
           n += 1
       prefix = prefix[:n]

若前缀为空则抛错——说明这些 prompt 没有可复用的部分，共享 prefill 失去意义。若最长 prompt 超过 ``max_input_tokens``，直接抛错且**不截断**：截断可能切掉候选码或字段名，产生看似合理实则错误的答案。

候选码边界校验
--------------

这是防止「候选 ≠ 单 token」的最后一道关。对每个字段，源码取出 prompt 的助手回答尾部，逐个把候选码拼上去重新编码：

.. code-block:: python
   :caption: 候选码单 token 校验

   combined = tokenizer.encode(tail + code, add_special_tokens=False)
   suffix = combined[len(ids):]
   if combined[:len(ids)] != ids or len(suffix) != 1 or suffix[0] in tokenizer.all_special_ids:
       raise ValueError(f"Choice code {code} is not one ordinary token at the answer boundary.")

条件有三：拼接后前缀不变、码部分恰好 1 个 token、该 token 不是特殊 token。最后还要求各候选的 token id 互不相同。``candidate_suffix`` 用 ``lru_cache`` 缓存结果，避免重复编码。

契约绑定
--------

提示词实现与模型权重通过哈希绑定，防止「换了 prompt 代码却仍用老 adapter」：

- ``schema_config.json`` 记录训练时用的提示词实现与码本；
- ``candidate_schema.source_hashes`` 计算当前三个 schema 模块的 sha256；
- ``validate_contract`` 逐项比对，不一致就抛错；
- ``release_contract.prompt_builder`` 校验通过后返回匹配的构造器。

.. warning::

   ``parallel_schema.py`` 与 ``extended_schema.py`` 的源码字节不能随意改动——已发布 adapter 的契约里记录了它们的 sha256。这也是为什么 255 候选的扩展逻辑被放进独立文件，而不是修改旧文件。
