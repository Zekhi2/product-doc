.. _sec-appendix-glossary:

附录 B　术语表
==============

.. glossary::
   :sorted:

   tick
      状态机的最小时间单位，由 :c:func:`button_ticks` 的一次调用推进。默认对应 5 毫秒，实际长度由 ``TICKS_INTERVAL`` 决定。

   按键句柄
      ``Button`` 结构体的实例，由调用者分配。库通过它保存电平、状态、计数、回调与链表指针，不为其申请或释放内存。

   有效电平
      表示按键处于按下状态的 GPIO 电平，由 ``active_level`` 指定。0 表示低有效，1 表示高有效，取决于硬件接线。

   消抖
      对电平翻转做连续多次采样确认的过程。只有连续 ``DEBOUNCE_TICKS`` 次读到相同的新电平，才会更新 ``button_level``。

   短按窗口
      从按键松开开始的一段 ``SHORT_TICKS`` 时间。在这段时间内再次按下会被计为连击；窗口耗尽仍未按下时才结算单击或双击。

   连击
      在短按窗口内连续多次按下的行为。连击计数由 ``repeat`` 字段记录，1 为单击候选、2 为双击候选，更大值由业务自行解释。

   长按保持
      按住时间超过 ``LONG_TICKS`` 后的状态。期间每个 tick 都会触发一次 ``BTN_LONG_PRESS_HOLD``，默认频率 200 Hz。

   哨兵值
      ``BTN_EVENT_COUNT`` 这样的枚举项，只表示数量边界，不是可注册的真实事件。把它传给事件注册接口会被静默拒绝。

   饱和
      ``ticks`` 计数到 ``UINT16_MAX`` 后停止增长而不是回绕为 0 的行为，避免长时间按住造成时间判定错乱。

   工作链表
      由 ``head_handle`` 指向的单向链表，串起所有 :c:func:`button_start` 成功的按键。库只在 ``start`` 与 ``stop`` 时改动它。

   用户上下文
      ``user_data`` 指向的业务数据。按按键存储，同一按键的所有回调共享，适合携带 LED 编号、计数器等按键专属信息。

   锁宏
      ``MULTIBUTTON_LOCK()`` 与 ``MULTIBUTTON_UNLOCK()``。默认展开为空；启用 ``MULTIBUTTON_THREAD_SAFE`` 后由用户提供，用于保护工作链表的增删与遍历。
