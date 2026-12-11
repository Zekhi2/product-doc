.. _sec-subscribe:

订阅报文
========

订阅是 MQTT 的「反向」操作：客户端告诉服务端「我对哪些主题感兴趣」，之后符合条件的 PUBLISH 会主动推过来。SUBSCRIBE 与 UNSUBSCRIBE 有一个共同的硬性规定：固定头的 QoS 必须为 1。这不是可选优化，而是协议要求，实现里直接写死。

SUBSCRIBE 的字段顺序
--------------------

.. code-block:: none
   :caption: SUBSCRIBE 的布局（QoS 位固定为 1）

   固定头        类型 8，dup 由参数决定，qos 固定 1，retain 固定 0
   报文标识符    2 字节
   有效载荷      若干「主题过滤器 + 请求 QoS」，每个元素为：
                 2 字节长度 + 过滤器内容 + 1 字节请求 QoS

一个 SUBSCRIBE 可以一次带多个过滤器，服务端的 SUBACK 按同样顺序逐条回应，因此两边靠「顺序」对应，不靠标识符。

.. c:function:: int MQTTSerialize_subscribeLength(int count, MQTTString topicFilters[])

   算出 SUBSCRIBE 的剩余长度。

   :param count: 过滤器个数。
   :param topicFilters: 过滤器数组。
   :return: ``2 + Σ(2 + 过滤器长度 + 1)``。

.. c:function:: int MQTTSerialize_subscribe(unsigned char *buf, int buflen, unsigned char dup, unsigned short packetid, int count, MQTTString topicFilters[], int requestedQoSs[])

   序列化 SUBSCRIBE。

   :param dup: 重发标志。重发时必须置 1，否则服务端可能当成一次新订阅。
   :param packetid: 报文标识符，需与后续 SUBACK 对应。
   :param count: 过滤器个数。
   :param topicFilters: 过滤器数组，库不拷贝，调用返回后即可释放。
   :param requestedQoSs: 每个过滤器请求的 QoS。
   :return: 写入字节数；出错返回 0 或负值。

SUBACK 与授予结果
-----------------

SUBACK 的载荷是「每个过滤器一个字节」的授予结果。这个字节可能是 0/1/2，也可能是 ``0x80``：前者是服务端降级后允许的 QoS，后者表示该过滤器订阅失败（例如被 ACL 拒绝）。

.. c:function:: int MQTTDeserialize_suback(unsigned short *packetid, int maxcount, int *count, int grantedQoSs[], unsigned char *buf, int buflen)

   解析 SUBACK。

   :param packetid: 输出报文标识符。
   :param maxcount: ``grantedQoSs`` 数组的容量。
   :param count: 输出实际授予的条目数。
   :param grantedQoSs: 输出授予结果数组，``0x80`` 表示该条失败。
   :return: 1 表示成功；超过容量返回 -1。

.. warning::

   边界判断写作 ``*count > maxcount`` 而不是 ``>= maxcount``。当授予条目数恰好等于 ``maxcount`` 时，它会先写下标为 ``maxcount`` 的元素（越界一个），下一轮才报错。调用时请让数组至少留 ``maxcount + 1`` 个元素的空间，或直接把 ``maxcount`` 传成「数组容量 - 1」。

UNSUBSCRIBE 与 UNSUBACK
-----------------------

UNSUBSCRIBE 与 SUBSCRIBE 只差一处：载荷里每个元素只有主题过滤器，没有请求 QoS。UNSUBACK 则与 PUBACK 格式完全相同，所以解析直接复用 :c:func:`MQTTDeserialize_ack`，再校验类型。

.. c:function:: int MQTTSerialize_unsubscribeLength(int count, MQTTString topicFilters[])

   算出 UNSUBSCRIBE 的剩余长度，比 SUBSCRIBE 少每个元素 1 字节。

.. c:function:: int MQTTSerialize_unsubscribe(unsigned char *buf, int buflen, unsigned char dup, unsigned short packetid, int count, MQTTString topicFilters[])

   序列化 UNSUBSCRIBE。固定头 QoS 同样固定为 1。

.. c:function:: int MQTTDeserialize_unsuback(unsigned short *packetid, unsigned char *buf, int buflen)

   解析 UNSUBACK。

   :param packetid: 输出报文标识符。
   :return: 1 表示成功且类型确实是 UNSUBACK，0 表示失败。

   先借 :c:func:`MQTTDeserialize_ack` 取出标识符，再检查报文类型 —— 少了这一步，任何确认报文都可能被误认为「取消订阅成功」。

服务端侧的两个函数
------------------

报文层是双向的：同一套源文件既能实现客户端也能实现服务端，区别只在你调用哪一半。

.. c:function:: int MQTTDeserialize_subscribe(unsigned char *dup, unsigned short *packetid, int maxcount, int *count, MQTTString topicFilters[], int requestedQoSs[], unsigned char *buf, int buflen)

   服务端解析 SUBSCRIBE。

   :param maxcount: ``topicFilters`` 与 ``requestedQoSs`` 的容量。
   :param count: 输出实际读到的过滤器个数。
   :return: 1 表示成功；失败返回 ``MQTTPACKET_READ_ERROR``。

   这里的检查是「``count`` 达到 ``maxcount`` 就失败」，比客户端侧严格，是正确写法：宁可拒绝一个超长订阅，也不能写穿调用者的数组。

.. c:function:: int MQTTSerialize_suback(unsigned char *buf, int buflen, unsigned short packetid, int count, int *grantedQoSs)

   服务端回 SUBACK。

   :param count: 授予条目数，必须与请求里的过滤器个数一致。
   :param grantedQoSs: 每条授予的 QoS，或 ``0x80`` 表示失败。
   :return: 写入字节数；缓冲区小于 ``2 + count`` 时返回负值。

.. c:function:: int MQTTDeserialize_unsubscribe(unsigned char *dup, unsigned short *packetid, int maxcount, int *count, MQTTString topicFilters[], unsigned char *buf, int buflen)

   服务端解析 UNSUBSCRIBE。

   :param maxcount: 形参存在，但实现中 **没有使用**。
   :return: 1 表示成功，0 表示失败。

   这是原实现的一处不对称：解析循环只受报文长度约束，不检查过滤器数量。若你的服务端把解析结果写进定长数组，必须按「报文最大长度能装多少个过滤器」预留容量，否则存在越界写风险。

.. c:function:: int MQTTSerialize_unsuback(unsigned char *buf, int buflen, unsigned short packetid)

   服务端回 UNSUBACK，整包 4 字节。

.. code-block:: c
   :caption: 订阅一个通配主题并接收消息

   static void on_message(MessageData *md)
   {
       MQTTMessage *m = md->message;
       /* md->topicName 与 m->payload 只在本次回调内有效 */
       handle_payload((const char *)m->payload, (int)m->payloadlen);
   }

   if (MQTTSubscribe(&client, "sensor/+/temp", QOS1, on_message) != SUCCESS)
       handle_failure();

   /* 主循环里驱动收包 */
   while (1)
       MQTTYield(&client, 100);
