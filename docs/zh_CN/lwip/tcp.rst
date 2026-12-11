.. _sec-tcp:

TCP
===

TCP 是这套源码里最复杂的部分，代码量占核心的六成以上。但它的结构其实很规整：一个状态机、两个队列（``unsent`` 与 ``unacked``）、一个接收窗口、一个重传定时器。把这几件事分开看，其余代码都是它们的细节填充。

控制块与队列
------------

.. c:struct:: tcp_pcb

   TCP 连接控制块。pcb 来自 ``MEMP_TCP_PCB`` 池，走到 CLOSED 状态后归还。

   .. c:member:: struct tcp_pcb *next

      链表中的下一个 pcb。pcb 只会挂在三条链表之一：``tcp_active_pcbs`` （活跃连接）、``tcp_tw_pcbs`` （TIME_WAIT）、``tcp_listen_pcbs`` （监听）。

   .. c:member:: enum tcp_state state

      连接状态，取值见下文的状态表。

   .. c:member:: u8_t prio

      优先级。内存不足时 ``tcp_kill_prio`` 从最低优先级的连接开始回收。

   .. c:member:: ip_addr_t local_ip

      本地地址（由 ``IP_PCB`` 宏引入），另有 ``remote_ip``。

   .. c:member:: u16_t local_port

      本地端口，**主机字节序**。网络字节序转换只在填头部时做，这一点和很多人想当然的假设不同。

   .. c:member:: u32_t rcv_nxt

      期望收到的下一个序号。收到的数据序号等于它才算「按序到达」，否则进乱序队列。

   .. c:member:: tcpwnd_size_t rcv_wnd

      接收窗口的可用空间。应用不 ``tcp_recved``，这个值就不会增长，对端最终会停发——这是「接收卡住」的典型原因。

   .. c:member:: u32_t snd_nxt

      下一个要发的序号。

   .. c:member:: u32_t snd_wnd

      对端通告的发送窗口，即「还能发多少没被确认的数据」。

   .. c:member:: struct tcp_seg *unsent

      待发队列：应用写进来、还没发出去的段。

   .. c:member:: struct tcp_seg *unacked

      已发待确认队列：发出去了、还在等 ACK 的段。只有它们占用重传定时器。

   .. c:member:: struct tcp_seg *ooseq

      乱序队列：序号超前、暂时接不上的段。``TCP_QUEUE_OOSEQ`` 关闭时不存在。

   .. c:member:: u8_t flags

      内部标志位，如 ``TF_ACK_DELAY`` （延迟 ACK 待发）、``TF_NODELAY`` （关闭 Nagle）、``TF_RTO`` （正在超时重传）。

.. c:struct:: tcp_seg

   一个 TCP 段：序号、标志、长度、选项位图，加一个 pbuf 指针。

   ``tcp_seg`` 与 pbuf 的关系是「一个段一个 pbuf（可能是一条 pbuf 链）」。分段发生在 :c:func:`tcp_write` 里，按 MSS 切。

状态机
------

.. list-table:: 连接状态
   :header-rows: 1
   :widths: 26 74

   * - 状态
     - 含义
   * - ``CLOSED``
     - 不存在连接。pcb 在此状态被释放
   * - ``LISTEN``
     - 监听中。此时 pcb 是 ``tcp_pcb_listen``，挂在 ``tcp_listen_pcbs``
   * - ``SYN_SENT``
     - 已发 SYN，等 SYN+ACK
   * - ``SYN_RCVD``
     - 收到 SYN 并回了 SYN+ACK，等对方 ACK
   * - ``ESTABLISHED``
     - 连接建立，可以收发数据
   * - ``FIN_WAIT_1`` / ``FIN_WAIT_2``
     - 本端已发 FIN，等对方确认 / 等对方发 FIN
   * - ``CLOSE_WAIT``
     - 对方已发 FIN，本端还没关
   * - ``CLOSING`` / ``LAST_ACK``
     - 双方同时关闭 / 本端已发 FIN 等最后确认
   * - ``TIME_WAIT``
     - 等 2MSL，防止旧报文干扰新连接。挂在 ``tcp_tw_pcbs``

