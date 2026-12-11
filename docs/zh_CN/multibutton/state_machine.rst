.. _sec-state-machine:

状态机与时序
============

所有事件都由内部函数 ``button_handler`` 产生。它不能被外部调用，只由 :c:func:`button_ticks` 对链表中的每个按键逐个触发。理解它的执行顺序，就能准确判断某个事件在什么时刻产生、又会重复多少次。

一次 tick 的处理顺序
--------------------

每次 :c:func:`button_ticks` 调用都会完整走过下面这条链路，且对每个在册按键各走一遍。

.. code-block:: none
   :caption: button_ticks 到 button_handler 的调用层次

   button_ticks()
     -> 取链表头（加锁）
     -> 遍历链表：
          -> 提前缓存 next（加锁），随后释放锁
          -> button_handler(target)     在锁外执行
               -> button_read_level()   采样当前电平
               -> 非 IDLE 状态下 ticks++，到 UINT16_MAX 饱和
               -> 消抖：连续相同电平达到 DEBOUNCE_TICKS 次才确认翻转
               -> switch(state) 分派五个状态之一
          -> target = next

先采样、再计时、再消抖、最后分派，这个顺序不能颠倒：状态分支里判断的 ``button_level`` 是**已经消抖确认**的电平，因此不会因为一次毛刺就误触发事件。

采样在锁外进行，因此回调里可以安全地增删按键；而 ``next`` 在处理之前就已缓存，即使回调把当前节点摘除，遍历也不会漏掉后面的节点。

消抖
----

消抖采用连续计数法。每 tick 比较本次采样值与已确认的 ``button_level``：

- 两者不同时，``debounce_cnt`` 加一；累加到 ``DEBOUNCE_TICKS`` 才把新电平写入 ``button_level``，并把计数器清零；
- 两者相同时，计数器直接清零。

这意味着只有连续若干次采样都指向同一个新电平，才会被认定为真实的电平翻转。默认 ``DEBOUNCE_TICKS`` 为 3，在 5 毫秒周期下相当于 15 毫秒的消抖窗口。

.. warning::

   ``DEBOUNCE_TICKS`` 写入的是 3 位位域 ``debounce_cnt``，最大只能取 7。头文件里有编译期检查，超过 7 会直接报 ``#error``，避免静默溢出。

计时与饱和
----------

``ticks`` 是 16 位无符号数，只在状态大于 ``BTN_STATE_IDLE`` 时递增，每到 ``UINT16_MAX`` 就停止增长，不会回绕成 0。按默认 5 毫秒周期计算，65535 个 tick 约对应 327 秒，足够覆盖任何合理的按键操作。

状态转移全景
------------

.. code-block:: none
   :caption: 五状态转移关系（省略消抖前置条件）

                      按住超过 LONG_TICKS
              +--------------------------------> [LONG_HOLD]
              |                                       |  松开
   [IDLE] --按下--> [PRESS]                            |
      ^              |  松开                          v
      |              v                            [IDLE]
      |           [RELEASE] <---- 快速松开 ---- [REPEAT]
      |              |  超时结算                    |  按住超过 SHORT_TICKS
      |              v                              v
      +----------- [IDLE]                        [PRESS]

各状态的行为
------------

**IDLE**：电平变为有效即认为按下。写入 ``BTN_PRESS_DOWN`` 并触发回调，把 ``ticks`` 清零、``repeat`` 置 1，然后进入 ``PRESS``。若电平无效，只把事件刷成 ``BTN_NONE_PRESS``，便于轮询方式区分「当前没有事件」。

**PRESS**：若电平离开有效值，写入 ``BTN_PRESS_UP`` 并触发回调，``ticks`` 清零后进入 ``RELEASE``，开始短按窗口计时。若一直按住且 ``ticks > LONG_TICKS``，写入 ``BTN_LONG_PRESS_START`` 并触发回调，进入 ``LONG_HOLD``。注意长按开始只触发一次。

**RELEASE**：窗口内再次出现有效电平，先发 ``BTN_PRESS_DOWN``，再在 ``repeat`` 小于上限时加一并发 ``BTN_PRESS_REPEAT``，随后 ``ticks`` 清零、进入 ``REPEAT``。若 ``ticks > SHORT_TICKS`` 仍无再次按下，则按 ``repeat`` 结算：等于 1 发 ``BTN_SINGLE_CLICK``，等于 2 发 ``BTN_DOUBLE_CLICK``，然后回到 ``IDLE``。

.. note::

   结算发生在**超时那一刻**，而不是抬手那一刻。因此从松开到单击事件产生之间会有一段 ``SHORT_TICKS`` 的延迟，这是为「是否还有第二次按下」留出的观察窗口。

**REPEAT**：若本次快速松开且 ``ticks < SHORT_TICKS``，清零计时并回到 ``RELEASE``，继续等待下一次按下；若松开时已经超过短按窗口，连击序列结束，直接回到 ``IDLE``。若一直按住不放且 ``ticks > SHORT_TICKS``，则把 ``ticks`` 与 ``repeat`` 一并清零后退回 ``PRESS``，把这次当作一次全新的按下重新计算长按——这样连击之后立刻长按也能正确识别。

**LONG_HOLD**：只要电平仍有效，每个 tick 都写入并触发 ``BTN_LONG_PRESS_HOLD``；一旦松开，写入 ``BTN_PRESS_UP`` 并回到 ``IDLE``。属于非法状态的兜底分支会把状态强制复位到 ``IDLE``，防止状态机卡死。

时间参数一览
------------

.. list-table:: 默认阈值与事件关系
   :header-rows: 1
   :widths: 27 22 51

   * - 参数
     - 默认值
     - 影响的事件
   * - ``DEBOUNCE_TICKS``
     - 3 tick
     - 所有电平翻转的确认时机
   * - ``SHORT_TICKS``
     - 60 tick
     - 单击与双击的结算延迟、连击窗口
   * - ``LONG_TICKS``
     - 200 tick
     - ``BTN_LONG_PRESS_START`` 的触发时机
   * - HOLD 周期
     - 每 1 tick
     - ``BTN_LONG_PRESS_HOLD`` 的触发频率

.. warning::

   ``BTN_LONG_PRESS_HOLD`` 在保持期间每 tick 触发一次，默认频率为 200 Hz。如果回调里有耗时操作，应自行节流，例如在回调中计数，每 20 次才真正执行一次。
