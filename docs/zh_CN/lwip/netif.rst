.. _sec-netif:

网络接口
========

``struct netif`` 是协议栈与网卡驱动之间的唯一契约。驱动把「怎么发一帧」告诉协议栈，协议栈把「收到一帧怎么办」告诉驱动，其余所有事情——路由、ARP、DHCP——都建立在这个结构之上。

结构
----

.. c:struct:: netif

   网络接口控制块。全局链表 ``netif_list`` 把所有接口串起来，``netif_default`` 指向默认接口。

   .. c:member:: struct netif *next

      链表中的下一个接口。``LWIP_SINGLE_NETIF`` 打开时该字段被省掉。

   .. c:member:: ip_addr_t ip_addr

      IPv4 地址（网络字节序）。另有 ``netmask`` 与 ``gw`` 两个同类型字段。

   .. c:member:: ip_addr_t ip6_addr[LWIP_IPV6_NUM_ADDRESSES]

      IPv6 地址数组。每个接口可以同时有链路本地地址与若干全局地址，``ip6_addr_state`` 记录各自处于 Tentative 还是 Preferred。

   .. c:member:: netif_input_fn input

      收包入口。驱动收到帧后调用它，通常指向 :c:func:`ethernet_input`；使用 tcpip 线程时应指向 :c:func:`tcpip_input`，由它把包投递到协议栈线程。

   .. c:member:: netif_output_fn output

      IP 层发包回调。IPv4 通常指向 :c:func:`etharp_output` （先解析 MAC 再发），IPv6 指向 ``ethip6_output``。

   .. c:member:: netif_linkoutput_fn linkoutput

      链路层发包回调，由驱动实现。``output`` 最终调它，把填好以太网头的 pbuf 交给硬件。**这是驱动必须实现的第一个函数。**

   .. c:member:: netif_output_ip6_fn output_ip6

      IPv6 发包回调，打开 ``LWIP_IPV6`` 时才存在。

   .. c:member:: void *state

      驱动私有数据，协议栈从不访问它。放 DMA 描述符、PHY 句柄都行。

   .. c:member:: u16_t mtu

      最大传输单元。以太网是 1500，PPP 通常 1500，6LoWPAN 只有 1280。TCP 的 MSS 由它推算，填错会直接导致大包发不出去。

   .. c:member:: u8_t hwaddr[NETIF_MAX_HWADDR_LEN]

      硬件地址（以太网是 6 字节 MAC），``hwaddr_len`` 给出实际长度。ARP 与组播过滤都依赖它。

   .. c:member:: u8_t flags

      接口标志位，见下表。

   .. c:member:: char name[2]

      接口名，如 ``"en"``。与 ``num`` 拼成 ``"en0"`` 这样的完整名字，:c:func:`netif_find` 按它查找。

.. list-table:: 常用标志位
   :header-rows: 1
   :widths: 36 64

   * - 标志
     - 含义
   * - ``NETIF_FLAG_UP``
     - 接口已启用。只有置位的接口才会被路由选中
   * - ``NETIF_FLAG_LINK_UP``
     - 物理链路已连通。与 UP 独立：网线没插时接口仍可 UP，只是暂时发不出包
   * - ``NETIF_FLAG_BROADCAST``
     - 支持链路层广播，以太网必须置位，否则 ARP 无法工作
   * - ``NETIF_FLAG_ETHARP``
     - 该接口走 ARP（即以太网），决定 IP 包是否要经过地址解析
   * - ``NETIF_FLAG_ETHERNET``
     - 具备完整以太网能力，是 ``ETHARP`` 的超集
   * - ``NETIF_FLAG_IGMP``
     - 参与 IGMP 组播管理

收包路径
--------

.. code-block:: none
   :caption: 一帧数据从网卡到传输层

   DMA 收到帧
     -> pbuf_alloc(PBUF_RAW, len, PBUF_POOL)   装进池 pbuf
     -> netif->input(p, netif)
          -> ethernet_input()                  读以太网头，按 type 分派
               -> etharp_input()               0x0806：ARP
               -> ip4_input()                  0x0800：IPv4
                    -> udp_input / tcp_input / icmp_input / raw_input
     -> 各层处理完 pbuf_free

