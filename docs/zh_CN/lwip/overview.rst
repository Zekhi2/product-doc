.. _sec-overview:

架构与数据结构
==============

lwIP 的全部设计都围绕一个取舍：在不牺牲 TCP 功能的前提下，把 RAM 与 ROM 压到最小。为此它做了三件事——用 pbuf 统一承载所有报文、用固定大小内存池承担热路径分配、把「谁在什么时候跑」交给配置宏决定。理解这三件事，后面每一章的代码都能对上号。

分层结构
--------

协议栈按 TCP/IP 模型分层，但层与层之间不是虚函数表，而是直接函数调用；唯一的「多态」发生在 ``struct netif`` 的函数指针与 ``ip_addr_t`` 的地址族标记上。

.. code-block:: none
   :caption: 收包与发包两条主链

   应用  socket / netconn / RAW 回调
     |
   ====+====================================================
     |            api/（tcpip 线程、netconn、sockets）
   ====+====================================================
     |            core/tcp*.c   core/udp.c   core/raw.c
     |                 ^            ^            ^
     |                 |            |            |
   ====+====================================================
     |            core/ip.c -> ipv4/ip4.c  ipv6/ip6.c
     |            ipv4/etharp.c  ipv4/icmp.c  ipv6/nd6.c
   ====+====================================================
     |            core/netif.c  +  netif/ethernet.c
   ====+====================================================
     |            驱动：netif->output / netif->input
   ====+====================================================

收包时数据自下而上：驱动把收到的帧装进 pbuf，调用 ``netif->input`` （通常是 :c:func:`ethernet_input`），由它按以太网类型分派给 ARP 或 IP；IP 层再按协议号分派给 TCP/UDP/ICMP/RAW。发包时方向相反：传输层调 :c:func:`ip4_output` 或 :c:func:`ip6_output`，IP 层填头后交给 ``netif->output``，最终由 ``netif->linkoutput`` 把帧推给硬件。

三种 API
--------

同一套内核，lwIP 提供了三种使用方式，差别只在「谁来驱动协议栈」和「调用是否会阻塞」。

.. list-table:: 三种 API 的取舍
   :header-rows: 1
   :widths: 18 28 26 28

   * - API
     - 头文件
     - 调用形态
     - 适用场景
   * - RAW
     - ``lwip/tcp.h`` 等
     - 全部是回调，函数立即返回
     - 裸机、单线程、对 RAM 与实时性最敏感
   * - netconn
     - ``lwip/api.h``
     - 顺序式阻塞调用，内部靠邮箱与信号量
     - 有 RTOS、希望代码按顺序书写
   * - socket
     - ``lwip/sockets.h``
     - BSD 风格，可移植既有代码
     - 移植现成的 socket 程序

三者的关系是层层包装：socket 调 netconn，netconn 把请求打包成消息投给 tcpip 线程，tcpip 线程再调用 RAW 接口。因此 socket 层的开销最大，RAW 最小。

线程模型
--------

lwIP 内核本身 **不加锁**，它靠「所有协议处理都在同一个执行流里串行完成」来保证一致性。这个执行流有两种可能：

- ``NO_SYS = 1`` （裸机）：就是 ``main`` 的主循环。应用在循环里调 :c:func:`sys_check_timeouts`，协议栈没有独立的线程。
- ``NO_SYS = 0`` （有 RTOS）：是一个专门的 tcpip 线程。其它线程必须通过 :c:func:`tcpip_callback` 或 netconn/socket 接口把请求投递进来，不能直接碰 pcb。

.. warning::

   在 ``NO_SYS = 0`` 下，如果某个线程绕过 API 直接调用 ``tcp_write`` 之类的 RAW 函数，就等于在内核没有保护的情况下并发访问链表，症状是随机的内存破坏——这类问题极难定位，务必只通过投递方式进入协议栈。

三大数据结构
------------

整个协议栈只有三类核心对象，其余都是它们的组合。

