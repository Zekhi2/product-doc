.. _sec-appendix-api:

附录 A　API 速查表
==================

本附录按功能分组列出 ``multi_button.h`` 中的全部公共接口，函数签名、参数与行为细节见正文各章，这里只做速查。

生命周期
--------

.. list-table::
   :header-rows: 1
   :widths: 58 42

   * - 接口
     - 说明
   * - ``void button_init(...)``
     - 清零并初始化句柄，注入读电平函数与有效电平
   * - ``int button_start(Button *handle)``
     - 头插法加入工作链表，0 成功、-1 已存在、-2 参数为空
   * - ``void button_stop(Button *handle)``
     - 从链表摘除，只清 ``next``，不清状态与回调
   * - ``void button_ticks(void)``
     - 按 ``TICKS_INTERVAL`` 周期调用，推进所有按键的状态机

事件注册
--------

.. list-table::
   :header-rows: 1
   :widths: 58 42

   * - 接口
     - 说明
   * - ``void button_attach(...)``
     - 注册事件回调，``user_data`` 按按键存储
   * - ``void button_detach(...)``
     - 注销事件回调，只清空对应槽位

查询与辅助
----------

.. list-table::
   :header-rows: 1
   :widths: 58 42

   * - 接口
     - 说明
   * - ``ButtonEvent button_get_event(...)``
     - 读取当前事件，不会清除，空句柄返回 ``BTN_NONE_PRESS``
   * - ``uint8_t button_get_repeat_count(...)``
     - 读取连击计数，空句柄返回 0
   * - ``int button_is_pressed(Button *handle)``
     - 1 按下、0 未按下、-1 句柄为空
   * - ``void button_reset(Button *handle)``
     - 强制回到空闲态，保留回调与上下文

事件枚举
--------

.. list-table::
   :header-rows: 1
   :widths: 36 64

   * - 事件
     - 触发时机
   * - ``BTN_PRESS_DOWN``
     - 电平变为有效，每次按下一次
   * - ``BTN_PRESS_UP``
     - 电平离开有效，每次抬起一次
   * - ``BTN_PRESS_REPEAT``
     - 短按窗口内再次按下
   * - ``BTN_SINGLE_CLICK``
     - 窗口超时且连击数为 1
   * - ``BTN_DOUBLE_CLICK``
     - 窗口超时且连击数为 2
   * - ``BTN_LONG_PRESS_START``
     - 按住超过 ``LONG_TICKS``，一次长按只触发一次
   * - ``BTN_LONG_PRESS_HOLD``
     - 长按保持期间每 tick 一次，默认 200 Hz
   * - ``BTN_EVENT_COUNT`` / ``BTN_NONE_PRESS``
     - 哨兵值与无事件值，均不可注册回调

配置宏
------

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - 宏
     - 说明与默认值
   * - ``TICKS_INTERVAL``
     - tick 周期，默认 5 ms，须与定时器实际周期一致
   * - ``DEBOUNCE_TICKS``
     - 消抖深度，默认 3，最大 7
   * - ``SHORT_TICKS``
     - 短按窗口，默认 ``300 / TICKS_INTERVAL``
   * - ``LONG_TICKS``
     - 长按阈值，默认 ``1000 / TICKS_INTERVAL``
   * - ``PRESS_REPEAT_MAX_NUM``
     - 连击上限，默认 15，最大 15
   * - ``MULTIBUTTON_THREAD_SAFE``
     - 是否启用 RTOS 锁，默认关闭
   * - ``MULTIBUTTON_LOCK()`` / ``MULTIBUTTON_UNLOCK()``
     - 启用线程安全时必须提供的锁宏
