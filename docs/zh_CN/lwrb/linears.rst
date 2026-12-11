.. _sec-linears:

线性块与 DMA 零拷贝
===================

环形缓冲区在回绕点处会被切成两段连续内存，但在任意时刻，从写指针向后、从读指针向后各存在一段「连续可用」的区域。库把这两段区域的地址与长度直接暴露出来，让调用者可以把地址交给 DMA 或自定义处理函数，省掉一次内存拷贝，这就是零拷贝的基础。

容量查询
--------

安排一次零拷贝传输前，通常先要知道缓冲区里有多少数据、还能写多少。

.. c:function:: lwrb_sz_t lwrb_get_free(const lwrb_t *buff)

   返回可写字节数，即 ``size - 已用字节 - 1``。

   :return: 空闲字节数；句柄无效时返回 ``0``。

   实现把 ``w_ptr`` 与 ``r_ptr`` 读到局部变量后再计算，避免计算过程中指针被对端改动导致前后取值不一致。它可在任意上下文调用，但只有从写上下文调用时结果才是「保证的最小空闲量」——从读上下文调用时，读指针可能刚被推进，返回值已经偏小，重试即可。

.. c:function:: lwrb_sz_t lwrb_get_full(const lwrb_t *buff)

   返回当前已写入、可读的字节数。

   :return: 有效数据字节数；句柄无效时返回 ``0``。

   与 ``get_free`` 对称，同样用本地快照计算。只有从读上下文调用时结果才是「保证的最小有效量」；从写上下文调用时值可能已经偏小。

连续块的地址与长度
------------------

读写两端各有一对函数，分别返回连续块的起始地址与长度。地址函数给出「从当前指针到数组末尾」的起始位置，长度函数则把回绕点与空满边界都算进去。

.. c:function:: void *lwrb_get_linear_block_read_address(const lwrb_t *buff)

   返回 ``r_ptr`` 处的内存地址，即读连续块的起点；句柄无效时返回 ``NULL``。属于读上下文。

.. c:function:: lwrb_sz_t lwrb_get_linear_block_read_length(const lwrb_t *buff)

   返回读方向上的连续字节数：``w_ptr > r_ptr`` 时为两者之差，``r_ptr > w_ptr`` 时为 ``size - r_ptr``，相等（缓冲区空）时为 ``0``。属于读上下文。

.. c:function:: void *lwrb_get_linear_block_write_address(const lwrb_t *buff)

   返回 ``w_ptr`` 处的内存地址，即写连续块的起点；句柄无效时返回 ``NULL``。属于写上下文。

.. c:function:: lwrb_sz_t lwrb_get_linear_block_write_length(const lwrb_t *buff)

   返回写方向上的连续字节数，是四个函数里边界处理最细的一个。

   :return: 从 ``w_ptr`` 起不越过读指针的最大连续可写长度。

   当 ``w_ptr >= r_ptr`` 时长度为 ``size - w_ptr``，但若 ``r_ptr == 0`` 还要再减一——否则写满后 ``w_ptr`` 回绕到 ``0`` 会与读指针相等，被误判为空。当 ``w_ptr < r_ptr`` 时长度为 ``r_ptr - w_ptr - 1``，同样为「留一个空位判满」做保留。

.. warning::

   地址只在「持有该指针的那个上下文里」且本次操作期间有效。取到地址后不要长期保存，也不要在指针已被推进后继续使用——数据可能已被对端覆盖。

DMA 发送：读地址配合 skip
-------------------------

DMA 把数据从缓冲区搬给外设时，应用取得读连续块的地址和长度，直接交给 DMA；传输完成后在中断里调用 :c:func:`lwrb_skip` 标记已发送，再启动下一轮。

.. code-block:: c
   :caption: 零拷贝 DMA 发送的典型骨架

   volatile lwrb_sz_t tx_len = 0;

   void send_data(void) {
       if (tx_len > 0) { return; }              /* 上一轮还没传完 */
       tx_len = lwrb_get_linear_block_read_length(&buff);
       if (tx_len > 0) {
           start_dma_tx(lwrb_get_linear_block_read_address(&buff), tx_len);
       }
   }

   void DMA_TX_IRQHandler(void) {
       lwrb_skip(&buff, tx_len);                /* 标记已发送，释放空间 */
       tx_len = 0;
       send_data();                             /* 启动下一块 */
   }

一次只能发送一段连续块；跨回绕的数据要等下一轮。示例中读上下文在主循环的 ``send_data`` 与 DMA 中断之间移动，之所以安全，是因为没有传输在跑时中断不会触发，两者不会同时执行读操作。若主循环可能在 DMA 活跃期间调用读函数，就必须加读保护。

DMA 接收：写地址配合 advance
----------------------------

接收方向是对称的：取得写连续块的地址与可用长度，让 DMA 把外设数据直接写进缓冲区内存；完成后用 :c:func:`lwrb_advance` 把写指针推进实际收到的字节数。

.. code-block:: c
   :caption: 零拷贝 DMA 接收的典型骨架

   void start_rx(void) {
       lwrb_sz_t len = lwrb_get_linear_block_write_length(&buff);
       if (len > 0) {
           start_dma_rx(lwrb_get_linear_block_write_address(&buff), len);
       }
   }

   void DMA_RX_IRQHandler(void) {
       lwrb_sz_t got = dma_received_count();     /* 硬件实际收到的字节数 */
       lwrb_advance(&buff, got);                 /* 发布给读上下文 */
       start_rx();
   }

这里 ``advance`` 的长度要用硬件实际收到的字节数，而不是预先申请的长度——DMA 可能因为空闲中断提前结束。写上下文在中断里、读上下文在主循环里，各改各的指针，无需加锁。
