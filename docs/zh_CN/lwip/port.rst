.. _sec-port:

移植与配置
==========

lwIP 本身不绑定任何芯片与操作系统，它把「与平台有关」的部分全部收敛到三个位置：``arch/cc.h`` （编译器与字节序）、``arch/sys_arch.h`` 加 ``system/OS/sys_arch.c`` （线程与同步）、以及工程自己提供的 ``lwipopts.h`` （功能裁剪）。本仓库是 Arduino 库的形态，已经把这三处填好，可以直接被 STM32 核心与 ``STM32Ethernet`` 库使用。

仓库结构
--------

.. list-table:: 与移植相关的目录
   :header-rows: 1
   :widths: 42 58

   * - 路径
     - 内容
   * - ``library.properties``
     - Arduino 库描述：名字 ``STM32duino LwIP``、版本 ``2.2.1``、类别 ``Communication``、架构 ``stm32``
   * - ``src/lwip/``
     - 协议栈公共头文件，应用只包含这里
   * - ``src/core/``
     - 协议核心实现
   * - ``src/api/``、``src/netif/``
     - API 层与链路层驱动
   * - ``src/arch/cc.h``
     - 编译器抽象：``PACK_STRUCT_*``、字节序、``LWIP_PLATFORM_DIAG``、``LWIP_PLATFORM_ASSERT``
   * - ``src/arch/sys_arch.h``
     - 同步对象的类型定义（信号量、邮箱、互斥量、临界区类型）
   * - ``src/system/OS/sys_arch.c``
     - 同步对象的实现，这里用 CMSIS-RTOS 的封装
   * - ``src/compat/``
     - POSIX/stdc 兼容头，让 socket 代码能 ``#include <sys/socket.h>``
   * - ``src/apps/``
     - 附加应用（httpd、mqtt、sntp、smtp、tftp、mdns、netbiosns、lwiperf）

本仓库 **不含** ``lwipopts.h``：它由使用方提供。在 STM32duino 生态里，配置文件来自 STM32 核心与 ``STM32Ethernet`` 库，这也意味着「同一个 lwIP 源码，不同工程可以有不同的内存与功能配置」。

需要自己实现的部分
------------------

.. list-table:: 移植清单
   :header-rows: 1
   :widths: 22 30 48

   * - 项目
     - 文件
     - 必须提供什么
   * - 编译器抽象
     - ``arch/cc.h``
     - 结构体打包宏、字节序宏、诊断输出与断言
   * - 同步对象
     - ``arch/sys_arch.h`` + ``sys_arch.c``
     - 信号量、邮箱、互斥量、线程创建、``sys_now``
   * - 配置
     - ``lwipopts.h``
     - 内存大小、池容量、协议开关、API 选择
   * - 网卡驱动
     - 自己的 ``xxx_netif.c``
     - ``netif->linkoutput`` （发帧）、收帧后调 ``netif->input``、PHY 状态变化时调 ``netif_set_link_up/down``

网卡驱动的最小实现只有两个函数，骨架在「网络接口」一章已经给出。需要额外注意的是收包：**不要在中断里直接调** ``ethernet_input``，应把 ``netif->input`` 设为 ``tcpip_input``，由它投递到协议栈线程。

配置要点
--------

``lwipopts.h`` 里真正影响能否跑起来的选项只有十几项，按重要性排列：

.. list-table:: 关键配置
   :header-rows: 1
   :widths: 30 20 50

   * - 宏
     - 典型值
     - 影响
   * - ``NO_SYS``
     - 0 / 1
     - 有 RTOS 用 0。设为 1 时 netconn 与 socket 全部不可用
   * - ``MEM_SIZE``
     - 4~16 KB
     - 堆大小。太小会让 ``pbuf_alloc(PBUF_RAM)`` 失败
   * - ``PBUF_POOL_SIZE``
     - 8~32
     - 收包缓冲个数。决定能扛住多大的突发流量
   * - ``MEMP_NUM_TCP_PCB``
     - 4~16
     - 最大并发 TCP 连接数
   * - ``MEMP_NUM_TCP_SEG``
     - 16~64
     - TCP 段数。太小会让 ``tcp_write`` 频繁返回 ``ERR_MEM``
   * - ``TCP_MSS``
     - 1460
     - 单个 TCP 段的最大载荷。以太网 MTU 1500 减去 40 字节头
   * - ``TCP_SND_BUF``
     - ``2 * TCP_MSS`` 起
     - 单个连接的发送缓冲。太小会限制吞吐
   * - ``TCP_WND``
     - ``2 * TCP_MSS`` 起
     - 接收窗口。太小会让「带宽时延积」受限
   * - ``LWIP_DHCP``
     - 1
     - 需要自动获取地址时打开
   * - ``LWIP_DNS``
     - 1
     - 需要域名解析时打开（默认关闭）
   * - ``LWIP_SOCKET``
     - 1 / 0
     - 不需要 BSD 接口就关掉，能省不少 ROM
   * - ``LWIP_STATS``
     - 1
     - 调试期打开，可以看各层收发与丢弃计数

