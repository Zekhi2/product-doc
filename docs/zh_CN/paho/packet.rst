.. _sec-packet:

固定头与整包读取
================

报文层的第一件事是把「一个字节流」切成「一个报文」。切分点由固定头决定：首字节给出类型与标志，紧随其后的 1~4 个字节给出剩余长度。本章讲清这两部分的编码规则，以及在此基础上实现的两种整包读取方式。

固定头与剩余长度
----------------

.. code-block:: none
   :caption: 固定头的字节布局

   第 1 字节    bit7 ~ bit4  报文类型（1 ~ 14）
                bit3          DUP
                bit2 ~ bit1   QoS
                bit0          RETAIN
   第 2 字节起  剩余长度，1 ~ 4 字节变长整数
   之后        可变头 + 有效载荷，合计恰好等于剩余长度

剩余长度是一个「每字节 7 位」的变长整数：每个字节的低 7 位是数据，最高位表示「后面还有字节」。因此 1 字节最大 127，2 字节最大 16383，3 字节最大 2097151，4 字节最大 268435455 —— 这也是 MQTT 报文长度的上限，约 256 MB。

.. list-table:: 编码示例
   :header-rows: 1
   :widths: 26 21 53

   * - 剩余长度
     - 线上字节
     - 说明
   * - 0
     - ``00``
     - 只有固定头的报文，如 PINGREQ
   * - 127
     - ``7F``
     - 1 字节能表示的最大值
   * - 128
     - ``80 01``
     - 进位到第 2 字节，首字节最高位置 1
   * - 16383
     - ``FF 7F``
     - 2 字节能表示的最大值
   * - 2097152
     - ``80 80 80 01``
     - 3 字节已不够，必须用满 4 字节

变长整数编解码
--------------

.. c:function:: int MQTTPacket_encode(unsigned char *buf, int length)

   把长度编码成 1~4 字节，写入 ``buf``。

   :param buf: 输出缓冲区，至少要有 4 字节余量。
   :param length: 待编码的长度，取值 0 ~ 268435455。
   :return: 实际写入的字节数（1~4）。

   编码循环是「取模 128、右移 7 位、若还有剩余则把本字节最高位置 1」。调用者靠返回值推进游标，不要假定它总是 1 字节。

.. c:function:: int MQTTPacket_decode(int (*getcharfn)(unsigned char*, int), int *value)

   解码剩余长度，用回调逐字节取数。

   :param getcharfn: 取字节回调，签名固定为「读 count 字节到指针，返回实际读到的字节数」。
   :param value: 输出参数，解码结果写在这里。
   :return: 消耗的字节数；出错时返回已读字节数，而 ``*value`` 可能只累加了一部分。

   最多允许 4 字节，第 5 次循环即判为坏数据。判断「成功」不能只看返回值，还要确认 ``*value`` 是否可信 —— 解码失败时它已被部分写入。

.. c:function:: int MQTTPacket_decodeBuf(unsigned char *buf, int *value)

   从内存缓冲区解码，内部把 ``buf`` 装进文件级静态游标再复用上面的回调版。

   :param buf: 输入缓冲区，指向剩余长度字段的第一个字节。
   :param value: 输出参数，解码结果。
   :return: 消耗的字节数；负数表示失败。

   这个函数不可重入：静态游标 ``bufptr`` 是文件级变量，同一时刻只能有一个解析在用它。多任务环境下要么加锁，要么改用 :c:func:`MQTTPacket_decode` 加自己的回调。

.. c:function:: int MQTTPacket_len(int rem_len)

   由剩余长度推出整包长度，用于序列化前的容量校验。

   :param rem_len: 剩余长度（可变头 + 载荷的字节数）。
   :return: 整包长度，即首字节 1 字节 + 剩余长度字段的 1~4 字节 + ``rem_len``。

   分段边界是 128 / 16384 / 2097151。第三段写作 ``< 2097151`` 而不是 ``< 2097152``，会把「恰好等于 2097151」的情况多算 1 字节；这是保守偏差，只会让缓冲区偏大，不会造成溢出。

游标读写原语
------------

报文层内部不用「偏移量 + 基址」的方式推进，而是统一用一个会自增的 ``unsigned char **``。好处是每个函数只关心「取几个字节」，不必层层传偏移；代价是完全不做边界检查，缓冲区够不够由调用方保证。

.. list-table:: 游标原语
   :header-rows: 1
   :widths: 56 44

   * - 函数
     - 说明
   * - ``int readInt(unsigned char **pptr)``
     - 大端读 2 字节整数，游标前移 2。MQTT 所有 16 位字段都是大端
   * - ``char readChar(unsigned char **pptr)``
     - 读 1 字节，游标前移 1。返回 ``char``，大于 127 会变负
   * - ``void writeChar(unsigned char **pptr, char c)``
     - 写 1 字节，游标前移 1
   * - ``void writeInt(unsigned char **pptr, int anInt)``
     - 大端写 2 字节，游标前移 2；超过 65535 静默截断
   * - ``void writeCString(unsigned char **pptr, const char *s)``
     - 写「2 字节长度 + 内容」，长度由 ``strlen`` 得出
   * - ``void writeMQTTString(unsigned char **pptr, MQTTString s)``
     - 按「长度限定优先、其次 C 字符串、都没有则写长度 0」写
   * - ``int readMQTTLenString(...)``
     - 读长度限定字符串，带两道边界检查，成功后把 ``cstring`` 置空

