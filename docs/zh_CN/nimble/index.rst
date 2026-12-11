Bespoke Nimble 决策模型源码手册
===============================

Nimble 把一段文本和一个 schema 变成一组**类型化决策**：schema 列出要回答的问题，每个问题要么是枚举（从一个固定列表里选一项），要么是布尔（真假二选一）；Nimble 返回选中的答案以及每个候选的概率。它不做思维链、不生成 JSON，而是直接读取模型在候选 token 上的 logits，用 softmax 换算成概率，因此速度极快。

本手册面向想读懂或二次开发这套源码的工程师。对应的源码版本为仓库 ``nimble-main``（Nimble v4.1 系列），核心实现集中在 ``nimble/scoring/`` 与 ``nimble/serving/`` 两个目录。书中所有函数签名与行为细节均以该版本源码为准，且已在源码中加入中文注释辅助阅读。

.. list-table:: 本手册覆盖的能力
   :header-rows: 1
   :widths: 18 30 52

   * - 能力
     - 入口
     - 说明
   * - Schema
     - ``validate_schema`` / ``parse_schema``
     - 定义字段、类型与候选项，严格校验，拒绝重复键与非有限数
   * - Prompt
     - ``prepare_prompts``
     - 把 schema 展开为「共享前缀 + 每字段后缀」的 token 布局
   * - 打分
     - ``ParallelScorer`` / ``CudaCandidateScorer`` / ``QwenEnumScorer``
     - MLX、CUDA/ROCm、原生 Qwen（Metal）三套后端
   * - 标定
     - ``resolve_temperature``
     - 按 checkpoint 身份解析拟合温度，只改概率锐度不改答案
   * - 服务
     - ``NimbleCompiler`` / ``make_app``
     - 把请求编译成训练 prompt，经 SGLang 后端提供 HTTP API
   * - 契约
     - ``candidate_schema`` / ``release_contract``
     - 用源码哈希与编码契约保证线上线下 prompt 逐字节一致

.. note::

   **阅读约定**：文中 ``schema`` 指一个描述字段的字典；标记为「内部」的函数是源码里不对外承诺的实现细节，理解它们有助于判断边界行为。示例代码默认已 ``from nimble.scoring... import ...``。

全书结构如下：「设计与数据结构」建立类型化决策与候选码的模型；「Schema 校验」与「Prompt 构造」讲清从输入到 token 布局的主链路；「打分后端」逐一说明 MLX、CUDA 与原生 Qwen 三条推理路径；「概率温度」解释标定规则；「在线服务」串起编译与 API；附录 A 速查公共接口，附录 B 汇总术语。

.. toctree::
   :maxdepth: 2

   overview
   schema
   prompt
   scoring
   calibration
   serving
   appendix_api
   appendix_glossary
