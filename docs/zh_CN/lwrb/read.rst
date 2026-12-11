.. _sec-read:

读取链路
========

读取指「拷出数据、或只读不改地检视数据」这一类操作。除 :c:func:`lwrb_peek` 与 :c:func:`lwrb_find` 外，读操作都会推进 ``r_ptr``，属于读上下文，可与写上下文并行。

.. c:function:: lwrb_sz_t lwrb_read(lwrb_t *buff, void *data, lwrb_sz_t btr)

   最常用的读取入口：最多从缓冲区读出 ``btr`` 字节到 ``data``，返回实际读出的字节数。

   :param buff: 缓冲区句柄。
   :param data: 接收数据的目标内存。
   :param btr: 请求读取的字节数。
   :return: 实际读出字节数；小于 ``btr`` 表示缓冲区里的数据不足。

   内部转调 :c:func:`lwrb_read_ex`，成功时把 ``bread`` 带出并返回，失败返回 ``0``。

.. c:function:: uint8_t lwrb_read_ex(lwrb_t *buff, void *data, lwrb_sz_t btr, lwrb_sz_t *bread, uint16_t flags)

   读取的完整实现，支持「全部读出」标志并显式回写实际字节数。

   :param buff: 缓冲区句柄。
   :param data: 接收数据的目标内存，不可为 ``NULL``。
   :param btr: 请求读取的字节数，不可为 ``0``。
   :param bread: 输出参数，写回实际读出字节数；失败时置 ``0``，可传 ``NULL``。
   :param flags: 可选 ``LWRB_FLAG_READ_ALL``，要求一次读全，数据不足则整体失败。
   :return: ``1`` 表示操作成功，``0`` 表示参数非法、缓冲区为空或读全失败。

   流程与写入对称：先把 ``*bread`` 清零、检查参数，再取有效数据量；为空、或 ``btr`` 大于有效量且带 ``READ_ALL`` 标志时提前返回。随后把 ``btr`` 截断到有效量，读入 ``r_ptr`` 的本地副本，两段拷出，回绕后以 ``release`` 发布新 ``r_ptr`` 并触发读事件。

.. c:function:: uint8_t lwrb_read_byte(lwrb_t *buff, uint8_t *val)

   读单个字节的快速路径，返回 ``1`` 成功、``0`` 表示缓冲区为空。

   :param buff: 必须已初始化且未被释放的句柄。
   :param val: 接收字节的指针，不可为 ``NULL``；失败时该值不变。

   与写字节对称：``r_ptr`` 用 ``relaxed`` 读，若它与 ``w_ptr``（``acquire`` 读）相等说明为空；否则读出一个字节、回绕指针，再以 ``release`` 发布新 ``r_ptr`` 使空间对写端可见。

.. c:function:: lwrb_sz_t lwrb_peek(const lwrb_t *buff, lwrb_sz_t skip_count, void *data, lwrb_sz_t btp)

   窥视数据但不消费：从读指针之后跳过 ``skip_count`` 字节开始读取，最多 ``btp`` 字节，返回实际读出的字节数。

   :param buff: 缓冲区句柄。
   :param skip_count: 读取前要跳过的字节数。
   :param data: 接收数据的目标内存。
   :param btp: 请求窥视的字节数。
   :return: 实际窥视字节数；参数非法或 ``skip_count`` 不小于有效数据量时返回 ``0``。

   实现先按有效量校验 ``skip_count`` 是否越界，再把本地 ``r_ptr`` 加上跳过量并回绕，然后两段拷出。整个过程只更新局部副本，不触碰真实 ``r_ptr``，因此不发事件、数据仍在缓冲区里。

.. note::

   ``peek`` 虽不修改指针，但依赖「调用期间读指针不移动」，所以必须与 :c:func:`lwrb_read` 等读函数在**同一个上下文**调用；若写上下文并行写入则无妨。

.. c:function:: uint8_t lwrb_find(const lwrb_t *buff, const void *bts, lwrb_sz_t len, lwrb_sz_t start_offset, lwrb_sz_t *found_idx)

   在已写入的数据里搜索字节序列，找到返回 ``1`` 并写回命中位置，否则返回 ``0``。

   :param buff: 缓冲区句柄。
   :param bts: 要搜索的字节序列，不可为 ``NULL``。
   :param len: 序列长度，不可为 ``0``。
   :param start_offset: 从有效数据的第几个字节开始找。
   :param found_idx: 输出参数，命中时写回相对有效数据起点的偏移，不可为 ``NULL``。
   :return: ``1`` 找到，``0`` 未找到或参数非法。

   先校验 ``start_offset`` 与 ``len`` 是否都在有效数据范围内，再以本地 ``r_ptr`` 快照为基点，外层遍历每个可能的起始偏移，内层逐字节比较；比较时指针按容量回绕，因此跨越回绕点的序列也能正确命中。

.. c:function:: lwrb_sz_t lwrb_skip(lwrb_t *buff, lwrb_sz_t len)

   把数据标记为已读，只读指针前移最多 ``len`` 字节，返回实际跳过的字节数。

   :param buff: 缓冲区句柄。
   :param len: 请求跳过的字节数。

   跳过量先被有效数据量截断，为 ``0`` 则直接返回。前移后回绕指针、以 ``release`` 发布新 ``r_ptr``，并触发一次读事件。它最常见的用途是 DMA 发送完成后的空间回收：数据已经被硬件取走，不必再拷进内存，调用本函数把这些字节标记为「已消费」即可腾出可写空间。