.. code-block:: none
   :caption: 主动连接与被动打开

   主动（客户端）                         被动（服务端）
   CLOSED                                 CLOSED
     | tcp_connect -> 发 SYN                 | tcp_listen -> LISTEN
   SYN_SENT                                 LISTEN
     | 收到 SYN+ACK                          | 收到 SYN -> 发 SYN+ACK
   ESTABLISHED                             SYN_RCVD
                                              | 收到 ACK
                                            ESTABLISHED

状态迁移全部发生在 ``tcp_in.c``：``tcp_listen_input`` 处理 LISTEN 收到 SYN，``tcp_timewait_input`` 处理 TIME_WAIT，``tcp_process`` 处理其余状态的输入。状态机不合法时（比如在 ESTABLISHED 收到 SYN），协议栈回 RST 而不是报错。

建立连接
--------

.. c:function:: err_t tcp_connect(struct tcp_pcb *pcb, const ip_addr_t *ipaddr, u16_t port, tcp_connected_fn connected)

   主动连接。

   :param pcb: 由 :c:func:`tcp_new` 创建的控制块。
   :param ipaddr: 对端地址。
   :param port: 对端端口。
   :param connected: 握手成功的回调；失败时走 ``tcp_err`` 注册的回调。
   :return: ``ERR_OK`` 表示 SYN 已发出，``ERR_RTE`` 表示找不到路由，``ERR_MEM`` 表示发不出去。

.. c:function:: struct tcp_pcb *tcp_listen_with_backlog(struct tcp_pcb *pcb, u8_t backlog)

   把 pcb 转为监听状态。

   :param backlog: 半连接队列长度，超过后新 SYN 会被丢弃。
   :return: 新的监听 pcb（类型是 ``tcp_pcb_listen``），**原来的 pcb 已被释放**，必须用返回值替换旧指针。

这是 lwIP 里少数几个「函数内部释放参数」的接口，忘记接收返回值就会用到已释放的内存。

.. c:function:: err_t tcp_accept(struct tcp_pcb *pcb, tcp_accept_fn accept)

   注册新连接回调。回调里拿到的是一个 **全新的 pcb**，必须为它重新注册 ``tcp_recv`` 等回调，否则新连接收不到数据。

关闭连接
--------

.. c:function:: err_t tcp_close(struct tcp_pcb *pcb)

   正常关闭。

   :return: ``ERR_OK`` 表示已进入关闭流程；``ERR_MEM`` 表示发送队列满、FIN 排不进去，需要稍后重试。

   ``tcp_close`` 只是「请求关闭」：若还有未发完的数据，会先把 FIN 排到队尾，等数据发完、ACK 回来，pcb 才真正释放。因此调用之后 **不能** 再引用 pcb。

.. c:function:: void tcp_abort(struct tcp_pcb *pcb)

   中止连接：立刻发 RST 并释放 pcb，不触发任何回调。用于检测到协议错误或安全事件时强制断开。

.. c:function:: err_t tcp_shutdown(struct tcp_pcb *pcb, int shut_rx, int shut_tx)

   半关闭。``shut_rx`` 关闭接收方向（此后收到的数据直接丢弃），``shut_tx`` 关闭发送方向（发 FIN）。两个都为 1 时等价于 ``tcp_close``。

发送
----

发送分两步：应用写数据，协议栈择机发出。

