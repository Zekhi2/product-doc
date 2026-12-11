.. _sec-appendix-api:

附录 A　API 速查表
==================

本附录按模块分组列出常用公共接口，与 ``src/lwip/`` 下的头文件一一对应。签名中的省略号表示其余参数见正文各章，这里只做速查。

数据包缓冲区
------------

.. list-table::
   :header-rows: 1
   :widths: 50 50

   * - 接口
     - 说明
   * - ``pbuf_alloc(layer, len, type)``
     - 分配 pbuf，指定头部预留层、长度与内存来源
   * - ``pbuf_free(p)``
     - 引用计数减一，归零则释放
   * - ``pbuf_ref(p)``
     - 引用计数加一
   * - ``pbuf_add_header(p, size)``
     - 前移 payload，为协议头腾空间
   * - ``pbuf_remove_header(p, size)``
     - 后移 payload，丢弃头部
   * - ``pbuf_take(buf, data, len)``
     - 把连续内存拷进 pbuf 链
   * - ``pbuf_copy_partial(...)``
     - 从链上按偏移拷贝到连续缓冲区
   * - ``pbuf_cat(h, t)``
     - 把 t 链接到 h 尾部并累加 tot_len
   * - ``pbuf_chain(h, t)``
     - 同 pbuf_cat，但先给 t 加一次引用
   * - ``pbuf_clen(p)``
     - 数链上的 pbuf 个数

网络接口
--------

.. list-table::
   :header-rows: 1
   :widths: 50 50

   * - 接口
     - 说明
   * - ``netif_add(netif, ...)``
     - 添加接口并配置 IPv4 地址
   * - ``netif_add_noaddr(netif, ...)``
     - 添加接口但不配地址
   * - ``netif_remove(netif)``
     - 摘除接口，不释放 netif 本身
   * - ``netif_set_default(netif)``
     - 设为默认接口
   * - ``netif_set_addr(netif, ...)``
     - 一次设置地址、掩码、网关
   * - ``netif_set_ipaddr(netif, ip)``
     - 改地址，并修正已有连接
   * - ``netif_set_up(netif)``
     - 启用接口，发 ARP 通告
   * - ``netif_set_down(netif)``
     - 关闭接口
   * - ``netif_set_link_up(netif)``
     - 标记物理链路连通
   * - ``netif_find(name)``
     - 按名字查接口
   * - ``netif_add_ip6_address(...)``
     - 追加一个 IPv6 地址，返回其槽位号

IPv4 与 ARP
-----------

.. list-table::
   :header-rows: 1
   :widths: 50 50

   * - 接口
     - 说明
   * - ``ip4_input(p, inp)``
     - IPv4 收包主流程
   * - ``ip4_output(p, src, ...)``
     - 按目的地址路由后发包
   * - ``ip4_output_if(p, ...)``
     - 从指定接口发包
   * - ``ip4_route(dest)``
     - 按目的地址选出口
   * - ``ip4_reass(p)``
     - 分片重组
   * - ``ip4_frag(p, netif, dest)``
     - 按 MTU 分片
   * - ``etharp_output(netif, p, ip)``
     - 查 ARP 后封装以太网头发包
   * - ``etharp_query(netif, ip, p)``
     - 查询 MAC，必要时发起 ARP 请求
   * - ``etharp_add_static_entry(...)``
     - 添加静态 ARP 表项
   * - ``etharp_tmr()``
     - ARP 定时器，老化表项

UDP
---

.. list-table::
   :header-rows: 1
   :widths: 50 50

   * - 接口
     - 说明
   * - ``udp_new()``
     - 创建 UDP 控制块
   * - ``udp_bind(pcb, ip, port)``
     - 绑定本地地址与端口
   * - ``udp_connect(pcb, ip, port)``
     - 设置默认对端
   * - ``udp_recv(pcb, recv, arg)``
     - 注册收包回调
   * - ``udp_send(pcb, p)``
     - 发给默认对端
   * - ``udp_sendto(pcb, p, ip, port)``
     - 发给指定地址
   * - ``udp_sendto_if(pcb, p, ...)``
     - 指定出口接口
   * - ``udp_remove(pcb)``
     - 释放控制块

TCP
---

