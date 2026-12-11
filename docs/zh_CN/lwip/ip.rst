.. _sec-ip:

IPv4 与 ARP
===========

网络层要做四件事：把收到的报文分派给正确的传输层、决定发出的报文从哪个接口走、必要时分片重组、以及在没有以太网地址的情况下把 IP 变成 MAC。前三件在 ``ip4.c`` 与 ``ip4_frag.c``，第四件在 ``etharp.c``。

收包
----

.. c:function:: err_t ip4_input(struct pbuf *p, struct netif *inp)

   IPv4 收包主流程。

   :param p: 已经剥掉以太网头、``payload`` 指向 IP 头的 pbuf。
   :param inp: 收到这个包的接口。
   :return: 当前实现总是返回 ``ERR_OK``，错误通过丢弃与统计体现。

   处理顺序是：校验版本与头部长度、校验头部校验和、判断目的地址是否本机（或广播、或组播）、必要时重组分片、最后按协议号分派。

它接受的地址有四类：接口自身的地址、接口的子网广播地址、受限广播 ``255.255.255.255``、以及加入过的组播组。都不匹配且 ``IP_FORWARD`` 打开时，才考虑转发。

路由
----

.. c:function:: struct netif *ip4_route(const ip4_addr_t *dest)

   按目的地址选出口。

   :param dest: 目的地址。
   :return: 选中的接口；没有可用接口时返回 ``NULL``，调用方应回 ``ERR_RTE``。

   选择顺序是：先遍历所有 UP 的接口，用掩码判断目的地址是否在同一子网；都不匹配时退回默认接口 ``netif_default``。组播地址走 ``netif_default_multicast_netif`` （可由 :c:func:`ip4_set_default_multicast_netif` 指定）。

注意路由只看子网，不看链路状态：链路断开的接口仍可能被选中，报文随后在 ``linkoutput`` 里被丢掉。需要更精确的行为时，应在 ``LWIP_HOOK_IP4_ROUTE_SRC`` 里自己实现。

分片与重组
----------

.. list-table:: 分片相关接口
   :header-rows: 1
   :widths: 50 50

   * - 函数
     - 作用
   * - ``ip4_frag``
     - 发送方向：报文超过出口 MTU 时切成多片，每片单独加 IP 头
   * - ``ip4_reass``
     - 接收方向：把到达的分片按「源、目的、标识」聚合成完整报文
   * - ``ip_reass_tmr``
     - 每秒扫描重组队列，超时（``IP_REASS_MAXAGE``）未凑齐的整条丢弃
   * - ``ip_reass_remove_oldest_datagram``
     - 重组缓冲不够时，先丢掉最老的一条，保证新报文有机会被处理

重组队列的总容量由 ``IP_REASS_MAX_PBUFS`` 限制。这是一个容易被忽视的 DoS 面：攻击者发大量首片不完整的分片就能占满队列，因此产品里应把 ``IP_REASS_MAX_PBUFS`` 设小，或直接关掉 ``IP_REASSEMBLY``。

ICMP
----

.. c:function:: void icmp_input(struct pbuf *p, struct netif *inp)

   处理收到的 ICMP 报文。对 echo request 回 echo reply（这就是 ping 能通的原因），对差错报文只做统计。

回送差错报文时只带原 IP 报文的前 8 字节载荷，这是 RFC 792 的要求：既能让发送方识别出是哪个报文出错，又不会把大包重新发一遍。

.. note::

   ``LWIP_BROADCAST_PING`` 与 ``LWIP_MULTICAST_PING`` 默认都是 0，即只回应单播 ping。做设备发现时如果要广播 ping，需要显式打开。

ARP
---

ARP 解决「知道 IP、不知道 MAC」的问题。lwIP 用一张固定大小的表缓存结果，表项状态有三种：空闲、稳定、查询中。

.. code-block:: none
   :caption: ARP 查询的时序

   ip4_output -> etharp_output
     |-- 表里命中 STABLE          -> 直接封装以太网头发送
     |-- 表里是 QUERY_PENDING     -> 把包挂到该表项的队列上，等应答
     `-- 表里没有                 -> 建表项、把包挂起、发 ARP 请求
                                      |
                          收到 ARP 应答 -> etharp_update_arp_entry
                                      -> 把挂起的包全部发出

.. c:function:: err_t etharp_query(struct netif *netif, const ip4_addr_t *ipaddr, struct pbuf *q)

   查询目的 IP 的 MAC，必要时发起 ARP 请求。

   :param q: 要发送的报文，会挂到表项队列上等待；传 ``NULL`` 表示只发请求不挂包。
   :return: ``ERR_OK`` 表示已发出或已排队；``ERR_MEM`` 表示表满或队列满。

队列长度由 ``ARP_QUEUEING`` 控制，队列满时新包直接丢弃——这是「突然大量发包时丢前几个包」的常见原因，属于设计行为而非 bug。

.. c:function:: err_t etharp_add_static_entry(const ip4_addr_t *ipaddr, struct eth_addr *ethaddr)

   手工添加一条静态表项，不会被老化。适合对端 MAC 固定、又不想每次都发 ARP 的场景。

.. c:function:: void etharp_tmr(void)

   ARP 定时器，每秒一次：稳定表项到期后先转为「待确认」并发一次请求，仍未确认才删除。这个中间状态避免了「表项到期瞬间恰好要发包」导致的丢包。

地址自动配置
------------

除了静态配置，lwIP 还提供两套自动获取地址的机制，都在 ``core/ipv4/`` 下：

.. list-table:: 地址来源
   :header-rows: 1
   :widths: 22 34 44

   * - 模块
     - 入口
     - 说明
   * - DHCP
     - ``dhcp_start`` / ``dhcp_stop``
     - 客户端，走四步握手（DISCOVER/OFFER/REQUEST/ACK），拿到地址后由 ``dhcp_coarse_tmr`` 处理续租
   * - AutoIP
     - ``autoip_start``
     - 链路本地地址 169.254.0.0/16，无 DHCP 服务器时自己挑一个，并用 ARP 探测冲突
   * - ACD
     - ``acd_start``
     - 地址冲突检测，DHCP 与 AutoIP 都依赖它：绑定地址前先 ARP 探测，有人应答就换一个

``LWIP_DHCP_AUTOIP_COOP`` 打开时两者可以共存：先试 DHCP，失败若干次后回退到 AutoIP。

IPv6 简述
---------

打开 ``LWIP_IPV6`` 后，``core/ipv6/`` 提供对应实现，结构与 IPv4 平行：``ip6_input`` 收包、``ip6_output`` 发包、``nd6`` 承担 ARP 的角色（用 ICMPv6 的邻居请求/通告代替 ARP）、``mld6`` 承担 IGMP 的角色、``dhcp6`` 做无状态地址配置。

与 IPv4 的主要差异有三点：地址是 128 位且分「链路本地 / 全局」两类；没有头部校验和（改由传输层强制校验）；地址需要经过 DAD（重复地址检测）才能使用，因此 ``netif->ip6_addr_state`` 会出现 Tentative 这个中间状态。