.. c:function:: err_t tcp_write(struct tcp_pcb *pcb, const void *dataptr, u16_t len, u8_t apiflags)

   把数据放进发送队列。

   :param apiflags: ``TCP_WRITE_FLAG_COPY`` 表示拷贝一份（``dataptr`` 可以立刻复用）；不设则引用调用者的内存，**必须保证这块内存在 ACK 回来之前不被改写**。
   :param len: 长度上限受 ``tcp_sndbuf(pcb)`` 约束，超出会返回 ``ERR_MEM``。
   :return: ``ERR_OK`` 表示已入队；``ERR_MEM`` 表示发送缓冲不足，应等 ``tcp_sent`` 回调后再写。

.. c:function:: err_t tcp_output(struct tcp_pcb *pcb)

   把队列里的数据真正发出去。

   调用时机很重要：协议栈在收到 ACK、窗口更新、定时器到期时都会自动调用它，因此 **应用通常不需要手动调用**。手动调用只在「关掉 Nagle 且希望立刻发出」时才必要。

.. list-table:: 发送相关的宏与字段
   :header-rows: 1
   :widths: 36 64

   * - 名称
     - 含义
   * - ``tcp_sndbuf(pcb)``
     - 发送缓冲剩余空间，等于 ``TCP_SND_BUF - 未确认字节数``
   * - ``tcp_sndqueuelen(pcb)``
     - 队列里的段数，受 ``TCP_SND_QUEUELEN`` 限制
   * - ``TCP_WRITE_FLAG_MORE``
     - 告诉协议栈「后面还有数据」，用于抑制 Nagle 的延迟
   * - ``tcp_nagle_disable``
     - 关闭 Nagle 算法（等价于置 ``TF_NODELAY``），适合小包低延迟场景

分段与窗口的关系是：可发长度取「拥塞窗口 ``cwnd``、对端窗口 ``snd_wnd``、本机发送缓冲」三者最小，再按 MSS 切段。因此「``tcp_write`` 成功但数据迟迟不发」几乎总是窗口为 0，而不是代码有问题。

接收
----

.. code-block:: none
   :caption: 收到一个 TCP 段的处理顺序

   tcp_input
     |-- 校验和、长度、序号合法性
     |-- 找 pcb（四元组精确匹配，找不到则看有没有 LISTEN）
     |-- tcp_process      更新状态、处理 SYN/FIN/RST
     |-- tcp_receive      处理 ACK、窗口更新、数据
     |     |-- 序号 == rcv_nxt  -> 交给应用（tcp_recv 回调）
     |     `-- 序号 >  rcv_nxt  -> 进 ooseq 队列等前序数据
     `-- 必要时发 ACK（立即或延迟）

.. c:function:: void tcp_recved(struct tcp_pcb *pcb, u16_t len)

   告诉协议栈「应用已消费 ``len`` 字节」。

   这个调用 **必须** 有：接收窗口 ``rcv_wnd`` 只在 ``tcp_recved`` 之后才增长。漏掉的后果是对端发到窗口为 0 就停住，连接看起来「卡死」但并没有断。

.. c:type:: tcp_recv_fn

   数据到达回调的函数原型：
   ``err_t (*tcp_recv_fn)(void *arg, struct tcp_pcb *tpcb, struct pbuf *p, err_t err)``

   :param p: 收到的数据。返回 ``ERR_OK`` 表示应用接管，**必须自己 pbuf_free**；返回 ``ERR_MEM`` 表示暂时不收，协议栈保留数据稍后重试。
   :param err: 通常为 ``ERR_OK``。

   当 ``p`` 为 ``NULL`` 时表示对端已关闭（收到 FIN），此时应调用 ``tcp_close``。

关于延迟 ACK：lwIP 默认不立即回 ACK，而是攒到「收到第二个段」或「``TCP_TMR_INTERVAL`` 到期」再回，以减少小包。``TF_ACK_NOW`` 可以强制立刻回。

重传与拥塞控制
--------------

