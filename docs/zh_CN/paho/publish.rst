.. _sec-publish:

发布报文
========

PUBLISH 是唯一携带业务数据的报文，也是唯一「载荷没有长度字段」的报文。它的可变头是「主题名 + 可选报文标识符」，之后一直到报文末尾全部算载荷 —— 长度只能靠剩余长度反推。因此这一族报文最容易出的 bug 不是字段写错，而是长度算错：算小了截断载荷，算大了在末尾多带垃圾字节，两种都表现为「对端收到怪数据」。

PUBLISH 的字段顺序
------------------

.. code-block:: none
   :caption: PUBLISH 的布局（报文标识符仅在 QoS > 0 时存在）

   固定头        类型 3，标志位 = dup / qos / retain
   主题名        2 字节长度 + 内容，不允许含通配符
   [报文标识符]  2 字节，QoS 1 与 QoS 2 才有
   有效载荷      剩余的全部字节，可以为 0 字节

主题名里不能出现 ``+`` 与 ``#`` —— 这两个是订阅侧的过滤器语法，发布侧必须给出确定的主题。

.. c:function:: int MQTTSerialize_publishLength(int qos, MQTTString topicName, int payloadlen)

   算出 PUBLISH 的剩余长度。

   :param qos: QoS 等级，决定是否多算 2 字节标识符。
   :param topicName: 主题名。
   :param payloadlen: 载荷字节数。
   :return: 剩余长度。

.. c:function:: int MQTTSerialize_publish(unsigned char *buf, int buflen, unsigned char dup, int qos, unsigned char retained, unsigned short packetid, MQTTString topicName, unsigned char *payload, int payloadlen)

   序列化一条 PUBLISH。

   :param dup: 重发标志。首次发送必须为 0，重发时才置 1。
   :param qos: 0、1 或 2。
   :param retained: 保留标志，为 1 时服务端把该消息存为对应主题的最新值。
   :param packetid: 报文标识符，仅 QoS 1/2 使用，QoS 0 时该参数被忽略。
   :param payload: 载荷指针，可以是任意二进制。
   :param payloadlen: 载荷字节数，可以为 0。
   :return: 写入的总字节数；出错返回 0 或负值。

   三个标志位全部由参数决定，不要写死。若把 ``retained`` 固定为 0，会导致「保留消息」功能整个失效；若在 QoS 0 时也写标识符，服务端会把它当成载荷的前 2 个字节。

载荷长度的来源
--------------

解析侧没有长度字段可读，只能算：

.. code-block:: none
   :caption: 载荷长度的推导

   payloadlen = 报文末尾 - 读完主题名与标识符之后的游标

因此只要剩余长度有一字节偏差，载荷就会跟着多或少。判断「解析出来的内容不对」时，先核对剩余长度，再怀疑载荷。

.. c:function:: int MQTTDeserialize_publish(unsigned char *dup, int *qos, unsigned char *retained, unsigned short *packetid, MQTTString *topicName, unsigned char **payload, int *payloadlen, unsigned char *buf, int buflen)

   解析一条 PUBLISH。

   :param dup: 输出重发标志。
   :param qos: 输出 QoS。
   :param retained: 输出保留标志。
   :param packetid: 输出报文标识符；QoS 0 时不写入，值无意义。
   :param topicName: 输出主题名，指向 ``buf`` 内部。
   :param payload: 输出载荷指针，同样指向 ``buf`` 内部。
   :param payloadlen: 输出载荷字节数。
   :return: 1 表示成功，0 表示失败。

   这里的关键是「零拷贝」：主题与载荷都不复制，只是把指针指进 ``buf``。省内存、省一次 ``memcpy``，代价是这些指针的生命周期完全绑定在 ``buf`` 上。

.. warning::

   反序列化得到的 ``topicName`` 与 ``payload`` 在 ``buf`` 被下一包覆盖后立即失效。客户端层的做法是「解析完立刻回调、回调返回即作废」，所以回调里若要保存内容，必须自己拷贝出去，并且用 ``payloadlen`` 而不是 ``strlen`` 决定拷贝长度。

QoS 与确认链条
--------------

QoS 不是「重要性等级」，而是「投递保证的强度」，不同强度对应不同的报文往返。

.. code-block:: none
   :caption: 三种 QoS 的报文流

   QoS 0   PUBLISH ─────────────────────────────▶   发出即完成
   QoS 1   PUBLISH ─────────────────────────────▶
           ◀─────────────────────────────  PUBACK   至少一次，可能重复
   QoS 2   PUBLISH ─────────────────────────────▶
           ◀─────────────────────────────  PUBREC   第一步：收到
           PUBREL  ─────────────────────────────▶   第二步：可以投递了
           ◀─────────────────────────────  PUBCOMP  恰好一次

.. list-table:: 四种确认报文
   :header-rows: 1
   :widths: 27 18 55

   * - 报文
     - 由谁发
     - 含义
   * - PUBACK
     - 接收方
     - QoS 1 的确认，收到即完成
   * - PUBREC
     - 接收方
     - QoS 2 第一步确认，表示「已收到，等我处理」
   * - PUBREL
     - 发送方
     - QoS 2 第二步，表示「可以投递了」，固定头 QoS 必须为 1
   * - PUBCOMP
     - 接收方
     - QoS 2 收尾，表示「已投递，可以丢弃」

这四种报文的格式完全一致：固定头 + 剩余长度 2 + 报文标识符，因此共用一对编解码函数。

.. c:function:: int MQTTSerialize_ack(unsigned char *buf, int buflen, unsigned char packettype, unsigned char dup, unsigned short packetid)

   序列化任意一种确认报文。

   :param packettype: ``PUBACK`` / ``PUBREC`` / ``PUBREL`` / ``PUBCOMP`` / ``UNSUBACK``。
   :param dup: 重发标志。
   :param packetid: 被确认报文的标识符，必须与收到的 PUBLISH 一致。
   :return: 写入字节数（恒为 4）；缓冲区不足返回负值。

   唯一的分支是 PUBREL：它的固定头 QoS 必须为 1，其余三种必须为 0。源码用三元表达式处理，写成统一为 0 会让某些服务端判为协议错误。

.. c:function:: int MQTTDeserialize_ack(unsigned char *packettype, unsigned char *dup, unsigned short *packetid, unsigned char *buf, int buflen)

   解析确认报文。

   :param packettype: 输出报文类型。
   :param dup: 输出重发标志。
   :param packetid: 输出报文标识符。
   :return: 1 表示成功，0 表示失败。

   它不校验「报文类型是否真属于确认报文」，类型判断交给调用者。``UNSUBACK`` 就是靠「复用本函数 + 再查类型」实现的，所以调用时务必自己确认类型。

三个薄包装 ``MQTTSerialize_puback``、``MQTTSerialize_pubrel``、``MQTTSerialize_pubcomp`` 只是把类型固化下来，实现都在 :c:func:`MQTTSerialize_ack` 里。

.. code-block:: c
   :caption: 发一条 QoS 1 消息并处理载荷

   MQTTMessage msg;
   unsigned char payload[] = {0x01, 0x00, 0x02};   /* 载荷可以是二进制 */

   msg.qos = QOS1;
   msg.retained = 0;
   msg.dup = 0;
   msg.id = 0;                       /* QoS1/2 由 MQTTPublish 分配并回写 */
   msg.payload = payload;
   msg.payloadlen = sizeof(payload);

   if (MQTTPublish(&client, "sensor/temp", &msg) != SUCCESS)
       handle_failure();
