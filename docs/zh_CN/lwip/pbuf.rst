.. _sec-pbuf:

数据包缓冲区
============

lwIP 里没有「sk_buff」「mbuf」这类多样的缓冲区结构，只有一种：``struct pbuf``。收到的帧、待发的数据、TCP 重传队列里的段，全都用它表示。它的设计目标有三个：支持链式拼接以避开大块连续内存、支持引用计数以实现零拷贝、用类型字段区分内存来源。

结构
----

.. c:struct:: pbuf

   报文缓冲区。一个 pbuf 描述一段 payload，多段之间用 ``next`` 串成链。

   .. c:member:: struct pbuf *next

      链上的下一个 pbuf。**注意**：判断一条报文是否结束不能用 ``next == NULL``，因为同一个链上可能挂着多条报文（队列），正确条件是 ``tot_len == len``。

   .. c:member:: void *payload

      本段数据的起始地址。对 ``PBUF_RAM`` 与 ``PBUF_POOL``，它紧跟在结构体之后；对 ``PBUF_ROM`` 与 ``PBUF_REF``，它指向外部内存。

   .. c:member:: u16_t tot_len

      本 pbuf 及其后所有 pbuf 的长度之和。不变式是 ``p->tot_len == p->len + (p->next ? p->next->tot_len : 0)``。

   .. c:member:: u16_t len

      本段数据的长度。整个协议栈都用 16 位长度，因此单个 pbuf 最大 64KB，IPv4 报文超过 64KB 时必须靠 :c:func:`pbuf_split_64k` 拆开。

   .. c:member:: u8_t type_internal

      类型与来源的位域：低 4 位是分配来源掩码，高位是「结构体与数据是否连续」「数据是否可变」等标志。应用一般不必直接读它。

   .. c:member:: u8_t flags

      附加标志，如 ``PBUF_FLAG_PUSH`` （收到即交给应用，不要缓存）、``PBUF_FLAG_LLBCAST`` （链路层广播）、``PBUF_FLAG_TCP_FIN`` （携带 FIN）。

   .. c:member:: u16_t ref

      引用计数。``ref == 1`` 表示独占，大于 1 表示被多处共享，共享期间 **只能读不能写**。

四种来源
--------

分配时用 :c:enum:`pbuf_type` 指定内存从哪来，这个选择直接决定性能与内存占用。

.. c:enum:: pbuf_type

   pbuf 的内存来源。

   .. c:enumerator:: PBUF_RAM

      结构体与 payload 在同一块堆内存里，因此可以前后扩展头部。发送路径的主力，代价是可能产生碎片。

   .. c:enumerator:: PBUF_POOL

      从 ``MEMP_PBUF_POOL`` 池取，元素大小固定（``PBUF_POOL_BUFSIZE``）。接收路径的主力：分配是 O(1)，不会碎片化。池空时只能丢包，因此 ``PBUF_POOL_SIZE`` 要按峰值流量核算。

   .. c:enumerator:: PBUF_ROM

      只描述一块只读数据，不拷贝。适合发送常量数据（如 Flash 里的网页）。

   .. c:enumerator:: PBUF_REF

      引用外部可变缓冲区，同样不拷贝。风险是：一旦这个 pbuf 被排队（比如进了 TCP 发送队列），而外部缓冲区被改写，报文内容就错了，所以入队前要 :c:func:`pbuf_take` 拷贝一份。

头部预留
--------

分配时还要指定 :c:enum:`pbuf_layer`，它告诉协议栈「在 payload 前面留出多少字节给各层协议头」。枚举值本身就是预留字节数：

.. list-table:: 层与预留空间
   :header-rows: 1
   :widths: 28 28 44

   * - 层
     - 预留内容
     - 用在什么地方
   * - ``PBUF_TRANSPORT``
     - 链路头 + IP 头 + 传输层头
     - 应用自己造报文交给 ``udp_send`` / ``tcp_write`` 时
   * - ``PBUF_IP``
     - 链路头 + IP 头
     - 交给 ``raw_send`` 时（自己填传输层头）
   * - ``PBUF_LINK``
     - 链路层头（以太网 14 字节）
     - 交给 ``ethernet_output`` 时
   * - ``PBUF_RAW``
     - 不预留
     - 驱动收包、或自己已经填好完整帧

