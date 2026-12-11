.. _sec-api:

公共 API 参考
=============

本章逐个说明 ``multi_button.h`` 中的全部公共函数。参数中的 ``handle`` 均指由调用者分配并已初始化的按键句柄；除特别说明外，传入 ``NULL`` 不会造成崩溃，函数会直接返回安全值。

生命周期
--------

.. c:function:: void button_init(Button *handle, uint8_t (*pin_level)(uint8_t), uint8_t active_level, uint8_t button_id)

   初始化按键句柄。内部用 ``memset`` 清零整个结构，再写入读取函数、有效电平与编号，最后把状态设为 ``BTN_STATE_IDLE``。

   :param handle: 按键句柄，由调用者分配，不能为 ``NULL``。
   :param pin_level: 读取 GPIO 电平的函数，参数是按键编号，返回当前电平。
   :param active_level: 按下时的电平，0 为低有效，1 为高有效。
   :param button_id: 按键编号，会原样传给 ``pin_level``。
   :return: 无。

   ``handle`` 或 ``pin_level`` 为空时直接返回，不做任何修改。由于整块内存被清零，之前注册的回调与 ``user_data`` 都会丢失，因此 init 之后必须重新 :c:func:`button_attach`。本函数不把句柄加入链表，需要另外调用 :c:func:`button_start`。

.. c:function:: int button_start(Button *handle)

   把句柄挂入全局工作链表。采用头插法，时间复杂度 O(1)，遍历与插入都在锁内完成。

   :param handle: 已初始化的按键句柄。
   :return: 0 表示成功；-1 表示该句柄已在链表中；-2 表示句柄为 ``NULL``。

   重复调用不会造成链表环，而是返回 -1。只有 start 成功的按键才会被 :c:func:`button_ticks` 驱动。

.. c:function:: void button_stop(Button *handle)

   把句柄从工作链表中摘除。使用「指针的指针」遍历，摘链时无需前驱节点。

   :param handle: 要摘除的按键句柄。
   :return: 无。

   ``handle`` 为空时直接返回。本函数只清除 ``next`` 指针，不复位状态、不清除回调，因此重新 start 后状态机会从上次停下的地方继续；需要从头开始时请配合 :c:func:`button_reset`。在回调中调用本函数是安全的。

.. c:function:: void button_ticks(void)

   后台驱动入口。每次调用遍历工作链表，对每个按键执行一次状态机推进。

   :return: 无。

   必须按 ``TICKS_INTERVAL`` 周期调用，默认 5 毫秒，可在定时中断、主循环或 RTOS 任务中调用，回调就在调用者所在的上下文执行。取链表头与缓存 ``next`` 时会短暂持锁，而 ``button_handler`` 在锁外执行，因此回调里增删按键不会死锁。

事件注册
--------

.. c:function:: void button_attach(Button *handle, ButtonEvent event, BtnCallback cb, void *user_data)

   为指定事件注册回调。

   :param handle: 按键句柄。
   :param event: 事件类型，必须是小于 ``BTN_EVENT_COUNT`` 的有效枚举值。
   :param cb: 回调函数指针。
   :param user_data: 传给回调的用户上下文，按按键存储。
   :return: 无。

   ``handle`` 为空或 ``event >= BTN_EVENT_COUNT`` 时直接返回。同一按键的所有回调共享同一个 ``user_data``，后一次 attach 会覆盖前一次写入的值；如果需要按事件区分上下文，请在自己的结构体里编码。

.. c:function:: void button_detach(Button *handle, ButtonEvent event)

   注销指定事件的回调，只把对应槽位置为 ``NULL``，不触碰 ``user_data``。

   :param handle: 按键句柄。
   :param event: 要注销的事件类型。
   :return: 无。

   ``handle`` 为空或事件越界时直接返回。

查询与辅助
----------

.. c:function:: ButtonEvent button_get_event(Button *handle)

   读取按键最近一次写入的事件字段。

   :param handle: 按键句柄。
   :return: 当前事件；``handle`` 为空时返回 ``BTN_NONE_PRESS``。

   读取动作不会清除事件，因此同一事件可能被连续读到多次。轮询方式应自行与上次读到的值比较，尤其是每 tick 都会重写事件字段的 ``BTN_LONG_PRESS_HOLD``。

.. c:function:: uint8_t button_get_repeat_count(Button *handle)

   读取连击计数。

   :param handle: 按键句柄。
   :return: 0 至 ``PRESS_REPEAT_MAX_NUM`` 之间的计数；``handle`` 为空时返回 0。

   在 ``BTN_PRESS_REPEAT`` 回调中读取最有意义。计数为 1 对应单击候选，2 对应双击候选，3 及以上需由业务自行判断。

.. c:function:: int button_is_pressed(Button *handle)

   查询按键当前是否处于按下状态。比较的是消抖后的 ``button_level`` 与 ``active_level``。

   :param handle: 按键句柄。
   :return: 1 表示按下，0 表示未按下，-1 表示句柄为空。

.. c:function:: void button_reset(Button *handle)

   把按键状态机强制复位到空闲态。

   :param handle: 按键句柄。
   :return: 无。

   会清除 ``state``、``ticks``、``repeat``、``event`` 与 ``debounce_cnt``，但**保留**回调数组与 ``user_data``，也不会把句柄从链表摘除。适用于页面切换、休眠唤醒等需要丢弃旧状态的场合。

内部函数
--------

以下两个函数是 ``multi_button.c`` 中的 ``static`` 实现，外部不可见，列出仅为帮助理解边界行为。

.. c:function:: static void button_handler(Button *handle)

   状态机核心。按「采样电平、累计 tick、消抖、状态分派、触发回调」的固定顺序处理一个按键。由 :c:func:`button_ticks` 对链表中每个句柄调用一次。

.. c:function:: static inline uint8_t button_read_level(Button *handle)

   读取电平的薄封装，实际调用 ``handle->hal_button_level(handle->button_id)``。把采样集中到一处，替换硬件抽象层时只需改这一行。

返回值速查
----------

.. list-table:: 带返回值的接口
   :header-rows: 1
   :widths: 51 49

   * - 接口
     - 返回值
   * - :c:func:`button_start`
     - 0 成功，-1 已存在，-2 参数为空
   * - :c:func:`button_get_event`
     - 事件枚举，空句柄为 ``BTN_NONE_PRESS``
   * - :c:func:`button_get_repeat_count`
     - 连击计数，空句柄为 0
   * - :c:func:`button_is_pressed`
     - 1 按下，0 未按下，-1 参数为空
