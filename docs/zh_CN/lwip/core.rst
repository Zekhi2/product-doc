.. _sec-core:

支撑模块
========

协议逻辑之外，还有几块「不显眼但缺一不可」的支撑：内存、定时器、域名解析、校验和。它们决定了协议栈能不能在资源受限的芯片上稳定跑起来，也常常是故障的根源。

堆
--

``core/mem.c`` 实现了一个极简的堆管理器。堆就是一块静态数组 ``ram_heap`` （大小 ``MEM_SIZE``，可用 ``LWIP_RAM_HEAP_POINTER`` 搬到外部 RAM），块与块之间用 ``struct mem`` 串成按地址递增的单向链表。

.. code-block:: none
   :caption: 堆的块链表

   ram -> [已用 64B] -> [空闲 128B] -> [已用 32B] -> [哨兵，永不使用]

分配是首次适配：从头扫链表，找到第一块够大的空闲块，若剩余空间还够一个最小块就一分为二。释放是标记空闲并检查前后相邻块，能合就合——这一步是抑制碎片的关键。

.. c:function:: void *mem_malloc(mem_size_t size)

   从堆上分配。返回的指针已按 ``MEM_ALIGNMENT`` 对齐，失败返回 ``NULL``。

.. c:function:: void mem_free(void *rmem)

   归还内存。传入 ``NULL`` 安全，传入非堆指针会破坏链表。

.. c:function:: void *mem_trim(void *rmem, mem_size_t new_size)

   把已分配的块缩小，尾部还给堆。用于 pbuf 收缩。

.. list-table:: 三种实现分支
   :header-rows: 1
   :widths: 30 70

   * - 配置
     - 行为
   * - 默认
     - 用本文件的堆算法，堆是静态数组
   * - ``MEM_LIBC_MALLOC = 1``
     - 转调 ``mem_clib_malloc`` （默认映射到标准库），适合堆已经由 RTOS 管理的情况
   * - ``MEM_USE_POOLS = 1``
     - 用若干固定大小内存池拼出 malloc 语义，牺牲空间换确定性

性能上要清楚一点：堆分配是 O(n) 且需要临界区保护（``SYS_LIGHTWEIGHT_PROT``）。所以收发热路径一律走内存池，堆只留给「长度事先不知道」的 ``PBUF_RAM`` 与 TCP 发送缓冲。

内存池
------

``core/memp.c`` 是固定大小内存池。每个池在编译期按 ``MEMP_NUM_*`` 分配一段静态数组，按 ``desc->size`` 切成等长元素，元素头部复用为 ``next`` 指针，所有空闲元素串成单链表——分配是出栈，释放是入栈，全程 O(1)，没有碎片。

.. c:macro:: LWIP_MEMPOOL_DECLARE(name, num, size, desc)

   定义一个池：静态数组、描述符、编译期容量检查一次完成。

.. c:macro:: LWIP_MEMPOOL_ALLOC(name)

   从池里取一个元素，池空返回 ``NULL``。

.. c:macro:: LWIP_MEMPOOL_FREE(name, x)

   把元素还回池里。

池的种类在 ``lwip/priv/memp_std.h`` 里用 ``LWIP_MEMPOOL(...)`` 列出来，展开后成为 ``memp_t`` 枚举。要新增一种池，改 ``memp_std.h`` 而不是改 ``memp.c``。

.. list-table:: 常用池与容量宏
   :header-rows: 1
   :widths: 28 34 38

   * - 池
     - 容量宏
     - 说明
   * - ``MEMP_PBUF``
     - ``MEMP_NUM_PBUF``
     - ``PBUF_ROM`` / ``PBUF_REF`` 的结构体
   * - ``MEMP_PBUF_POOL``
     - ``PBUF_POOL_SIZE``
     - 收包主力，元素大小 ``PBUF_POOL_BUFSIZE``
   * - ``MEMP_TCP_PCB``
     - ``MEMP_NUM_TCP_PCB``
     - TCP 连接控制块，直接决定最大并发连接数
   * - ``MEMP_TCP_SEG``
     - ``MEMP_NUM_TCP_SEG``
     - TCP 段，太小会导致「发送队列满、``tcp_write`` 返回 ERR_MEM」
   * - ``MEMP_UDP_PCB``
     - ``MEMP_NUM_UDP_PCB``
     - UDP 控制块
   * - ``MEMP_ARP_QUEUE``
     - ``MEMP_NUM_ARP_QUEUE``
     - ARP 查询期间挂起的报文

