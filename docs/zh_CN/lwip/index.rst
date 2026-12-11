lwIP 轻量级 TCP/IP 协议栈源码手册
==================================

lwIP（lightweight IP）是为嵌入式系统设计的 TCP/IP 协议栈，目标是在几十 KB RAM、约 40KB ROM 的约束下仍然提供完整的 TCP。它由 Adam Dunkels 在瑞典计算机科学研究所（SICS）发起，现在由社区维护；本手册对应的源码是 ST 移植、再由 STM32duino 打包成 Arduino 库的版本，即 ``STM32duino LwIP`` 2.2.1。

本书面向需要阅读或二次开发这套源码的嵌入式工程师：先把协议栈的分层、数据结构和线程模型讲清楚，再沿着「收包一条线、发包一条线」逐层展开，最后落到移植与配置。书中所有函数签名、结构体字段与行为细节都以 ``src/`` 下的源码为准，源码里对应的位置已经加上了中文注释，可与正文对照阅读。

.. list-table:: 本手册覆盖的模块
   :header-rows: 1
   :widths: 16 30 54

   * - 层次
     - 主要文件
     - 职责
   * - 缓冲区
     - ``core/pbuf.c``、``lwip/pbuf.h``
     - 报文的统一容器，链式组织、引用计数、池与堆两种来源
   * - 网络接口
     - ``core/netif.c``、``netif/ethernet.c``
     - 网卡抽象、接口链表与路由的出口选择、以太网帧收发
   * - 网络层
     - ``core/ip.c``、``core/ipv4/*``、``core/ipv6/*``
     - IPv4/IPv6 收发包、分片重组、ICMP、ARP、DHCP、AutoIP
   * - 传输层
     - ``core/tcp*.c``、``core/udp.c``、``core/raw.c``
     - TCP 状态机与重传、UDP 端口分发、RAW 直通 IP
   * - API 层
     - ``api/*.c``
     - tcpip 线程与消息循环、netconn 顺序式 API、BSD socket 兼容层
   * - 支撑
     - ``core/mem.c``、``core/memp.c``、``core/timeouts.c``、``core/dns.c``
     - 堆与内存池、软件定时器、域名解析、校验和

.. note::

   **阅读约定**：文中 ``p->tot_len`` 这类写法表示源码中的表达式；标记为「内部」的函数是 ``.c`` 里的 ``static`` 函数，不能直接调用，但理解它们才能判断边界行为。示例代码默认已经包含对应的 ``lwip/xxx.h``，并且运行在 tcpip 线程（或裸机主循环）里。

全书结构如下：「架构与数据结构」建立分层、线程与内存的整体印象；「数据包缓冲区」与「网络接口」讲清报文如何被组织与搬运；「IPv4 与 ARP」沿着收包路径走到传输层；「UDP」与「TCP」分别讲两种传输层协议，其中 TCP 一章按连接生命周期、发送、接收、重传四条线索展开；「API 层」说明如何从应用代码进入协议栈；「支撑模块」补齐内存、定时器与 DNS；「移植与配置」给出裁剪与接入的要点；附录 A 是按功能分组的 API 速查表，附录 B 汇总术语。

.. toctree::
   :maxdepth: 2

   overview
   pbuf
   netif
   ip
   udp
   tcp
   api
   core
   port
   appendix_api
   appendix_glossary