.. list-table:: 核心对象
   :header-rows: 1
   :widths: 20 26 54

   * - 对象
     - 定义
     - 作用
   * - ``struct pbuf``
     - ``lwip/pbuf.h``
     - 报文容器。一条报文可能由多个 pbuf 串成链，支持零拷贝与引用计数
   * - ``struct netif``
     - ``lwip/netif.h``
     - 网卡抽象。挂着输出函数、硬件地址、IP 配置与统计计数
   * - ``struct tcp_pcb`` 等
     - ``lwip/tcp.h``、``lwip/udp.h``、``lwip/raw.h``
     - 协议控制块。一条连接或一个端口对应一个 pcb，从内存池分配

pcb 的内存是「谁分配谁释放」：``tcp_new`` 从池里取，走到 CLOSED 状态后由协议栈归还；应用只能通过 ``tcp_close`` 或 ``tcp_abort`` 请求关闭，不能自己 free。

内存模型
--------

lwIP 有两套分配器，分工明确：

.. list-table:: 堆与池的分工
   :header-rows: 1
   :widths: 16 30 54

   * - 分配器
     - 接口
     - 用途
   * - 内存池
     - ``memp_malloc`` / ``memp_free``
     - 固定大小的内核对象：pcb、pbuf 池元素、ARP 表项、DNS 表项。O(1)、无碎片，但每种池的容量编译期固定
   * - 堆
     - ``mem_malloc`` / ``mem_free``
     - 大小不固定的数据：``PBUF_RAM`` 的报文、TCP 发送缓冲。首次适配 + 相邻合并，需要临界区保护

热路径优先用池：收包用 ``PBUF_POOL``，控制块用各自的 memp 池；只有「长度事先不知道」的数据才走堆。这也是为什么 ``MEM_SIZE`` 通常只需几 KB，而 ``PBUF_POOL_SIZE`` 与 ``MEMP_NUM_*`` 却要仔细核算。

配置体系
--------

lwIP 没有运行时配置，一切行为由编译期宏决定。加载顺序是固定的：

.. code-block:: none
   :caption: 配置的预处理顺序

   lwip/opt.h
     #include "lwipopts.h"      <- 工程自己的配置，先包含
     #ifndef MEM_SIZE           <- 没定义过的才用默认值
     #define MEM_SIZE 1600
     #endif

因此正确做法是 **只写 lwipopts.h**，不要改 opt.h。本仓库不带 ``lwipopts.h``，它由使用方提供——STM32duino 生态里由 STM32 核心与 ``STM32Ethernet`` 库给出。

源码目录
--------

.. list-table:: 目录与职责
   :header-rows: 1
   :widths: 30 70

   * - 目录
     - 内容
   * - ``src/lwip/``
     - 公共头文件。应用只应包含这里的文件，``lwip/priv/`` 与 ``lwip/prot/`` 是内部用的
   * - ``src/core/``
     - 协议核心：pbuf、mem、memp、netif、ip、tcp、udp、raw、dns、timeouts
   * - ``src/core/ipv4/``
     - IPv4 特有实现：ip4、ip4_frag、etharp、icmp、igmp、dhcp、autoip、acd
   * - ``src/core/ipv6/``
     - IPv6 特有实现：ip6、ip6_frag、nd6、mld6、dhcp6、icmp6
   * - ``src/api/``
     - tcpip 线程、netconn、socket 兼容层、netbuf、netdb
   * - ``src/netif/``
     - 链路层驱动：ethernet、slipif、ppp、6LoWPAN、bridge
   * - ``src/apps/``
     - 附加应用：httpd、mqtt、sntp、smtp、tftp、mdns、netbiosns、lwiperf
   * - ``src/arch/``
     - 移植层头文件：``cc.h`` （编译器抽象）、``sys_arch.h`` （OS 抽象）、``perf.h``、``init.h``
   * - ``src/compat/``
     - POSIX/stdc 兼容头，让 socket 代码能直接包含 ``sys/socket.h`` 之类的名字
   * - ``src/system/OS/``
     - ``sys_arch.c``：信号量、邮箱、互斥量、线程的具体实现
