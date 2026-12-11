.. _sec-overview:

设计与数据结构
==============

MultiButton 的设计目标可以概括为三条：调用者拥有内存、库只做状态推进、事件通过回调或轮询交付。整个实现里没有一次 ``malloc``，也没有平台相关的头文件，唯一需要业务提供的是一个读取 GPIO 电平的函数。这些选择决定了后面每个接口的行为，因此先在本章立住。

按键对象
--------

一个 ``Button`` 代表一个物理按键。它由调用者分配，库只在 ``button_start`` 时把它的 ``next`` 指针挂进全局链表，既不复制也不释放这块内存。

.. c:struct:: Button

   按键句柄结构。所有状态、计数、回调与硬件接口都收在这一个结构里。

   .. c:member:: uint16_t ticks

      当前状态已持续的 tick 数。仅在状态大于 ``BTN_STATE_IDLE`` 时递增，到 ``UINT16_MAX`` 饱和而不回绕。

   .. c:member:: uint8_t repeat : 4

      连击计数，取值 0 至 15。首次按下置 1，再次在窗口内按下时加一，达到 ``PRESS_REPEAT_MAX_NUM`` 后不再增加。

   .. c:member:: uint8_t event : 4

      最近一次产生的事件，供 :c:func:`button_get_event` 读取。读取不会清除它，同一事件可能被连续读到多次。

   .. c:member:: uint8_t state : 3

      状态机当前状态，取值见 `状态枚举`_。3 位位域决定了状态总数不超过 8。

   .. c:member:: uint8_t debounce_cnt : 3

      消抖计数器。连续读到相同新电平时累加，达到 ``DEBOUNCE_TICKS`` 后确认电平翻转并清零。

   .. c:member:: uint8_t active_level : 1

      有效电平，由硬件接线决定。0 表示低电平有效，1 表示高电平有效。

   .. c:member:: uint8_t button_level : 1

      经过消抖后的当前电平。它与 ``active_level`` 相等时，按键被认为处于按下状态。

   .. c:member:: uint8_t button_id

      按键编号。库通过 :c:member:`Button.hal_button_level` 读取电平时，会把它作为参数传入，便于一个读取函数服务多个按键。

   .. c:member:: uint8_t (*hal_button_level)(uint8_t button_id)

      硬件抽象层函数指针，由 :c:func:`button_init` 注入。库只通过它读电平，因此与具体 MCU 平台解耦。

   .. c:member:: BtnCallback cb[BTN_EVENT_COUNT]

      每种事件一个回调槽，值为 ``NULL`` 时该事件不触发调用。

   .. c:member:: void *user_data

      用户上下文指针，按「按键」而非按事件存储。同一按键的所有回调共享它，由 :c:func:`button_attach` 写入。

   .. c:member:: Button *next

      单向链表后继指针。所有已 ``button_start`` 的按键串成链表，由 :c:func:`button_ticks` 统一遍历。业务代码不应改动该字段。

.. c:type:: void (*BtnCallback)(Button *handle, void *user_data)

   事件回调签名。``handle`` 是触发事件的按键句柄，``user_data`` 是注册回调时传入的上下文指针。

事件枚举
--------

事件枚举有双重用途：作为 :c:func:`button_attach` 的数组下标，以及作为 :c:func:`button_get_event` 的返回值。

.. list-table:: ``ButtonEvent`` 取值
   :header-rows: 1
   :widths: 38 10 52

   * - 常量
     - 值
     - 含义
   * - ``BTN_PRESS_DOWN``
     - 0
     - 按键按下，消抖后的电平变为有效电平
   * - ``BTN_PRESS_UP``
     - 1
     - 按键抬起，消抖后的电平离开有效电平
   * - ``BTN_PRESS_REPEAT``
     - 2
     - 在短按窗口内再次按下，连击计数随之增加
   * - ``BTN_SINGLE_CLICK``
     - 3
     - 短按窗口耗尽且连击数为 1
   * - ``BTN_DOUBLE_CLICK``
     - 4
     - 短按窗口耗尽且连击数为 2
   * - ``BTN_LONG_PRESS_START``
     - 5
     - 按住时间超过 ``LONG_TICKS``，只触发一次
   * - ``BTN_LONG_PRESS_HOLD``
     - 6
     - 长按保持期间每个 tick 触发一次
   * - ``BTN_EVENT_COUNT``
     - 7
     - 哨兵值，表示事件总数，不可用于注册回调
   * - ``BTN_NONE_PRESS``
     - 8
     - 无事件，空闲态下或未按下时写入 ``event`` 字段

