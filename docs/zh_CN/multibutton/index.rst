.. _sec-index:

MultiButton 多按键状态机源码手册
================================

MultiButton 是一个用 C99 编写的轻量级多按键状态机库，全部实现只有 ``multi_button.h`` 与 ``multi_button.c`` 两个文件，不依赖除 ``stdint.h`` 与 ``string.h`` 之外的任何库。它把一个 GPIO 电平采样函数包装成「按下、抬起、单击、双击、长按、连击」等事件，通过回调或轮询交给业务代码。本手册面向阅读或二次开发这套源码的嵌入式工程师，先讲清数据模型与状态机，再逐个说明公共接口，最后给出集成与构建要点。

手册内容对应的源码版本为 ``1.1.1``，书中的结构体字段、宏取值、函数签名与行为细节均以该版本源码为准。

.. list-table:: 本手册覆盖的能力
   :header-rows: 1
   :widths: 18 30 52

   * - 能力
     - 入口
     - 说明
   * - 初始化与生命周期
     - ``button_init`` / ``button_start`` / ``button_stop``
     - 由调用者提供按键内存，库用单向链表管理所有在册按键
   * - 驱动
     - ``button_ticks``
     - 周期调用一次，推进链表中每个按键的状态机
   * - 事件注册
     - ``button_attach`` / ``button_detach``
     - 按事件类型注册或注销回调，每个按键可携带一个用户上下文
   * - 事件消费
     - 回调 / ``button_get_event``
     - 既可在回调中直接处理，也可在主循环中轮询当前事件
   * - 事件识别
     - 状态机内部
     - 数字消抖、单击与双击判定、长按开始与保持、连击计数
   * - 状态查询
     - ``button_get_repeat_count`` / ``button_is_pressed`` / ``button_reset``
     - 读取连击次数、当前电平与强制复位状态机
   * - 并发
     - ``MULTIBUTTON_THREAD_SAFE``
     - 可选的 RTOS 锁宏，裸机默认零开销

.. note::

   **阅读约定**：文中 ``handle->ticks`` 这类写法表示源码中的表达式；标记为「内部」的函数是 ``multi_button.c`` 里的 ``static`` 函数，不能直接调用，但理解它们有助于判断边界行为。示例代码默认已包含 ``multi_button.h`` 头文件。

全书结构如下：「设计与数据结构」建立按键对象、事件枚举与配置宏的概念；「状态机与时序」拆解消抖与状态转移的完整链路；「事件与回调」说明两种消费事件的方式及工程注意事项；「公共 API 参考」逐个给出函数签名与返回值；「集成与构建」给出移植、编译与编码要点；附录 A 是按功能分组的 API 速查表，附录 B 汇总术语。

.. toctree::
   :maxdepth: 2

   overview
   state_machine
   events
   api
   build
   appendix_api
   appendix_glossary
