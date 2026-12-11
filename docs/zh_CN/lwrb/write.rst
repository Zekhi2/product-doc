.. _sec-write:

写入链路
========

写入指「拷入数据并推进写指针」这一类操作，共四个函数。它们都只修改 ``w_ptr``，属于写上下文，可与读上下文的任意函数并行。

.. c:function:: lwrb_sz_t lwrb_write(lwrb_t *buff, const void *data, lwrb_sz_t btw)

   最常用的写入入口：最多把 ``btw`` 字节从 ``data`` 拷进缓冲区，返回实际写入的字节数。

   :param buff: 缓冲区句柄。
   :param data: 待写入的数据源。
   :param btw: 请求写入的字节数。
   :return: 实际写入字节数；小于 ``btw`` 表示空间不足，只写了能写的部分。

   它只是薄封装：内部转调 :c:func:`lwrb_write_ex`，成功时把 ``bwritten`` 带出并返回，失败返回 ``0``。调用者必须比较返回值与 ``btw`` 才能确认是否写全。

.. c:function:: uint8_t lwrb_write_ex(lwrb_t *buff, const void *data, lwrb_sz_t btw, lwrb_sz_t *bwritten, uint16_t flags)

   写入的完整实现，支持「全部写入」标志并显式回写实际字节数。

   :param buff: 缓冲区句柄。
   :param data: 待写入的数据源，不可为 ``NULL``。
   :param btw: 请求写入的字节数，不可为 ``0``。
   :param bwritten: 输出参数，写回实际写入字节数；失败时置 ``0``，可传 ``NULL``。
   :param flags: 可选 ``LWRB_FLAG_WRITE_ALL``，要求一次写全，空间不足则整体失败。
   :return: ``1`` 表示操作成功，``0`` 表示参数非法、空间为空或写全失败。

   处理顺序是先把 ``*bwritten`` 清零、检查句柄与参数，再取空闲长度：空闲为 ``0``、或 ``btw`` 大于空闲且带 ``WRITE_ALL`` 标志时提前返回。随后把 ``btw`` 截断到空闲量，读入 ``w_ptr`` 的本地副本，按「尾部线性区 + 头部回绕区」两段拷贝，最后回绕指针并以 ``release`` 语义一次性发布，再触发写事件。

.. code-block:: c
   :caption: 要求整块写全，失败则不写入任何数据

   uint8_t payload[16];
   lwrb_sz_t n = 0;
   if (lwrb_write_ex(&buff, payload, sizeof(payload), &n, LWRB_FLAG_WRITE_ALL)) {
       /* n == sizeof(payload)，数据已全部写入 */
   } else {
       /* 空间不足，缓冲区保持原样 */
   }

.. c:function:: uint8_t lwrb_write_byte(lwrb_t *buff, uint8_t val)

   写单个字节的快速路径，返回 ``1`` 成功、``0`` 表示缓冲区已满。

   :param buff: 必须已成功初始化且未被释放的句柄。
   :param val: 要写入的字节。

   它是 ``lwrb_write(buff, &val, 1)`` 的轻量替代：不做参数检查、不计算空闲长度、不用 ``memcpy``。实现里 ``w_ptr`` 用 ``relaxed`` 读，算出回绕后的下一位置，若它追上 ``r_ptr``（``acquire`` 读）则说明已满并返回 ``0``；否则直接写数组，再以 ``release`` 发布新 ``w_ptr`` 并触发写事件。

.. warning::

   ``lwrb_write_byte`` 不做任何参数校验，调用者必须保证 ``buff`` 非空且已用 :c:func:`lwrb_init` 初始化。用错了不会返回失败，而是直接访问非法地址。

.. c:function:: lwrb_sz_t lwrb_advance(lwrb_t *buff, lwrb_sz_t len)

   把写指针手动前移最多 ``len`` 字节，返回实际前移数。

   :param buff: 缓冲区句柄。
   :param len: 请求前移的字节数。

   它配合「线性写地址」使用：当硬件或 DMA 已经把数据直接写进缓冲区内存后，用本函数告知库「这些字节算写进来了」。推进量先被空闲长度截断，避免越过读指针把缓冲区写满成空。前移后同样以 ``release`` 发布 ``w_ptr`` 并触发写事件。

   ``advance`` 与下一章的 :c:func:`lwrb_skip` 是一对：前者动写指针、属写上下文，后者动读指针、属读上下文，二者语义对称。