.. list-table::
   :header-rows: 1
   :widths: 50 50

   * - 接口
     - 说明
   * - ``tcp_new()``
     - 创建 TCP 控制块
   * - ``tcp_bind(pcb, ip, port)``
     - 绑定本地地址与端口
   * - ``tcp_connect(pcb, ip, ...)``
     - 主动连接
   * - ``tcp_listen_with_backlog(...)``
     - 转为监听，返回新 pcb
   * - ``tcp_accept(pcb, cb)``
     - 注册新连接回调
   * - ``tcp_recv(pcb, cb)``
     - 注册数据到达回调
   * - ``tcp_sent(pcb, cb)``
     - 注册数据被确认回调
   * - ``tcp_err(pcb, cb)``
     - 注册错误回调
   * - ``tcp_poll(pcb, cb, interval)``
     - 注册周期回调
   * - ``tcp_write(pcb, data, ...)``
     - 数据入发送队列
   * - ``tcp_output(pcb)``
     - 立即发送队列里的数据
   * - ``tcp_recved(pcb, len)``
     - 告知已消费的字节数
   * - ``tcp_close(pcb)``
     - 正常关闭
   * - ``tcp_abort(pcb)``
     - 发 RST 中止
   * - ``tcp_shutdown(pcb, rx, tx)``
     - 半关闭
   * - ``tcp_sndbuf(pcb)``
     - 发送缓冲剩余空间（宏）

RAW
---

.. list-table::
   :header-rows: 1
   :widths: 50 50

   * - 接口
     - 说明
   * - ``raw_new(proto)``
     - 按协议号创建控制块
   * - ``raw_bind(pcb, ip)``
     - 绑定本地地址
   * - ``raw_connect(pcb, ip)``
     - 设置默认对端
   * - ``raw_recv(pcb, cb, arg)``
     - 注册收包回调
   * - ``raw_sendto(pcb, p, ip)``
     - 发送到指定地址
   * - ``raw_remove(pcb)``
     - 释放控制块

API 层
------

.. list-table::
   :header-rows: 1
   :widths: 50 50

   * - 接口
     - 说明
   * - ``tcpip_init(done, arg)``
     - 启动协议栈线程
   * - ``tcpip_input(p, inp)``
     - 驱动收包入口，投递到协议栈线程
   * - ``tcpip_callback(fn, ctx)``
     - 投递回调（可阻塞）
   * - ``tcpip_try_callback(fn, ctx)``
     - 投递回调（不阻塞）
   * - ``netconn_new(type)``
     - 创建连接句柄
   * - ``netconn_bind(conn, ...)``
     - 绑定
   * - ``netconn_connect(conn, ...)``
     - 连接
   * - ``netconn_listen(conn)``
     - 监听
   * - ``netconn_accept(conn, &new)``
     - 取新连接
   * - ``netconn_recv(conn, &buf)``
     - 收数据
   * - ``netconn_write(conn, ...)``
     - 写数据
   * - ``netconn_close(conn)``
     - 关闭
   * - ``netconn_delete(conn)``
     - 释放句柄
   * - ``lwip_socket(domain, ...)``
     - 创建描述符
   * - ``lwip_select(maxfdp, ...)``
     - 等待描述符就绪
   * - ``lwip_poll(fds, n, timeout)``
     - poll 接口

支撑模块
--------

.. list-table::
   :header-rows: 1
   :widths: 50 50

   * - 接口
     - 说明
   * - ``mem_malloc(size)``
     - 从堆分配
   * - ``mem_free(ptr)``
     - 归还堆内存
   * - ``mem_trim(ptr, size)``
     - 缩小已分配的块
   * - ``memp_malloc(type)``
     - 从指定池取元素
   * - ``memp_free(type, ptr)``
     - 归还池元素
   * - ``sys_timeout(ms, fn, arg)``
     - 注册一次性定时器
   * - ``sys_untimeout(fn, arg)``
     - 取消定时器
   * - ``sys_check_timeouts()``
     - 触发到期定时器
   * - ``dns_gethostbyname(name, ...)``
     - 异步域名解析
   * - ``dns_setserver(n, ip)``
     - 设置 DNS 服务器
   * - ``lwip_init()``
     - 初始化整个协议栈
