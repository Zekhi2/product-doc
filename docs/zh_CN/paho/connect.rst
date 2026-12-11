.. _sec-connect:

连接报文
========

CONNECT 是协议里字段最多的报文，也是唯一携带遗嘱的报文。它的可变头有一个特殊之处：后面的字段是否存在，由「连接标志」这一字节决定。因此序列化必须「先定标志、再按标志写」，反序列化必须「先读标志、再按标志读」，两边顺序错一位，整包就废了。

CONNECT 的字段顺序
------------------

.. code-block:: none
   :caption: CONNECT 的完整布局（方括号表示可选）

   固定头        类型 1，标志位全 0
   协议名        2 字节长度 + "MQIsdp"(3.1) 或 "MQTT"(3.1.1)
   协议版本      1 字节，3 或 4
   连接标志      1 字节，见下表
   保活秒数      2 字节，大端
   客户端 ID     2 字节长度 + 内容
   [遗嘱主题]    仅 willFlag = 1
   [遗嘱消息]    仅 willFlag = 1
   [用户名]      仅 usernameFlag = 1
   [密码]        仅 passwordFlag = 1

版本差异只有两处：协议名与固定部分的长度。3.1 的协议名是 ``MQIsdp`` （6 字节），所以固定部分为 12 字节；3.1.1 是 ``MQTT`` （4 字节），固定部分为 10 字节。这个数字直接写死在长度计算里，混用会让剩余长度整体差 2 字节。

连接标志字节
------------

.. c:union:: MQTTConnectFlags

   连接标志字节的逐位视图。

   .. c:member:: unsigned int username : 1

      置 1 表示后面带用户名。

   .. c:member:: unsigned int password : 1

      置 1 表示后面带密码。协议要求「有密码必须有用户名」。

   .. c:member:: unsigned int willRetain : 1

      遗嘱消息是否作为保留消息发布。

   .. c:member:: unsigned int willQoS : 2

      遗嘱消息的 QoS，仅在 ``will`` 为 1 时有意义。

   .. c:member:: unsigned int will : 1

      是否携带遗嘱。

   .. c:member:: unsigned int cleansession : 1

      清会话标志。为 1 时不保留会话状态。

   最低位（bit 0）是保留位，协议要求写 0。

注意位域里「密码位」比「用户名位」低，而线上字段顺序是先用户名后密码。读代码时若按位域顺序去推字段顺序，会得出相反的结论。

遗嘱设置
--------

.. c:struct:: MQTTPacket_willOptions

   遗嘱（Last Will and Testament）设置：客户端异常掉线时，由服务端代替它发布这条消息。

   .. c:member:: char struct_id[4]

      eyecatcher，固定为 ``{'M','Q','T','W'}``，用于确认结构体已初始化。

   .. c:member:: int struct_version

      结构体版本，必须为 0。

   .. c:member:: MQTTString topicName

      遗嘱发布到的主题。

   .. c:member:: MQTTString message

      遗嘱的消息内容。

   .. c:member:: unsigned char retained

      遗嘱消息的保留标志。

   .. c:member:: char qos

      遗嘱消息的 QoS。

两个初始化宏 ``MQTTPacket_willOptions_initializer`` 与 ``MQTTPacket_connectData_initializer`` 把 eyecatcher、版本号与默认值一次填好。默认参数是「3.1.1 协议、空客户端 ID、保活 60 秒、清会话」，其中「空客户端 ID + 清会话」是 3.1.1 允许的临时会话写法，服务端会自动分配 ID。

序列化 CONNECT
--------------

.. c:function:: int MQTTSerialize_connect(unsigned char *buf, int buflen, MQTTPacket_connectData *options)

   把连接参数写成 CONNECT 报文。

   :param buf: 输出缓冲区。
   :param buflen: 缓冲区容量。
   :param options: 连接参数；客户端层传 ``NULL`` 时会用默认值。
   :return: 写入的总字节数；缓冲区不够返回 ``MQTTPACKET_BUFFER_TOO_SHORT``。

   内部先调 ``MQTTSerialize_connectLength`` 算出「剩余长度」，再经 :c:func:`MQTTPacket_len` 换算成整包长度去比较。这两个长度概念不能混：前者不含固定头，后者含。

.. c:function:: int MQTTSerialize_connectLength(MQTTPacket_connectData *options)

   算出 CONNECT 报文的剩余长度（不含固定头）。

   :param options: 连接参数。
   :return: 剩余长度。

   它按「固定部分 12 或 10 字节 + 各可选字段」累加，每个字符串字段都要额外加 2 字节长度前缀。这个函数是 ``static`` 之外唯一对外暴露的长度计算，原因很实际：调用者常常需要先知道报文多大，才能决定缓冲区开多少。

反序列化 CONNECT
----------------