池开小了的表现很具体：``MEMP_NUM_TCP_SEG`` 不足时 ``tcp_write`` 间歇性返回 ``ERR_MEM``；``PBUF_POOL_SIZE`` 不足时高流量下丢包且 ``stats`` 里的 ``MEMPERR`` 增长。排查内存问题时先看这两处。

定时器
------

``core/timeouts.c`` 只有一条按「绝对到期时间」升序排列的单向链表。取最近到期的定时器是 O(1)，插入是 O(n)，对「定时器数量在个位到十位」的嵌入式场景完全够用。

.. c:function:: void sys_timeout(u32_t msecs, sys_timeout_handler handler, void *arg)

   注册一个 ``msecs`` 毫秒后触发一次的定时器。

.. c:function:: void sys_untimeout(sys_timeout_handler handler, void *arg)

   取消定时器。**不能** 在回调里取消正在执行的那个。

.. c:function:: void sys_check_timeouts(void)

   检查并触发所有已到期的定时器。裸机时必须在主循环里周期性调用它，否则 TCP 重传、ARP 老化、DHCP 续租全都不工作。

.. c:function:: u32_t sys_timeouts_sleeptime(void)

   返回距离下一个定时器还有多少毫秒，用来决定「主循环可以睡多久」。

时间基准是 :c:func:`sys_now` 返回的毫秒数。它会在约 49 天后回绕，所以源码里所有比较都用有符号差值 ``(s32_t)(now - deadline) >= 0``，自己写定时逻辑时也要照这个写。

域名解析
--------

``core/dns.c`` 是一个完整的 DNS 客户端：支持 A/AAAA 查询、多服务器、超时重传、静态主机表、压缩指针解析。

.. c:function:: err_t dns_gethostbyname(const char *hostname, ip_addr_t *addr, dns_found_callback found, void *callback_arg)

   异步解析域名。

   :param addr: 命中缓存时直接写入地址。
   :param found: 需要发网络请求时的回调，在 tcpip 线程里执行。
   :return: ``ERR_OK`` 表示已命中（地址已填好，不会回调）；``ERR_INPROGRESS`` 表示已发出请求，等回调；其它值为错误。

.. code-block:: c
   :caption: 异步解析的两种结果

   ip_addr_t addr;
   err_t err = dns_gethostbyname("example.com", &addr, on_found, NULL);
   if (err == ERR_OK) {
       /* 缓存命中，addr 已可用 */
       connect_to(&addr);
   } else if (err == ERR_INPROGRESS) {
       /* 稍后 on_found 里再连 */
   } else {
       /* 参数或资源错误 */
   }

回调里的 ``name`` 指针只在回调期间有效，要保存请自行拷贝。查询表大小是 ``DNS_TABLE_SIZE``，满了会返回 ``ERR_MEM``——并发解析多个域名时要注意这个上限。

校验和
------

``core/inet_chksum.c`` 实现 16 位反码求和。三种粒度：对连续内存（``inet_chksum``）、对 pbuf 链（``inet_chksum_pbuf``）、叠加伪首部（``inet_chksum_pseudo``）。

内部有三分 ``lwip_standard_chksum`` 实现，按「是否支持非对齐访问」「是否 32 位」选择，结果完全一致。多数平台会通过 ``arch/cc.h`` 把 ``LWIP_CHKSUM`` 指向硬件校验和单元，这时软件实现根本不参与编译。

IPv4 头部校验和是必需的；UDP 在 IPv4 下可以不校验（校验和填 0），IPv6 下强制。TCP 两边都强制。

初始化顺序
----------

.. code-block:: none
   :caption: lwip_init 的顺序

   stats_init()      统计计数器清零
   memp_init()       所有内存池
   mem_init()        堆
   pbuf_init()       空宏，保留
   netif_init()      接口链表
   ip_init()         路由表
   etharp_init()     ARP 表
   udp_init()        UDP pcb 链表
   tcp_init()        TCP 三条链表
   sys_timeouts_init()  注册内置周期定时器

顺序不能随意改：后面的模块依赖前面的（比如 TCP 初始化会创建定时器，所以必须在 ``sys_timeouts_init`` 之前完成 pcb 链表初始化）。
