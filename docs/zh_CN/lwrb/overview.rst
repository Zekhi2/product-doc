.. _sec-overview:

数据结构与核心模型
==================

LwRB 的实现围绕三个概念展开：一条按容量取模回绕的环形数组、两个各司其职的读写指针，以及一套把「数据先写好、指针后发布」变成可见顺序的原子内存序。这三件事决定了每个接口的行为边界，先在本章立住。

环形缓冲区模型
--------------

缓冲区本体是调用者提供的一段静态数组，库只保存它的起始地址与字节数。读写指针 ``r_ptr`` 与 ``w_ptr`` 指向「下一次读 / 写的位置」，都在 ``[0, size - 1]`` 范围内循环：增加到 ``size`` 就回绕到 ``0``。有效指针共有 ``size`` 种取值，读写两端由此形成一条环。

.. code-block:: none
   :caption: 容量为 8 的环形缓冲区在读写过程中的几个状态

   R、W 为读写指针，S = 8，有效取值范围 0..7：

     A 空：  R=W=0    -> 可写 7 字节（容量恒为 S-1）
     B 有数据： W>R   -> W-R = 4-0 = 4 字节
     C 满：  W==R-1  -> 7 == (0-1+8)%8，故 R=0、W=7 时满
     D 回绕： R>W   -> S-(R-W) = 8-(5-3) = 6 字节

三个不变量贯穿全库：

- **空**：``r_ptr == w_ptr``，两者相等即无可读数据。
- **满**：写指针的下一个位置就是读指针，即 ``(w_ptr + 1) % size == r_ptr``。
- **容量**：因为要用「留一个空位」来区分空与满，有效容量恒为 ``size - 1``。传入 ``uint8_t data[8]``，实际最多存 7 字节。

.. note::

   回绕运算在源码中不用取模，而是写成 ``if (ptr >= size) ptr -= size;`` 或 ``ptr = 0``。因为指针每次最多前进一个 ``len`` 且 ``len <= size``，一次减法即可回到合法范围，比除法取模快得多。

缓冲区句柄
----------

公共头文件里用 ``lwrb_t`` 描述一个缓冲区实例，全部状态都在这一个结构体里。

.. c:struct:: lwrb_t

   环形缓冲区句柄。一个实例对应一块用户数组与一对读写指针。

   .. c:member:: uint8_t *buff

      数据数组起始地址。仅当 ``buff != NULL`` 且 ``size > 0`` 时缓冲区才算已初始化，判断宏 ``BUF_IS_VALID`` 正是这两条加句柄非空。

   .. c:member:: lwrb_sz_t size

      数组字节数。实际可容纳 ``size - 1`` 字节，初始化后保持不变。

   .. c:member:: lwrb_sz_atomic_t r_ptr

      读指针（原子类型），指向下一个待读字节，仅读上下文修改。

   .. c:member:: lwrb_sz_atomic_t w_ptr

      写指针（原子类型），指向下一个待写字节，仅写上下文修改。

   .. c:member:: lwrb_evt_fn evt_fn

      事件回调指针，``NULL`` 表示不启用。

   .. c:member:: void *arg

      用户自定义参数，回调触发时原样传回，库不解释其含义。

尺寸类型 ``lwrb_sz_t`` 与原子尺寸类型 ``lwrb_sz_atomic_t`` 都是 ``unsigned long``，前者用于普通尺寸变量，后者用于读写指针。二者位宽刻意保持一致，避免指针与长度运算之间产生截断。

事件类型用枚举 ``lwrb_evt_type_t`` 表示，共三个值：``LWRB_EVT_READ``、``LWRB_EVT_WRITE``、``LWRB_EVT_RESET``，分别对应读、写、复位。回调类型为 ``void (*lwrb_evt_fn)(lwrb_t *buff, lwrb_evt_type_t evt, lwrb_sz_t bp)``，其中 ``bp`` 是本次实际读写的字节数，复位事件为 ``0``。

.. c:type:: lwrb_sz_t

   全库统一的尺寸类型，默认为 ``unsigned long``，用于长度、容量、字节数。

.. c:type:: lwrb_sz_atomic_t

   读写指针的原子类型。启用原子时是 ``atomic_ulong``，禁用 ``LWRB_DISABLE_ATOMIC`` 后退化为普通的 ``unsigned long``。

写链路与读链路
--------------

写入和读取是对称的两段式拷贝，因为数据可能跨越环的回绕点。以 ``lwrb_write_ex`` 为例：先算空闲长度并把请求量截断到空闲量，然后分两步搬运。

.. code-block:: none
   :caption: 一次跨回绕的写入

   步骤 1：从 w_ptr 到数组末尾的线性区，能写多少写多少
       tocopy = min(size - w_ptr, btw)
       memcpy(&buff[w_ptr], src, tocopy)

   步骤 2：若还有剩余，从数组开头（回绕区）继续写
       memcpy(buff, src + tocopy, btw - tocopy)

   步骤 3：写指针越过末尾则回绕到 0
   步骤 4：最后一次性把新 w_ptr 写回，并触发写事件