.. c:function:: int MQTTDeserialize_connect(MQTTPacket_connectData *data, unsigned char *buf, int len)

   解析 CONNECT 报文，主要用于实现服务端或做抓包分析。

   :param data: 输出结构体，各 ``MQTTString`` 字段都指向 ``buf`` 内部。
   :param buf: 完整报文，长度必须与剩余长度字段一致。
   :param len: 缓冲区中的有效字节数。
   :return: 1 表示成功，0 表示失败。

   除按顺序读字段外，它还做三类合法性校验，这正是服务端最需要的部分：

   .. list-table:: 三类拒绝条件
      :header-rows: 1
      :widths: 30 70

      * - 条件
        - 含义
      * - 协议名与版本不匹配
        - 版本 3 必须是 ``MQIsdp``，版本 4 必须是 ``MQTT``；不匹配就无法确定后续字段格式，只能整包拒绝
      * - 置了用户名标志却没有用户名
        - 剩余字节不足 3 字节（2 字节长度 + 至少 1 字节内容）
      * - 置了密码标志却没有用户名
        - 协议规定密码必须伴随用户名，单独出现密码属非法报文

.. c:function:: int MQTTPacket_checkVersion(MQTTString *protocol, int version)

   校验协议名与版本号的组合。

   :param protocol: 从报文中读出的协议名字段。
   :param version: 紧随其后的版本号。
   :return: 1 表示匹配，0 表示不匹配。

   它用的是前缀比较（``min(6, len)`` 与 ``min(4, len)``），因此 ``MQTTxxxx`` 这种超长协议名也会被放过。这是宽松校验，换来的是对某些不规范实现的兼容；若你的服务端要严格，应在这个函数之外再补一条长度检查。

CONNACK 与返回码
----------------

CONNACK 是服务端对 CONNECT 的应答，结构极简：固定头 + 剩余长度 2 + 连接标志 1 字节 + 返回码 1 字节，整包 4 字节。

.. list-table:: 返回码
   :header-rows: 1
   :widths: 12 48 40

   * - 值
     - 常量
     - 含义
   * - 0
     - ``MQTT_CONNECTION_ACCEPTED``
     - 接受连接
   * - 1
     - ``MQTT_UNNACCEPTABLE_PROTOCOL``
     - 协议版本不被支持
   * - 2
     - ``MQTT_CLIENTID_REJECTED``
     - 客户端 ID 被拒绝
   * - 3
     - ``MQTT_SERVER_UNAVAILABLE``
     - 服务端不可用
   * - 4
     - ``MQTT_BAD_USERNAME_OR_PASSWORD``
     - 用户名或密码错误
   * - 5
     - ``MQTT_NOT_AUTHORIZED``
     - 未授权

返回非 0 时服务端会直接断开连接。客户端拿到非 0 应当停止重试、把原因上报，而不是继续发报文 —— 继续发只会得到一次断开。

.. c:function:: int MQTTSerialize_connack(unsigned char *buf, int buflen, unsigned char connack_rc, unsigned char sessionPresent)

   服务端回 CONNACK。

   :param connack_rc: 返回码，见上表。
   :param sessionPresent: 是否恢复了上次的会话，仅 3.1.1 有意义。
   :return: 写入字节数（恒为 4）；缓冲区不足返回负值。

   ``sessionPresent`` 只有在「清会话为 0 且服务端确实保留了旧会话」时才置 1。误置 1 会让客户端以为订阅还在，从而跳过重订阅，表现为「重连后收不到消息」。

.. c:function:: int MQTTDeserialize_connack(unsigned char *sessionPresent, unsigned char *connack_rc, unsigned char *buf, int buflen)

   客户端解析 CONNACK。

   :param sessionPresent: 输出连接标志的最低位。
   :param connack_rc: 输出返回码。
   :return: 1 表示解析成功 —— 注意这只说明报文合法，不代表连接被接受。

零长度报文
----------

DISCONNECT 与 PINGREQ 都只有固定头，剩余长度为 0，整包 2 字节，因此共用一个实现：

.. c:function:: int MQTTSerialize_zero(unsigned char *buf, int buflen, unsigned char packettype)

   生成任意「零长度」报文。

   :param packettype: 报文类型，如 ``DISCONNECT`` 或 ``PINGREQ``。
   :return: 2；缓冲区小于 2 字节时返回 ``MQTTPACKET_BUFFER_TOO_SHORT``。

.. c:function:: int MQTTSerialize_disconnect(unsigned char *buf, int buflen)

   生成 DISCONNECT，语义是「我主动下线，不要发遗嘱」。这一点常被忽略：正常断开发 DISCONNECT，遗嘱就不会被触发；异常掉线才会。

.. c:function:: int MQTTSerialize_pingreq(unsigned char *buf, int buflen)

   生成 PINGREQ。服务端必须回 PINGRESP，客户端据此判断链路是否还活着。

.. code-block:: c
   :caption: 手工拼一个最小 CONNECT（3.1.1、空客户端 ID、清会话、保活 60 秒）

   MQTTPacket_connectData opts = MQTTPacket_connectData_initializer;
   unsigned char buf[64];
   int len;

   opts.MQTTVersion = 4;            /* 3.1.1 */
   opts.keepAliveInterval = 60;
   opts.cleansession = 1;
   /* clientID 留空：由服务端分配临时 ID，仅在 cleansession = 1 时允许 */

   len = MQTTSerialize_connect(buf, sizeof(buf), &opts);
   if (len > 0)
       transport_write(buf, len);