一个常见的误区是把 ``TCP_SND_BUF`` 调得很大来「提高速度」。实际上吞吐还受 ``TCP_WND`` （对端能收多少）与内存总量限制，盲目调大只会让堆更快耗尽。经验做法是让 ``TCP_SND_BUF`` 与 ``TCP_WND`` 都约等于「带宽 × RTT」，嵌入式局域网里 2~4 个 MSS 就够。

中文注释与编码
--------------

源码里新增的中文注释是 UTF-8 编码。这对编译器有要求：

.. list-table:: 各工具链的注意事项
   :header-rows: 1
   :widths: 28 72

   * - 工具链
     - 处理方式
   * - GCC（arm-none-eabi）
     - 默认按 UTF-8 处理，无需额外选项。若源文件被转成 GBK 会出现乱码但不影响编译
   * - MSVC
     - 加 ``/utf-8``，否则中文注释可能触发 ``C4819`` 警告，极端情况下会吞掉行尾
   * - Keil MDK（ARMCC/ARMCLANG）
     - 在 ``Edit → Configuration → Encoding`` 里选 ``UTF-8``，否则中文显示为乱码
   * - IAR
     - 默认按系统代码页解析，建议在工程选项里显式指定 UTF-8

注释只出现在 ``/* */`` 与 ``//`` 里，不会进入目标文件，因此对代码体积与行为没有影响。

裁剪建议
--------

资源紧张时按「收益从大到小」依次关：

#. ``LWIP_IPV6 = 0``：IPv6 相关代码与地址结构占用的 RAM 与 ROM 都不小，纯 IPv4 网络里可以直接关。
#. ``LWIP_SOCKET = 0`` 且 ``LWIP_NETCONN = 0``：只用 RAW API，省掉整个 API 层与邮箱。
#. ``LWIP_DHCP = 0``：地址固定时不需要。
#. ``LWIP_APPS`` 里用不到的应用（httpd、sntp、mqtt……）不加入编译。
#. ``IP_REASSEMBLY = 0``：不需要处理分片时关掉，同时消除一个 DoS 面。
#. ``LWIP_STATS = 0``：发布版本关掉统计计数。
#. ``LWIP_DEBUG = 0``：关掉所有 ``LWIP_DEBUGF``，能省下可观的 ROM。

反过来，有几项 **不建议** 为了省空间而调小：``PBUF_POOL_SIZE`` （直接决定抗突发能力）、``MEMP_NUM_TCP_SEG`` （影响发送流畅度）、``TCP_WND`` （影响吞吐）。这三项调过小的症状都是「能用但时不时卡一下」，很难归因。

常见问题
--------

.. list-table:: 症状与原因
   :header-rows: 1
   :widths: 34 66

   * - 症状
     - 可能原因
   * - 能 ping 通但 TCP 连不上
     - ``MEMP_NUM_TCP_PCB`` 为 0 或太小；或 ``netif->flags`` 缺 ``NETIF_FLAG_ETHARP``
   * - 收几个包之后就不动了
     - 收包回调没 ``pbuf_free``，池耗尽；或没调 ``tcp_recved``，窗口降到 0
   * - ``tcp_write`` 随机返回 ``ERR_MEM``
     - ``MEMP_NUM_TCP_SEG`` 或 ``TCP_SND_BUF`` 不足；应先等 ``tcp_sent`` 回调再写
   * - 大包发不出去、小包正常
     - ``netif->mtu`` 填错，或 pbuf 头部预留层选错（用 ``PBUF_RAW`` 交给了 ``udp_send``）
   * - 一段时间后死机
     - 堆碎片耗尽；把热路径的 ``PBUF_RAM`` 换成 ``PBUF_POOL``
   * - 网络偶发丢包、重传多
     - ``PBUF_POOL_SIZE`` 偏小；或驱动在中断里跑协议栈导致处理超时

.. note::

   排查时先打开 ``LWIP_STATS``，看 ``stats.memerr``、``stats.memp`` 与各层的 ``drop`` 计数。内存类问题几乎都能从这几个计数器上直接看出来，比加打印高效得多。