其中 :c:func:`readMQTTLenString` 是唯一带边界检查的原语，值得单独说明：

.. c:function:: int readMQTTLenString(MQTTString *mqttstring, unsigned char **pptr, unsigned char *enddata)

   从 ``*pptr`` 处读一个长度限定字符串。

   :param mqttstring: 输出结构体，``lenstring`` 被填成「指向缓冲区内部 + 长度」。
   :param pptr: 游标，成功后前移「2 + 长度」字节。
   :param enddata: 报文末尾指针，用于边界判断。
   :return: 1 表示成功，0 表示数据不足。

   两道检查分别是「至少还剩 2 字节，够读长度字段」与「内容不越过 ``enddata``」。等于 ``enddata`` 是合法的，表示字符串正好顶到报文结尾。这两个判断写反或漏掉，是解析越界的最常见来源。

阻塞式整包读取
--------------

.. c:function:: int MQTTPacket_read(unsigned char *buf, int buflen, int (*getfn)(unsigned char*, int))

   从字节源读出一个完整报文，放进 ``buf``。

   :param buf: 输出缓冲区，读完后里面是完整的原始报文，可直接交给 ``MQTTDeserialize_*``。
   :param buflen: 缓冲区容量，用于防止剩余长度被恶意放大后越界。
   :param getfn: 取字节回调，语义与 :c:func:`MQTTPacket_decode` 的回调相同。
   :return: 报文类型（1~14）；出错返回 -1。

   三步流程是「读首字节 → 解码剩余长度 → 读正文」。第二步有个细节：解码完成后会立刻用 :c:func:`MQTTPacket_encode` 把剩余长度重新写回 ``buf + 1``，这样缓冲区里保留的就是一份完整、可直接解析的报文，而不只是「正文」。第三步在真正读之前先校验 ``rem_len + len <= buflen``，不满足就放弃。

.. note::

   这个函数要求整个报文能一次性放进调用者的缓冲区，不做分片、不做续读。报文大于缓冲区时只能失败，调用者要么加大缓冲区，要么改用下面的非阻塞版本。

非阻塞式整包读取
----------------

非阻塞版本把「读到哪一步」外化成状态，放在一个由调用者长期持有的结构体里，因此可以「读一点、返回、下次接着读」。

.. c:struct:: MQTTTransport

   非阻塞读取的上下文。必须由调用者长期持有，不能放在栈上。

   .. c:member:: int (*getfn)(void *sck, unsigned char *buf, int len)

      取字节回调。返回 -1 表示错误，0 表示「暂时没数据」，正数是读到的字节数。

   .. c:member:: void *sck

      传输层句柄，原样传给 ``getfn``。可以是 socket、串口句柄或环形缓冲区指针。

   .. c:member:: int multiplier

      解码剩余长度时的位权，内部状态，调用前无需初始化。

   .. c:member:: int rem_len

      已解出的剩余长度；读到部分正文后递减，表示「还差多少字节」。

   .. c:member:: int len

      已读入缓冲区的字节数。

   .. c:member:: char state

      状态机的当前位置：0 读首字节、1 读剩余长度、2 读正文。

.. c:function:: int MQTTPacket_readnb(unsigned char *buf, int buflen, MQTTTransport *trp)

   非阻塞地读出一个完整报文。

   :param buf: 输出缓冲区。
   :param buflen: 缓冲区容量。
   :param trp: 读取上下文，跨调用保存中间状态。
   :return: 报文类型表示成功；0 表示还没读完，需要再调一次；-1 表示出错。

   状态机的三段与阻塞版一一对应，差别只在于每一步都可能「读不到东西」而提前返回 0。正文段允许部分读：每读进一批就把 ``rem_len`` 减去、``len`` 加上，直到 ``rem_len`` 归零才算读完整包。

.. warning::

   出错时 ``state`` 会被清零，意味着下一次调用会从「读首字节」重新开始。所以一旦返回 -1，调用者必须先重新同步字节流（例如关闭并重建连接），不能直接接着调，否则会把正文当首字节解析。

一个典型的使用形态是把它挂在主循环或空闲任务里：

.. code-block:: c
   :caption: 非阻塞读取的调用形态

   MQTTTransport trp = {0};
   trp.getfn = my_transport_get;   /* 你自己的取字节函数 */
   trp.sck   = &my_uart;           /* 传输层句柄 */

   for (;;)
   {
       int type = MQTTPacket_readnb(buf, sizeof(buf), &trp);
       if (type > 0)
           handle_packet(type, buf);   /* 读到一整包 */
       else if (type < 0)
           reconnect();                /* 出错，必须重新同步 */
       /* type == 0：继续做别的事，下次再来 */
   }