.. warning::

   ``BTN_EVENT_COUNT`` 与 ``BTN_NONE_PRESS`` 都不是可注册的事件。:c:func:`button_attach` 与 :c:func:`button_detach` 会用 ``event >= BTN_EVENT_COUNT`` 直接拒绝它们；把 ``BTN_NONE_PRESS`` 当成事件去注册会静默失败。

状态枚举
--------

状态机共有五个状态，每个状态内部先判断电平，再判断超时。

.. list-table:: ``ButtonState`` 取值
   :header-rows: 1
   :widths: 38 10 52

   * - 常量
     - 值
     - 含义
   * - ``BTN_STATE_IDLE``
     - 0
     - 空闲，等待有效电平出现
   * - ``BTN_STATE_PRESS``
     - 1
     - 已按下，等待抬起或长按超时
   * - ``BTN_STATE_RELEASE``
     - 2
     - 已抬起，在短按窗口内等待下一次按下
   * - ``BTN_STATE_REPEAT``
     - 3
     - 连击态，等待本次抬起并判断是否继续
   * - ``BTN_STATE_LONG_HOLD``
     - 4
     - 长按保持态，每个 tick 触发一次保持事件

配置宏
------

以下宏集中在 ``multi_button.h`` 顶部，可按工程需要修改。它们共同决定了事件判定的时间尺度。

.. list-table:: 编译期配置
   :header-rows: 1
   :widths: 38 16 46

   * - 宏
     - 默认值
     - 作用
   * - ``TICKS_INTERVAL``
     - 5
     - 定时中断周期（毫秒）。:c:func:`button_ticks` 必须按此周期调用
   * - ``DEBOUNCE_TICKS``
     - 3
     - 消抖深度。最大 7，因为 ``debounce_cnt`` 是 3 位位域
   * - ``SHORT_TICKS``
     - ``300 / TICKS_INTERVAL``
     - 短按窗口，默认 60 个 tick，用于结算单击与双击
   * - ``LONG_TICKS``
     - ``1000 / TICKS_INTERVAL``
     - 长按阈值，默认 200 个 tick
   * - ``PRESS_REPEAT_MAX_NUM``
     - 15
     - 连击计数上限，受 4 位位域限制

.. note::

   修改 ``TICKS_INTERVAL`` 时必须同步修改定时器的实际周期，否则所有以 tick 计的阈值都会失准。头文件对 ``DEBOUNCE_TICKS > 7`` 有编译期检查，配置越界会直接触发 ``#error``。

内存与所有权
------------

库的每个 ``Button`` 都由调用者持有，通常声明为全局或静态变量。:c:func:`button_init` 用 ``memset`` 把整个结构清零，因此 init 之后必须重新 :c:func:`button_attach` 注册回调；init 本身不会把句柄加入链表，也不会碰链表指针之外的业务数据。

:c:func:`button_start` 用头插法把句柄挂入全局链表，:c:func:`button_stop` 用「指针的指针」遍历摘链。stop 只清 ``next``，不清状态、不清回调，因此重新 start 后状态机会从上次停下的地方继续；需要干净地重来时应显式调用 :c:func:`button_reset`。

线程安全
--------

默认情况下 ``MULTIBUTTON_LOCK()`` 与 ``MULTIBUTTON_UNLOCK()`` 都展开为空，裸机环境没有任何额外开销。在 RTOS 中可在包含头文件之前定义 ``MULTIBUTTON_THREAD_SAFE``，并提供一对锁宏，此时 ``start`` / ``stop`` / ``ticks`` 的链表操作会被保护；若只定义了开关而未给出锁宏，头文件会报 ``#error``。

回调刻意安排在锁**外**执行，所以回调里调用 :c:func:`button_start` 或 :c:func:`button_stop` 不会死锁，普通互斥量即可，无需递归锁。
