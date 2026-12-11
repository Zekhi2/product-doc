.. _sec-serving:

在线服务
========

在线服务把 Nimble 的决策能力包成 HTTP API。它复用训练时的 prompt 构造逻辑，通过两层进程协作：GPU 后端跑 SGLang，轻量 API 层基于 openjev 的 ``create_app``，两者通过本地 HTTP 通信。

服务组成
--------

.. code-block:: none
   :caption: 两进程架构

   客户端 -> HTTP API (uvicorn, :8000)
               |  EvaluationService + NimbleCompiler
               v
             SGLang GPU 后端 (127.0.0.1:30000)
               -> 模型推理，返回候选 logits

``NimbleCompiler`` 负责把请求里的 ``Question`` 对象翻译成 Nimble schema，再调用训练时的 ``prepare_prompts`` 构造 prompt；``EvaluationService`` 调用后端拿到 logits；温度由 ``served_temperature`` 从 ``READY.json`` 解析。

请求编译
--------

.. py:class:: NimbleCompiler

   .. py:method:: prepare(request)

      遍历请求的每个问题，按类型映射成 schema 字段：

      .. list-table:: 问题到字段的映射
         :header-rows: 1
         :widths: 28 72

         * - 问题类型
           - 映射
         * - ``NoulQuestion``
           - ``boolean``，``choices=[False, True]``，真假描述来自 ``criteria``
         * - ``ChoiceQuestion``
           - ``enum``，选项来自 ``criteria`` 的键
         * - 其它
           - ``enum``，选项为 ``"0"``…``"n-1"``，描述来自 ``criteria`` 列表

      然后调用 ``prepare_prompts``，输出 openjev 的 ``PreparedRequest``：共享前缀 token + 每个分支的完整 token、候选 token id 与选项键。``serialize`` 把非字符串值转成紧凑 JSON，禁用 NaN，保证 prompt 稳定。

.. note::

   服务层直接使用 ``parallel_schema.prepare_prompts``（通过 ``compiler`` 导入），因此线上 prompt 与训练 prompt 完全一致。这也是为什么源码改动 schema 模块要格外小心——发布契约里记录了它的哈希。

API 层
------

``make_app`` 在 openjev 的 ``create_app`` 基础上补充：

- ``/`` 重定向到文档；
- ``/v1/models`` 返回模型信息；
- ``/v1/limits`` 返回各项限制：每题最多 26 个选项、最多 32 个问题、prompt 预算等；
- OpenAPI 示例里带上真实的 schema 与结果；
- 把温度设置为 ``served_temperature`` 的解析结果。

.. list-table:: 主要限制
   :header-rows: 1
   :widths: 34 66

   * - 限制
     - 默认值
   * - 每题候选数
     - ≤ 26
   * - 每请求问题数
     - ≤ 64
   * - 推理上下文长度
     - ``MAX_PROMPT_TOKENS + 1``
   * - prompt 预算（训练时）
     - 2048 token（可用 ``NIMBLE_MAX_PROMPT_TOKENS`` 放宽）

启动流程
--------

``server.main`` 的启动顺序：

1. 从 ``NIMBLE_MODEL_PATH`` 读取合并后的模型目录；
2. 读 ``schema_config.json``，用 ``parallel_schema.py`` 的 sha256 自检——不一致直接拒绝启动；
3. 从 ``READY.json`` 解析温度，构造 ``Settings``；
4. 启动 SGLang 子进程（端口 30000），参数含 BF16、flashinfer 注意力、CUDA graph 等；
5. 等待后端就绪，构造 ``NimbleCompiler`` 与 ``EvaluationService``；
6. 启动 uvicorn API（端口 8000），``monitor`` 协程监听 GPU 进程，一旦退出就关闭 API。

.. warning::

   这是一个**有状态**的服务：模型路径、温度、prompt 代码哈希在启动时一次性确定。修改 ``parallel_schema.py`` 或替换模型目录后必须重启服务；哈希自检会阻止带错 prompt 的代码上线。

编码注意事项
------------

源码注释为中文，文件为 UTF-8 无 BOM。Windows 简体中文环境下若用 Python 读取源码，请确保解释器以 UTF-8 读取（Python 3 默认如此）。文档构建 HTML 时用 Furo 主题，PDF 用 XeLaTeX + Fandol 中文字体，安装方式见仓库 README。

构建本书
--------

本书遵循仓库的多书多语言约定，源码位于 ``docs/zh_CN/nimble/``，用仓库根目录的 ``build.py`` 构建。

.. code-block:: bash
   :caption: 构建本书的 PDF 与网页

   # 只编中文的 nimble 书（PDF 走 XeLaTeX）
   python build.py pdf -l zh_CN -b nimble

   # 发布前用严格模式：任何 Sphinx 警告视为错误
   python build.py pdf -l zh_CN -b nimble --strict

   # 网页版（Furo 主题），便于快速预览
   python build.py html -l zh_CN -b nimble

产物位置为 ``docs/_build/zh_CN/nimble/pdf/nimble_zh.pdf``，LaTeX 中间文件集中在同目录的 ``_aux/`` 下。