选错层的后果很具体：用 ``PBUF_RAW`` 分配却交给 ``udp_send``，:c:func:`pbuf_add_header` 会失败并返回 ``ERR_MEM``，报文发不出去。

引用计数
--------

pbuf 的所有权规则只有一条：**每个持有者都必须能说清自己是否拥有它**。

- :c:func:`pbuf_ref` 让 ``ref`` 加一，此后这块内存被多方共享；
- :c:func:`pbuf_free` 让 ``ref`` 减一，减到 0 才真正释放；
- 共享期间任何一方都不得修改 payload，也不得调用会改写头部的函数。

这个机制主要用于两个场景：TCP 重传时同一条数据被 ``unacked`` 与 ``ooseq`` 同时引用；以及 ``pbuf_chain`` 把两个包串起来时给尾部加一次引用。

常用接口
--------

.. c:function:: struct pbuf *pbuf_alloc(pbuf_layer layer, u16_t length, pbuf_type type)

   分配一个 pbuf。``length`` 是 payload 长度，不含头部预留空间。

   :param layer: 头部预留层，决定预留多少字节。
   :param length: 数据长度，不能超过 65535。
   :param type: 内存来源。
   :return: 分配到的 pbuf；``PBUF_POOL`` 会返回一条链，失败返回 ``NULL``。

.. c:function:: u8_t pbuf_free(struct pbuf *p)

   引用计数减一，减到 0 时按类型归还内存。

   :param p: 待释放的 pbuf，可为 ``NULL``。
   :return: 本次真正释放掉的 pbuf 个数。

   对同一条链反复调用是安全的（内部会沿 ``next`` 处理），但对同一个 pbuf 重复调用而引用计数已归零，就是双重释放。

.. c:function:: void pbuf_ref(struct pbuf *p)

   引用计数加一。加过之后必须有一次对应的 :c:func:`pbuf_free`。

.. c:function:: u8_t pbuf_add_header(struct pbuf *p, size_t header_size_increment)

   把 payload 指针前移，为协议头腾空间。

   :return: 0 表示成功，非 0 表示预留空间不足。

.. c:function:: u8_t pbuf_remove_header(struct pbuf *p, size_t header_size)

   把 payload 指针后移，丢弃头部。

.. c:function:: err_t pbuf_take(struct pbuf *buf, const void *dataptr, u16_t len)

   把连续内存的内容拷进 pbuf 链。常用于「应用给的数据在栈上或临时缓冲区里」的场合。

.. c:function:: u16_t pbuf_copy_partial(const struct pbuf *p, void *dataptr, u16_t len, u16_t offset)

   从链上 ``offset`` 处拷贝 ``len`` 字节到连续缓冲区，返回实际拷贝字节数。协议栈内部取字段、算校验和都靠它。

.. c:function:: void pbuf_cat(struct pbuf *h, struct pbuf *t)

   把 ``t`` 整条链接到 ``h`` 尾部并累加 ``tot_len``。不改变引用计数，``t`` 的所有权转移给 ``h``。

.. c:function:: void pbuf_chain(struct pbuf *h, struct pbuf *t)

   先给 ``t`` 加一次引用再 :c:func:`pbuf_cat`。用于把两个 **独立** 的包串在一起（比如把 TCP 头和载荷拼成一个报文）。

示例
----

.. code-block:: c
   :caption: 构造一个 UDP 报文并发送

   struct pbuf *p = pbuf_alloc(PBUF_TRANSPORT, payload_len, PBUF_RAM);
   if (p == NULL) {
       return ERR_MEM;
   }
   /* 拷贝应用数据；发送完成后 pbuf 仍归调用者所有 */
   pbuf_take(p, payload, payload_len);

   err_t err = udp_sendto(pcb, p, &dst_addr, dst_port);
   /* udp_send 系列不会释放 pbuf，必须自己释放 */
   pbuf_free(p);
   return err;

.. warning::

   三个最常见的崩溃原因都出在所有权上：

   - 收包回调里没有 ``pbuf_free``，池很快耗尽，表现为「能发不能收」；
   - 同一个 pbuf 被 ``pbuf_free`` 两次，内存池链表被写坏，下一次分配就崩；
   - 对 ``PBUF_REF`` 引用的栈缓冲区排队发送，函数返回后报文内容变成垃圾。
