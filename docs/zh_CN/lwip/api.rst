.. _sec-api:

API 层
======

前面几章讲的都是协议栈内部：函数在 tcpip 线程里跑，回调直接由收包路径触发。应用代码不可能这样写，于是有了 API 层。这一层解决两个问题：怎么把请求安全地送进协议栈线程，以及怎么让应用用「顺序代码」而不是「回调」表达逻辑。

tcpip 线程
----------

``NO_SYS = 0`` 时，``tcpip_init`` 创建一个线程，线程函数是 :c:func:`tcpip_thread`，它的全部工作就是一个循环：从邮箱取消息、按类型处理、回到取消息。

.. list-table:: 消息类型
   :header-rows: 1
   :widths: 34 66

   * - 类型
     - 用途
   * - ``TCPIP_MSG_API``
     - netconn 请求，不需要返回值
   * - ``TCPIP_MSG_API_CALL``
     - netconn 请求，需要返回值并唤醒调用线程
   * - ``TCPIP_MSG_INPKT``
     - 网卡驱动送进来的收包
   * - ``TCPIP_MSG_CALLBACK``
     - 普通回调（``tcpip_callback``）
   * - ``TCPIP_MSG_TIMEOUT``
     - 在协议栈线程里注册定时器

.. c:function:: err_t tcpip_callback(tcpip_callback_fn function, void *ctx)

   把一个函数投递到 tcpip 线程执行。

   :param function: 待执行的函数，签名是 ``void (*)(void *ctx)``。
   :param ctx: 传给函数的参数。
   :return: ``ERR_OK`` 表示已投递；邮箱满时会阻塞等待，所以不要在中断里调用它。

.. c:function:: err_t tcpip_try_callback(tcpip_callback_fn function, void *ctx)

   非阻塞版本：邮箱满时立刻返回 ``ERR_MEM``。中断上下文只能用这个（或 ``tcpip_callbackmsg_trycallback_fromisr``）。

.. c:function:: err_t tcpip_callback_wait(tcpip_callback_fn function, void *ctx)

   投递并阻塞到函数执行完毕。适合「必须确认操作完成」的场合，代价是一次上下文切换。

.. note::

   驱动收包时最常犯的错误是直接调用 ``netif->input`` 而 ``input`` 指向 ``ethernet_input``——这等于在中断里跑整个协议栈。正确做法是把 ``netif->input`` 设为 :c:func:`tcpip_input`，由它投递到协议栈线程。

netconn
-------

netconn 是「顺序式 API」：每个函数都阻塞到操作完成，失败返回错误码。它内部就是上面那套消息机制。

.. c:struct:: netconn

   连接句柄。一个 netconn 对应一个底层 pcb，外加一对收发邮箱。

   .. c:member:: struct netconn *next

      链表指针，所有 netconn 挂在 ``netconns`` 上，便于统一清理。

   .. c:member:: enum netconn_type type

      连接类型：``NETCONN_TCP`` / ``NETCONN_UDP`` / ``NETCONN_RAW`` 与地址族的组合。

   .. c:member:: enum netconn_state state

      对外状态：``NETCONN_NONE`` / ``WILDCARD`` / ``LISTEN`` / ``CONNECTED`` / ``CLOSED``。

   .. c:member:: void *pcb

      底层控制块指针。实际类型由 ``type`` 决定，是 ``tcp_pcb`` / ``udp_pcb`` / ``raw_pcb`` 三选一的匿名联合体，取错字段就是内存踩踏。

   .. c:member:: sys_mbox_t recvmbox

      接收邮箱。TCP 里放的是 pbuf 指针，UDP 里放的是 netbuf。

   .. c:member:: sys_mbox_t acceptmbox

      监听连接上的新连接队列。

   .. c:member:: err_t pending_err

      记录最近一次错误，由 :c:func:`netconn_err` 读取并清除。

