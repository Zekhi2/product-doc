.. _sec-schema:

Schema 校验与码本
=================

schema 是 Nimble 的唯一输入契约：调用方用它描述要回答的问题，源码用它构造 prompt。由于模型只看候选 token 的 logits，schema 的任何歧义都会被放大成错误决策，因此校验被做得非常严格——所有非法输入必须在构造 prompt 之前被拒绝。

字段定义
--------

schema 是一个非空字典，键为字段名（非空字符串），值为字段定义字典。字段定义只接受四个键：

.. list-table:: 字段定义的键
   :header-rows: 1
   :widths: 24 16 60

   * - 键
     - 必填
     - 约束
   * - ``type``
     - 是
     - ``enum`` 或 ``boolean``
   * - ``description``
     - 是
     - 非空字符串，说明字段含义
   * - ``choices``
     - enum 必填
     - 1~26（旧版）/255（扩展版）个非空字符串，不允许重复；boolean 可省略
   * - ``choice_descriptions``
     - 否
     - 字典，键必须是合法选项名，值为字符串说明

任何多余的键都会被 ``validate_schema`` 拒绝：

.. code-block:: none
   :caption: 合法与非法的字段定义

   合法：{"sentiment": {"type": "enum", "choices": ["pos", "neg"],
                    "description": "Overall tone."}}
   非法：{"x": {"type": "string", ...}}          # type 只能是 enum/boolean
   非法：{"x": {"type": "enum", ..., "extra": 1}} # 多余的键

布尔字段的选项固定为 ``False`` / ``True`` 各一次；输出字典里用 ``choice_key`` 把它们规范化成 ``"false"`` / ``"true"`` 字符串键，而 ``enum`` 选项保持原字符串。

两套校验实现
------------

源码里有两份几乎相同的校验函数，差别只在枚举选项上限：

.. list-table:: ``validate_schema`` 对照
   :header-rows: 1
   :widths: 28 30 42

   * - 模块
     - 枚举上限
     - 备注
   * - ``parallel_schema.validate_schema``
     - 26
     - 旧版，与已发布 adapter 的提示词契约绑定，**不可改动**
   * - ``extended_schema.validate_schema``
     - 255
     - 扩展版，服务层 ``serving_schema`` 统一用它做入口校验

.. py:function:: validate_schema(schema)

   严格校验 schema。任一条不满足即抛 ``ValueError``：

   - schema 自身是非空字典；
   - 字段名是非空字符串，字段定义是字典；
   - ``type`` 为 ``enum`` 或 ``boolean``；
   - ``description`` 是非空字符串；
   - ``enum`` 的 ``choices`` 是非空字符串列表、无重复、长度在上限内；
   - ``boolean`` 的 ``choices`` 恰含 ``False`` 与 ``True`` 各一次；
   - ``choice_descriptions`` 的键都是合法选项名，值为字符串；
   - 没有多余的键。

解析 JSON
---------

.. py:function:: parse_schema(text)

   把 JSON 文本解析成 schema。相比标准 ``json.loads``，多两道防线：

   **拒绝重复键**：Python 的 ``json.loads`` 默认「后键覆盖前键」，若同一字段写了两遍会静默改变语义。这里用 ``object_pairs_hook`` 显式检查，重复键直接报错。

   **拒绝非有限数**：``NaN`` / ``Infinity`` 不是合法 JSON，也会让后续 softmax 失控，用 ``parse_constant`` 直接拒绝。

.. code-block:: python
   :caption: parse_schema 的两个钩子

   def unique(pairs):
       out = {}
       for k, v in pairs:
           if k in out:
               raise ValueError(f"Duplicate JSON key: {k}")
           out[k] = v
       return out

   def invalid(value):
       raise ValueError(f"Non-finite JSON constant: {value}")

   schema = json.loads(text, object_pairs_hook=unique, parse_constant=invalid)
   validate_schema(schema)

码本构造
--------

.. py:function:: codes_for(count, tokenizer=None)

   返回长度为 ``count`` 的候选码列表。``count <= 26`` 直接切 ``A-Z``，无需分词器；超过 26 才调用 ``extended_codes(tokenizer)``。

.. py:function:: extended_codes(tokenizer)

   构造扩展码本，结果按 tokenizer 用 ``lru_cache`` 缓存。从词表里筛出纯 ASCII 大写、长度 2~3 且**单独编码时恰好是一个 token** 的字符串，按「长度、字典序」排序，拼在 26 个字母后面，截取到 255 个。若分词器凑不够 255 个可用码，抛 ``ValueError``。

.. code-block:: none
   :caption: 码本层级

   A, B, ..., Z          (26 个单字母，旧版全部场景)
   AA, AB, ..., ZZ       (词表中存在的双字母单 token)
   AAA, ...              (三字母 token，凑足 255 为止)

.. warning::

   ``choice_key`` 把布尔选项转成小写字符串（``True`` → ``"true"``），用于 ``choice_descriptions`` 的键和结果字典的键。 ``enum`` 选项若本身是字符串，保留原样、大小写敏感。

线上门面
--------

``serving_schema`` 把两套实现合并成一个入口，按 schema 里**最宽字段**的选项数自动选择构造器：

.. code-block:: python
   :caption: serving_schema.prepare_prompts 的选择逻辑

   validate_schema(schema)                       # 用扩展版规则统一校验
   width = max(len(choices_for(f)) for f in schema.values())
   module = parallel_schema if width <= 26 else extended_schema

若所有字段 ≤26，继续用旧的 ``parallel_schema``，保证已部署 adapter 的训练提示词**字节级不变**；只要有一个字段超过 26，才整体切到 ``extended_schema`` 的短码本版本。
