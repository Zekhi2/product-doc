.. _sec-appendix-api:

附录 A　API 速查表
==================

本附录按功能分组列出全部公共接口，与 ``lwrb.h`` 一一对应。签名中的省略号表示其余参数见正文各章，这里只做速查。

初始化与控制
------------

.. list-table::
   :header-rows: 1
   :widths: 52 48

   * - 接口
     - 说明
   * - ``uint8_t lwrb_init(...)``
     - 绑定用户数组与容量，返回是否成功；非线程安全
   * - ``void lwrb_free(...)``
     - 只把 ``buff`` 置空使句柄失效，不释放数组
   * - ``void lwrb_reset(...)``
     - 读写指针归零并触发复位事件；非线程安全
   * - ``void lwrb_set_evt_fn(...)``
     - 设置事件回调，初始化后调用一次
   * - ``void lwrb_set_arg(...)``
     - 设置用户参数，可在回调里取回
   * - ``uint8_t lwrb_is_ready(...)``
     - 句柄是否已初始化，任意上下文
   * - ``void *lwrb_get_arg(...)``
     - 取回用户参数，任意上下文

容量查询
--------

.. list-table::
   :header-rows: 1
   :widths: 52 48

   * - 接口
     - 说明
   * - ``lwrb_sz_t lwrb_get_free(...)``
     - 可写字节数，写上下文调用时为保证下限
   * - ``lwrb_sz_t lwrb_get_full(...)``
     - 可读字节数，读上下文调用时为保证下限

写入（写上下文）
----------------

.. list-table::
   :header-rows: 1
   :widths: 62 38

   * - 接口
     - 说明
   * - ``lwrb_sz_t lwrb_write(...)``
     - 尽量写入 ``btw`` 字节，返回实际写入数
   * - ``uint8_t lwrb_write_ex(...)``
     - 写入增强版，支持 ``WRITE_ALL`` 与回写字节数
   * - ``uint8_t lwrb_write_byte(...)``
     - 写单字节快速路径，满则返回 0
   * - ``lwrb_sz_t lwrb_advance(...)``
     - 硬件直写后手动推进写指针
   * - ``lwrb_get_linear_block_write_address(...)``
     - 写连续块起始地址
   * - ``lwrb_get_linear_block_write_length(...)``
     - 写连续块长度

读取（读上下文）
----------------

.. list-table::
   :header-rows: 1
   :widths: 62 38

   * - 接口
     - 说明
   * - ``lwrb_sz_t lwrb_read(...)``
     - 尽量读出 ``btr`` 字节，返回实际读出数
   * - ``uint8_t lwrb_read_ex(...)``
     - 读取增强版，支持 ``READ_ALL`` 与回写字节数
   * - ``uint8_t lwrb_read_byte(...)``
     - 读单字节快速路径，空则返回 0
   * - ``lwrb_sz_t lwrb_peek(...)``
     - 窥视但不消费，可跳过若干字节
   * - ``uint8_t lwrb_find(...)``
     - 从指定偏移搜索字节序列，写回命中位置
   * - ``lwrb_sz_t lwrb_skip(...)``
     - 标记数据已读，推进读指针
   * - ``lwrb_get_linear_block_read_address(...)``
     - 读连续块起始地址
   * - ``lwrb_get_linear_block_read_length(...)``
     - 读连续块长度

扩展函数（LWRB_DEV）
--------------------

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - 接口
     - 说明
   * - ``lwrb_sz_t lwrb_overwrite(...)``
     - 覆盖写，空间不足时丢弃最老数据，始终返回请求长度
   * - ``lwrb_sz_t lwrb_move(...)``
     - 把源缓冲区数据搬到目标缓冲区，返回实际搬移数

事件类型与标志
--------------

.. list-table::
   :header-rows: 1
   :widths: 44 56

   * - 名称
     - 说明
   * - ``LWRB_EVT_READ``
     - 读事件，由读操作与 ``skip`` 触发
   * - ``LWRB_EVT_WRITE``
     - 写事件，由写操作与 ``advance`` 触发
   * - ``LWRB_EVT_RESET``
     - 复位事件，由 ``lwrb_reset`` 触发
   * - ``LWRB_FLAG_READ_ALL``
     - 读标志，要求一次读全否则失败
   * - ``LWRB_FLAG_WRITE_ALL``
     - 写标志，要求一次写全否则失败
   * - ``LWRB_DISABLE_ATOMIC``
     - 编译宏，关闭原子操作，并发安全交由应用保证
   * - ``LWRB_DEV``
     - 编译宏，启用扩展函数实现
