.. _sec-udp:

UDP
===

UDP 在 lwIP 里是最薄的一层传输层协议：没有连接、没有重传、没有窗口，协议栈只负责「按端口找到 pcb，把数据交出去」。也正因为薄，它是嵌入式场景里最常用的传输方式——DNS、DHCP、SNTP、mDNS、自定义控制协议都跑在 UDP 上。

控制块
------

.. c:struct:: udp_pcb

   UDP 控制块。所有 pcb 挂在 ``udp_pcbs`` 链表上，收包时遍历它找匹配项。

   .. c:member:: struct udp_pcb *next

      链表中的下一个 pcb。

   .. c:member:: ip_addr_t local_ip

      本地地址。``IP_ANY_TYPE`` 表示「任意地址」，即监听所有接口。

   .. c:member:: u16_t local_port

      本地端口。绑定 ``0`` 表示由协议栈分配（见 :c:func:`udp_new_port`）。

   .. c:member:: ip_addr_t remote_ip

      默认对端地址，只有调用过 :c:func:`udp_connect` 才有值。

   .. c:member:: u16_t remote_port

      默认对端端口。

   .. c:member:: udp_recv_fn recv

      收包回调。为 ``NULL`` 时收到的数据直接丢弃。

   .. c:member:: u8_t flags

      标志位，如 ``UDP_FLAGS_CONNECTED`` （已连接）、``UDP_FLAGS_MCAST_MEMBERSHIP``。

   .. c:member:: u8_t chksum_len_rx

      记录本 pcb 是否要求接收侧校验（UDP-Lite 用）。

   .. c:member:: u8_t chksum_reqd

      是否强制校验和。IPv4 下默认可以不校验，IPv6 下强制。

收包
----

.. c:function:: void udp_input(struct pbuf *p, struct netif *inp)

   UDP 收包入口，由 IP 层按协议号 17 调用。

   流程是：先校验长度与校验和（按需），再遍历 ``udp_pcbs`` 找匹配的 pcb。匹配规则是「本地端口相同，且本地地址为任意地址或与目的地址相同，且允许广播」。多个 pcb 绑同一端口时，越具体的地址越优先命中。

   找到后把 ``payload`` 前移 8 字节（剥掉 UDP 头），调用 ``pcb->recv``。回调返回后协议栈不再碰这个 pbuf—— **释放责任已经转移给应用**。

找不到匹配 pcb 时，若报文不是广播且 ``LWIP_ICMP`` 打开，会回一个 ICMP 端口不可达。这个行为在网络调试时经常帮上忙：用 ping 工具测 UDP 端口，回「不可达」说明协议栈收到了但没人监听。

发包
----

发包接口有六个，都是同一个实现的薄封装，按「是否指定地址、是否指定接口、是否指定源地址」三个维度排列：

.. list-table:: 发包接口
   :header-rows: 1
   :widths: 34 66

   * - 接口
     - 说明
   * - ``udp_send``
     - 发给 ``udp_connect`` 记下的对端
   * - ``udp_sendto``
     - 发给指定地址，出口由路由决定
   * - ``udp_sendto_if``
     - 发给指定地址，从指定接口出
   * - ``udp_sendto_if_src``
     - 最底层，连源地址也指定
   * - ``udp_send_chksum`` 等
     - 上面几个的带校验和开关版本

.. c:function:: err_t udp_sendto(struct udp_pcb *pcb, struct pbuf *p, const ip_addr_t *dst_ip, u16_t dst_port)

   发送一个数据报。

   :param pcb: 控制块，需已绑定端口。
   :param p: 数据。**函数不会释放它**，发送后要自己 ``pbuf_free``。
   :param dst_ip: 目的地址。
   :param dst_port: 目的端口。
   :return: ``ERR_OK`` 表示已交给 IP 层；``ERR_MEM`` 表示 pbuf 头部空间不足；``ERR_RTE`` 表示找不到出口。

.. warning::

   ``udp_sendto`` 要求 ``p`` 的头部预留空间足够放 UDP 与 IP 头。如果 pbuf 是用 ``PBUF_RAW`` 或 ``PBUF_LINK`` 分配的，需要先 :c:func:`pbuf_add_header`，否则会失败。正确做法是分配时就用 ``PBUF_TRANSPORT``。

绑定与连接
----------

.. c:function:: err_t udp_bind(struct udp_pcb *pcb, const ip_addr_t *ipaddr, u16_t port)

   绑定本地地址与端口。

   :param ipaddr: 本地地址，``IP_ANY_TYPE`` 表示任意。
   :param port: 本地端口，``0`` 表示由协议栈分配。
   :return: ``ERR_OK`` 成功；``ERR_USE`` 表示端口已被占用。

   端口冲突的判定比较宽松：只有「同地址同端口」或「一方是任意地址」才算冲突，因此多个 pcb 可以分别绑在 ``0.0.0.0:80`` 与 ``192.168.1.10:80`` 上。

.. c:function:: err_t udp_connect(struct udp_pcb *pcb, const ip_addr_t *ipaddr, u16_t port)

   设置默认对端。设置后该 pcb 只接收来自这个对端的数据，并且可以用 :c:func:`udp_send` 直接发。

.. c:function:: void udp_disconnect(struct udp_pcb *pcb)

   清除默认对端，回到未连接状态。

回调里的所有权
--------------

.. code-block:: c
   :caption: 典型的 UDP 服务端

   static void on_recv(void *arg, struct udp_pcb *pcb, struct pbuf *p,
                       const ip_addr_t *addr, u16_t port)
   {
       if (p == NULL) {
           /* 对端不可达等错误，p 为空 */
           return;
       }
       /* p 归我们所有：可以拷出来处理，处理完必须释放 */
       if (p->len >= 4) {
           handle(p->payload, p->len);
       }
       pbuf_free(p);

       /* 需要回应时：注意发送不消耗 pbuf，所以要重新分配 */
       struct pbuf *rsp = pbuf_alloc(PBUF_TRANSPORT, 4, PBUF_RAM);
       if (rsp != NULL) {
           pbuf_take(rsp, reply, 4);
           udp_sendto(pcb, rsp, addr, port);
           pbuf_free(rsp);
       }
   }

这段代码里有两条容易记反的规则，值得单独记住：**收包回调拿到的 pbuf 要自己释放**，**发送函数不会替你释放 pbuf**。