关键在于第 4 步：所有计算都在局部变量 ``w_ptr`` 上完成，读指针对端看到的是一个「旧值」或「新值」，绝不会看到写了一半的中间状态。读取链路 ``lwrb_read_ex`` 完全对称，只是把 ``w_ptr`` 换成 ``r_ptr``，把空闲量换成有效数据量。

.. c:macro:: LWRB_FLAG_WRITE_ALL

   写标志值 ``0x0001``。要求一次性写入全部 ``btw`` 字节，空间不足时整个操作失败并返回 ``0``，不写入任何数据。

.. c:macro:: LWRB_FLAG_READ_ALL

   读标志值 ``0x0001``。要求一次性读出全部 ``btr`` 字节，数据不足时整个操作失败并返回 ``0``。

内存序与原子访问
----------------

库在 ``lwrb.c`` 内部把 C11 原子操作封装成三个宏：``LWRB_INIT`` 初始化、``LWRB_LOAD`` 读取、``LWRB_STORE`` 写回。调用点上的内存序遵循一条清晰规则：

.. list-table:: 原子访问的内存序约定
   :header-rows: 1
   :widths: 34 22 44

   * - 场景
     - 内存序
     - 原因
   * - 读自己拥有的指针
     - ``relaxed``
     - 该指针只有本上下文修改，无需与其它上下文同步
   * - 读对方拥有的指针
     - ``acquire``
     - 与对方的 ``release`` 配对，确保能看到对方先写好的数据
   * - 发布自己更新的指针
     - ``release``
     - 保证数据拷贝排在指针发布之前，对端看到新指针时数据已就位

「谁拥有哪个指针」取决于调用上下文：写函数拥有 ``w_ptr``、读函数拥有 ``r_ptr``。于是在 ``lwrb_write_byte`` 里，``w_ptr`` 用 ``relaxed`` 读，判满时读 ``r_ptr`` 用 ``acquire``，写完数据后用 ``release`` 发布新 ``w_ptr``。这一组合正是无锁单写单读成立的基础。

.. warning::

   定义 ``LWRB_DISABLE_ATOMIC`` 后，三个宏退化为普通赋值，读写指针甚至不再是 ``volatile``。此时库内不剩任何顺序或可见性保证：编译器可能把数据拷贝重排到指针更新之后，对端就可能看到「指针已动、数据未到」的中间状态。是否加锁、加内存屏障、用 ``volatile`` 访问，完全成为应用的责任。

四类调用上下文
--------------

源码头文件把 API 按调用上下文分成四组。「上下文」指一个线程或一个中断——它可以多次调用函数，但不会与自己并发。

.. list-table:: 函数分组与线程安全
   :header-rows: 1
   :widths: 22 46 32

   * - 上下文
     - 典型函数
     - 并发规则
   * - 写上下文
     - ``lwrb_write``、``lwrb_write_ex``、``lwrb_write_byte``、``lwrb_advance``、``lwrb_get_linear_block_write_*``
     - 只改 ``w_ptr``，可与读上下文并行
   * - 读上下文
     - ``lwrb_read``、``lwrb_read_ex``、``lwrb_peek``、``lwrb_find``、``lwrb_skip``、``lwrb_read_byte``、``lwrb_get_linear_block_read_*``
     - 只改 ``r_ptr``（``peek`` 与 ``find`` 不改），可与写上下文并行
   * - 任意上下文
     - ``lwrb_is_ready``、``lwrb_get_arg``、``lwrb_get_free``、``lwrb_get_full``
     - 只读不改，返回某一时刻的快照
   * - 非线程安全
     - ``lwrb_init``、``lwrb_free``、``lwrb_reset``、``lwrb_set_evt_fn``、``lwrb_set_arg``
     - 应用须保证没有其它上下文正在使用缓冲区

两条最容易踩的边界：其一，多个写者或多个读者会破坏无锁前提，须由应用用互斥量保护；其二，写上下文里调用读函数（或反之）并发执行，同样需要加锁。快照类函数也要正确理解——:c:func:`lwrb_get_free` 从写上下文调用时结果保证是「至少」空闲的下限，从读上下文调用时可能刚返回就已经变小；:c:func:`lwrb_get_full` 对读上下文同理。

事件回调
--------

凡实际移动了读写指针的操作都会触发回调：写事件由 ``lwrb_write``、``lwrb_write_ex``、``lwrb_write_byte``、``lwrb_advance`` 触发，读事件由 ``lwrb_read``、``lwrb_read_ex``、``lwrb_read_byte``、``lwrb_skip`` 触发，``lwrb_reset`` 触发复位事件。``lwrb_peek`` 与 ``lwrb_find`` 不移动指针，因此不发事件。读写 ``0`` 字节（缓冲空或满）也不发事件。

回调在触发它的那个上下文里直接执行：写事件在写上下文、读事件在读上下文。两端并行时两个回调可能同时进入，因此回调实现必须是可重入的，典型用途是发信号量、写消息队列或打印调试信息，不要在回调里做耗时或阻塞操作。