.. list-table:: 两种重传
   :header-rows: 1
   :widths: 24 34 42

   * - 触发条件
     - 动作
     - 拥塞窗口
   * - RTO 超时（``tcp_slowtmr`` 里 ``rtime`` 到期）
     - ``tcp_rexmit_rto``：把 ``unacked`` 整条搬回 ``unsent`` 队首重发
     - 降到 1 个 MSS，回到慢启动
   * - 三个重复 ACK
     - ``tcp_rexmit``：只重发丢失的那一段
     - ``tcp_rexmit_fast``：cwnd 减半 + 3MSS，进入快速恢复

RTO 的计算遵循 RFC 6298：用 Karn 算法排除重传样本，平滑 RTT 估计 ``sa`` 与偏差 ``sv`` 共同决定 ``rto = sa + 4*sv``，并做上下界裁剪（``TCP_RTO_MIN`` 与 ``TCP_RTO_MAX``）。

.. list-table:: 拥塞控制参数
   :header-rows: 1
   :widths: 24 76

   * - 变量
     - 作用
   * - ``cwnd``
     - 拥塞窗口。慢启动阶段每收到一个 ACK 加一个 MSS（指数增长），到 ``ssthresh`` 后改为线性增长
   * - ``ssthresh``
     - 慢启动阈值。超时重传时设为「在途字节数的一半」，快速重传时设为「在途字节数的一半」
   * - ``TF_INFR``
     - 快速恢复标志。置位期间收到重复 ACK 会继续膨胀 cwnd，而不是重新慢启动

需要说明的是：lwIP 实现的是 TCP Reno 的一个子集，没有实现 CUBIC 之类的现代算法，也没有 SACK 发送侧的完整支持（``LWIP_TCP_SACK_OUT`` 只影响接收侧通告）。在高丢包的长肥管道上吞吐不如 Linux，但在嵌入式局域网的典型场景里够用。

定时器与内存回收
----------------

.. list-table:: 两个 TCP 定时器
   :header-rows: 1
   :widths: 24 22 54

   * - 定时器
     - 周期
     - 职责
   * - ``tcp_fasttmr``
     - 250ms
     - 发延迟 ACK、处理待发的 FIN、调用应用注册的 ``tcp_poll`` 回调
   * - ``tcp_slowtmr``
     - 500ms
     - 超时重传、保活、零窗口探测、TIME_WAIT 回收、``tcp_poll`` 的间隔计数

内存紧张时的回收策略按「先浪费后有用」的顺序：先回收 ``TIME_WAIT`` （``tcp_kill_timewait``），再按状态回收（``tcp_kill_state``，优先 LAST_ACK），最后按优先级回收（``tcp_kill_prio``）。这套机制保证在池耗尽时，新连接仍有较大概率建立成功。

编程要点
--------

.. code-block:: c
   :caption: 一个最小的 TCP 客户端骨架

   static err_t on_recv(void *arg, struct tcp_pcb *pcb, struct pbuf *p, err_t err)
   {
       if (p == NULL) {
           /* 对端关闭 */
           tcp_close(pcb);
           return ERR_OK;
       }
       /* 拷出数据处理，然后释放并归还窗口 */
       consume(p->payload, p->len);
       tcp_recved(pcb, p->len);
       pbuf_free(p);
       return ERR_OK;
   }

   static void on_err(void *arg, err_t err)
   {
       /* pcb 已被协议栈释放，这里只能清理自己的资源 */
   }

   void start(void)
   {
       struct tcp_pcb *pcb = tcp_new();
       tcp_recv(pcb, on_recv);
       tcp_err(pcb, on_err);
       tcp_connect(pcb, &dst, 80, NULL);
   }

三条铁律：**回调里不要释放 pcb** （协议栈管着）；**收数据要** ``tcp_recved``；``tcp_err`` **回调里 pcb 已经没了**，不能再引用。

.. warning::

   在 ``tcp_recv`` 回调里调用 ``tcp_close`` 是允许的，但关闭会被延迟到本次输入处理结束（内部置 ``TF_CLOSEPEND``）。不要在回调里紧接着访问 ``pcb`` 的字段——关闭流程可能已经把它从链表上摘下来了。