``ethernet_input`` 会先检查目的 MAC：不是本机、不是广播、不是组播的帧直接丢弃；随后把 pbuf 的 payload 前移 14 字节（剥掉以太网头），再按类型分派。因此进入 IP 层时，``p->payload`` 已经指向 IP 头。

发包路径
--------

.. code-block:: none
   :caption: 从传输层到网线

   tcp_output / udp_sendto
     -> ip4_output_if()                        填 IP 头、算校验和
          -> netif->output()                   IPv4 默认是 etharp_output
               -> etharp_output()              查 ARP 表，命中则封装以太网头
                    -> netif->linkoutput()    驱动：把 pbuf 交给 DMA 发送
     -> 发送完成后 pbuf_free

这条链上有两处需要驱动参与：``linkoutput`` 必须真正把数据交给硬件；发送完成后要负责释放 pbuf（多数驱动在 DMA 完成中断里调 :c:func:`pbuf_free`）。

添加一个接口
------------

.. c:function:: struct netif *netif_add(struct netif *netif, const ip4_addr_t *ipaddr, const ip4_addr_t *netmask, const ip4_addr_t *gw, void *state, netif_init_fn init, netif_input_fn input)

   把一个接口挂进协议栈。

   :param netif: 由调用者提供的 ``struct netif`` （通常是全局变量，协议栈不分配它）。
   :param ipaddr: IPv4 地址，可为 ``NULL`` 表示暂不配置（等 DHCP）。
   :param netmask: 子网掩码。
   :param gw: 默认网关。
   :param state: 驱动私有数据。
   :param init: 初始化回调，必须至少设置 ``linkoutput``、``mtu``、``hwaddr``、``flags``。
   :param input: 收包入口。
   :return: 成功返回 ``netif`` 本身，失败返回 ``NULL``。

典型的初始化回调长这样：

.. code-block:: c
   :caption: 驱动侧的最小 init 实现

   static err_t my_netif_init(struct netif *netif)
   {
       netif->name[0] = 'e';
       netif->name[1] = 'n';
       /* 先挂 ARP 输出，再由它调用 linkoutput */
       netif->output = etharp_output;
       netif->linkoutput = my_low_level_output;
       netif->mtu = 1500;
       netif->hwaddr_len = ETH_HWADDR_LEN;
       memcpy(netif->hwaddr, my_mac, ETH_HWADDR_LEN);
       netif->flags = NETIF_FLAG_BROADCAST | NETIF_FLAG_ETHARP |
                      NETIF_FLAG_ETHERNET | NETIF_FLAG_IGMP;
       return ERR_OK;
   }

接口启用与关闭
--------------

.. c:function:: void netif_set_up(struct netif *netif)

   启用接口：置 ``NETIF_FLAG_UP``，立刻发出 ARP 通告与 IGMP/MLD 报告，让交换机与路由器尽快刷新转发表，最后触发状态回调。

.. c:function:: void netif_set_down(struct netif *netif)

   关闭接口：清 UP 标志，停止相关定时器。

.. c:function:: void netif_set_link_up(struct netif *netif)

   标记物理链路连通。驱动在 PHY 报 link up 时调用，会触发链路回调，并在开启 DHCP 时重启 DHCP。

.. c:function:: void netif_set_link_down(struct netif *netif)

   标记物理链路断开。注意它不会自动清 UP 标志，接口仍在路由表里，只是发不出包。

.. c:function:: void netif_set_default(struct netif *netif)

   设置默认接口。路由时若没有任何接口的子网匹配目的地址，就用它发包。

.. c:function:: void netif_set_addr(struct netif *netif, const ip4_addr_t *ipaddr, const ip4_addr_t *netmask, const ip4_addr_t *gw)

   一次性改地址、掩码、网关。单独改地址要用 :c:func:`netif_set_ipaddr`，它除了改字段，还会遍历 TCP/UDP 控制块修正已连接的对端记录，因为本机地址变了之后，已有连接的「本地地址」也要跟着变。

.. note::

   接口删除用 :c:func:`netif_remove`。它会关闭接口、从链表摘除、释放 ``client_data`` 并通知回调，但 **不会** 释放 ``struct netif`` 本身——那块内存是调用者提供的。