.. list-table:: netconn 常用调用
   :header-rows: 1
   :widths: 34 66

   * - 函数
     - 说明
   * - ``netconn_new``
     - 创建句柄，不建立连接
   * - ``netconn_bind`` / ``netconn_connect``
     - 绑定本地 / 连接对端（TCP 会阻塞到握手完成）
   * - ``netconn_listen`` / ``netconn_accept``
     - 监听 / 取新连接
   * - ``netconn_recv``
     - 收数据，返回 netbuf；对端关闭时返回 ``ERR_CLOSED``
   * - ``netconn_write``
     - 写数据，``NETCONN_COPY`` 决定是否拷贝
   * - ``netconn_close`` / ``netconn_delete``
     - 关闭连接 / 释放句柄

.. code-block:: c
   :caption: netconn 写一个 TCP 客户端

   struct netconn *conn = netconn_new(NETCONN_TCP);
   if (netconn_connect(conn, &addr, 80) == ERR_OK) {
       netconn_write(conn, "GET / HTTP/1.0\r\n\r\n", 18, NETCONN_COPY);

       struct netbuf *buf;
       while (netconn_recv(conn, &buf) == ERR_OK) {
           void *data;
           u16_t len;
           netbuf_data(buf, &data, &len);
           fwrite(data, 1, len, stdout);
           netbuf_delete(buf);
       }
   }
   netconn_delete(conn);

socket 层
---------

socket 层把 BSD 调用翻译成 netconn 调用，让现成代码几乎不改就能跑。每个描述符对应一个 ``struct lwip_sock``，描述符就是 ``sockets[]`` 数组的下标。

.. list-table:: 映射关系
   :header-rows: 1
   :widths: 26 30 44

   * - BSD 接口
     - lwIP 实现
     - 底层动作
   * - ``socket``
     - ``lwip_socket``
     - ``netconn_new`` 并分配描述符
   * - ``connect`` / ``bind`` / ``listen``
     - ``lwip_connect`` 等
     - 对应的 ``netconn_*``
   * - ``accept``
     - ``lwip_accept``
     - ``netconn_accept`` 再包一层描述符
   * - ``read`` / ``recv`` / ``recvfrom``
     - ``lwip_recv`` 等
     - ``netconn_recv`` 并处理 ``MSG_PEEK``、``MSG_DONTWAIT``
   * - ``write`` / ``send`` / ``sendto``
     - ``lwip_send`` 等
     - ``netconn_write`` / ``netconn_send``
   * - ``close``
     - ``lwip_close``
     - ``netconn_close`` + 释放描述符

.. c:function:: int lwip_select(int maxfdp1, fd_set *readset, fd_set *writeset, fd_set *exceptset, struct timeval *timeout)

   等待一组描述符就绪。

   实现上没有内核事件，而是「扫描 + 等待」：先把等待块挂到全局链表 ``select_cbs``，然后遍历所有描述符询问状态，都没有就绪就睡在信号量上，等 :c:func:`event_callback` 唤醒后重新扫描。因此描述符越多，单次扫描越慢。

.. c:function:: int lwip_poll(struct pollfd *fds, nfds_t nfds, int timeout)

   与 select 同义，接口更紧凑，且不受 ``FD_SETSIZE`` 限制。

.. warning::

   ``FD_SETSIZE`` 默认 10（可在 lwipopts.h 里改），它限制的是 **单个 fd_set 能表示的描述符编号**，而不是描述符总数。描述符编号超过 ``FD_SETSIZE`` 时 ``FD_SET`` 会越界写内存——这是移植代码时最常见的崩溃原因之一。

RAW 与 API 的选择
-----------------

.. list-table:: 什么时候用哪一层
   :header-rows: 1
   :widths: 20 39 41

   * - 场景
     - 推荐
     - 理由
   * - 裸机、无 RTOS
     - RAW
     - 没有线程就不需要邮箱，回调即调用
   * - 有 RTOS、逻辑较复杂
     - netconn
     - 顺序代码易读，错误处理集中
   * - 移植既有 socket 程序
     - socket
     - 改动最小
   * - 对 RAM 极敏感
     - RAW
     - netconn 每个连接要两个邮箱，socket 还要描述符表
   * - 需要多线程共享同一连接
     - netconn + ``LWIP_NETCONN_FULLDUPLEX``
     - 该选项允许一个线程读、另一个线程写
