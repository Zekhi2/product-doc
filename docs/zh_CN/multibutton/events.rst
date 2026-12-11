.. _sec-events:

事件与回调
==========

库提供两种消费事件的方式：注册回调，由状态机在事件产生时主动调用；或者不注册回调，在主循环里用 :c:func:`button_get_event` 轮询。两种方式可以混用，但工程关注点不同。

两种消费方式
------------

**回调方式**　先 :c:func:`button_init`、再 :c:func:`button_attach`、然后 :c:func:`button_start`，最后保证 :c:func:`button_ticks` 被周期调用。事件发生时对应用户函数立即被执行，响应及时，是最常用的方式。

.. code-block:: c
   :caption: 回调方式的最小骨架

   static Button btn;

   void on_click(Button *btn, void *user_data)
   {
       (void)user_data;
       /* 这里执行业务逻辑，尽量短小 */
   }

   button_init(&btn, read_button_gpio, 0, 1);
   button_attach(&btn, BTN_SINGLE_CLICK, on_click, NULL);
   button_start(&btn);

   /* 5ms 定时器中断中调用 button_ticks() */

**轮询方式**　只 init 和 start，不注册任何回调，然后在主循环里读取 :c:func:`button_get_event`。由于事件字段不会被读取动作清除，同一事件会被连续读到，轮询代码需要自己与上次的事件比较，只在变化时处理。

.. code-block:: c
   :caption: 轮询方式读取事件

   static ButtonEvent last = BTN_NONE_PRESS;

   button_ticks();
   ButtonEvent now = button_get_event(&btn);
   if (now != BTN_NONE_PRESS && now != last)
   {
       handle_event(now);   /* 只处理新出现的事件 */
       last = now;
   }

轮询方式省去了回调上下文的限制，适合没有中断的主循环架构；代价是事件变化可能被轮询间隔掩盖，且需要自己维护「上一次」的值。

事件触发时机
------------

.. list-table:: 事件与触发条件
   :header-rows: 1
   :widths: 38 62

   * - 事件
     - 触发条件与频率
   * - ``BTN_PRESS_DOWN``
     - 空闲态或释放态中，消抖后的电平变为有效。每次按下触发一次
   * - ``BTN_PRESS_UP``
     - 按下态、连击态或长按保持态中电平离开有效值。每次抬起触发一次
   * - ``BTN_PRESS_REPEAT``
     - 短按窗口内再次按下。每次连击按下触发一次，紧随 ``BTN_PRESS_DOWN`` 之后
   * - ``BTN_SINGLE_CLICK``
     - 短按窗口超时且连击数为 1。每次单击结算时触发一次
   * - ``BTN_DOUBLE_CLICK``
     - 短按窗口超时且连击数为 2。每次双击结算时触发一次
   * - ``BTN_LONG_PRESS_START``
     - 按住时长超过 ``LONG_TICKS``。同一次长按只触发一次
   * - ``BTN_LONG_PRESS_HOLD``
     - 长按保持期间每 tick 触发一次，默认 200 Hz，频率最高
   * - ``BTN_NONE_PRESS``
     - 空闲态或无有效电平时写入 ``event`` 字段，不会触发回调

用户上下文
----------

每个回调都收到一个 ``void* user_data``，它由 :c:func:`button_attach` 传入并按**按键**存储，而不是按事件存储。也就是说，同一按键的所有事件回调共享同一个指针；后一次 attach 传入的值会覆盖前一次。需要按事件区分时，请在自己的上下文结构里带上事件标识。

.. code-block:: c
   :caption: 用 user_data 传递按键专属上下文

   typedef struct {
       int led_pin;
       int count;
   } MyContext;

   static MyContext ctx = { .led_pin = 13, .count = 0 };

   void on_click(Button *btn, void *user_data)
   {
       MyContext *c = (MyContext *)user_data;
       (void)btn;
       c->count++;
       /* 用 c->led_pin 控制对应 LED */
   }

   button_attach(&btn, BTN_SINGLE_CLICK, on_click, &ctx);

回调执行上下文
--------------

回调总是在 :c:func:`button_ticks` 的调用者上下文中执行。若 ``button_ticks`` 放在定时器中断里，所有回调就运行在中断上下文，此时回调必须短小、不得阻塞，通常只置标志位，把实际工作留给主循环；若在主循环或 RTOS 任务里调用，则没有 ISR 限制。

.. note::

   回调在锁**外**执行，这是刻意的设计。因此在回调里调用 :c:func:`button_start` 或 :c:func:`button_stop` 是安全的，不会与链表操作互锁。

实现三击与多击
--------------

库原生只结算单击和双击。连击数大于 2 时不会发更高阶的单击事件，但可以注册 ``BTN_PRESS_REPEAT``，在回调中读取 :c:func:`button_get_repeat_count` 自行判断。

.. code-block:: c
   :caption: 用连击计数实现三击

   void on_repeat(Button *btn, void *user_data)
   {
       (void)user_data;
       if (button_get_repeat_count(btn) == 3) {
           /* 三击：执行自定义逻辑 */
       }
   }

   button_attach(&btn, BTN_PRESS_REPEAT, on_repeat, NULL);

``BTN_SINGLE_CLICK`` 在 ``repeat`` 等于 1 时产生，``BTN_DOUBLE_CLICK`` 在等于 2 时产生；``repeat`` 达到 3 及以上时，按下过程中只有 ``BTN_PRESS_REPEAT`` 会触发。计数上限为 ``PRESS_REPEAT_MAX_NUM``，默认 15。

轮询方式
--------

不注册任何回调时，可在主循环里读取 :c:func:`button_get_event`。由于事件字段保持不变直到下一次状态转移，需要自行比较前后值。

.. code-block:: c
   :caption: 主循环中的轮询处理

   while (1)
   {
       button_ticks();
       ButtonEvent e = button_get_event(&btn);
       if (e != BTN_NONE_PRESS)
       {
           /* 按事件分派，注意 Long Hold 会连续多次读到 */
       }
       /* 主循环其余工作 */
   }

.. warning::

   ``BTN_LONG_PRESS_HOLD`` 每个 tick 都会重写事件字段。轮询方式下如果简单判断「事件不为 ``BTN_NONE_PRESS``」，长按期间会重复处理同一个事件，务必自己维护上次事件或加节流。
