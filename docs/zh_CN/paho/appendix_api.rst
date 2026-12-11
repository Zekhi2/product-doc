.. _sec-appendix-api:

附录 A　API 速查表
==================

本附录按功能分组列出全部公共接口，与 ``MQTTPacket.h``、``MQTTClient.h`` 及各平台头文件一一对应。函数签名、参数与行为细节见正文各章，这里只做速查；签名中的省略号表示其余参数见正文。

报文层：编解码
--------------

.. list-table::
   :header-rows: 1
   :widths: 56 44

   * - 接口
     - 说明
   * - ``int MQTTSerialize_connect(...)``
     - 序列化 CONNECT
   * - ``int MQTTDeserialize_connect(...)``
     - 解析 CONNECT，含协议名/版本与标志合法性校验
   * - ``int MQTTSerialize_connack(...)``
     - 序列化 CONNACK
   * - ``int MQTTDeserialize_connack(...)``
     - 解析 CONNACK
   * - ``int MQTTSerialize_publish(...)``
     - 序列化 PUBLISH
   * - ``int MQTTDeserialize_publish(...)``
     - 解析 PUBLISH，主题与载荷零拷贝
   * - ``int MQTTSerialize_ack(...)``
     - 序列化 PUBACK / PUBREC / PUBREL / PUBCOMP / UNSUBACK
   * - ``int MQTTDeserialize_ack(...)``
     - 解析上述确认报文
   * - ``int MQTTSerialize_subscribe(...)``
     - 序列化 SUBSCRIBE
   * - ``int MQTTDeserialize_subscribe(...)``
     - 解析 SUBSCRIBE（服务端用）
   * - ``int MQTTSerialize_suback(...)``
     - 序列化 SUBACK
   * - ``int MQTTDeserialize_suback(...)``
     - 解析 SUBACK
   * - ``int MQTTSerialize_unsubscribe(...)``
     - 序列化 UNSUBSCRIBE
   * - ``int MQTTDeserialize_unsubscribe(...)``
     - 解析 UNSUBSCRIBE（服务端用）
   * - ``int MQTTSerialize_unsuback(...)``
     - 序列化 UNSUBACK
   * - ``int MQTTDeserialize_unsuback(...)``
     - 解析 UNSUBACK，含类型校验
   * - ``int MQTTSerialize_disconnect(...)``
     - 序列化 DISCONNECT
   * - ``int MQTTSerialize_pingreq(...)``
     - 序列化 PINGREQ

报文层：长度与字符串
--------------------

.. list-table::
   :header-rows: 1
   :widths: 56 44

   * - 接口
     - 说明
   * - ``int MQTTPacket_len(int rem_len)``
     - 剩余长度换算整包长度
   * - ``int MQTTSerialize_connectLength(...)``
     - CONNECT 的剩余长度
   * - ``int MQTTSerialize_publishLength(...)``
     - PUBLISH 的剩余长度
   * - ``int MQTTSerialize_subscribeLength(...)``
     - SUBSCRIBE 的剩余长度
   * - ``int MQTTSerialize_unsubscribeLength(...)``
     - UNSUBSCRIBE 的剩余长度
   * - ``int MQTTstrlen(MQTTString s)``
     - 取 MQTT 字符串长度，cstring 优先
   * - ``int MQTTPacket_equals(...)``
     - 与 C 字符串精确比较
   * - ``int writeMQTTString(...)``
     - 写长度限定字符串

报文层：变长整数与游标
----------------------

.. list-table::
   :header-rows: 1
   :widths: 56 44

   * - 接口
     - 说明
   * - ``int MQTTPacket_encode(...)``
     - 变长整数编码，1~4 字节
   * - ``int MQTTPacket_decode(...)``
     - 变长整数解码，用回调取字节
   * - ``int MQTTPacket_decodeBuf(...)``
     - 变长整数解码，从内存取字节；不可重入
   * - ``int readInt(...)``
     - 大端读 2 字节，游标前移
   * - ``char readChar(...)``
     - 读 1 字节，游标前移
   * - ``void writeInt(...)``
     - 大端写 2 字节，游标前移
   * - ``void writeChar(...)``
     - 写 1 字节，游标前移
   * - ``void writeCString(...)``
     - 写「2 字节长度 + 内容」
   * - ``int readMQTTLenString(...)``
     - 读长度限定字符串，带边界检查

报文层：整包读取
----------------

.. list-table::
   :header-rows: 1
   :widths: 56 44

   * - 接口
     - 说明
   * - ``int MQTTPacket_read(...)``
     - 阻塞读一整包，返回报文类型
   * - ``int MQTTPacket_readnb(...)``
     - 非阻塞读，0 表示还需再调一次

报文层：调试格式化
------------------

.. list-table::
   :header-rows: 1
   :widths: 56 44

   * - 接口
     - 说明
   * - ``const char *MQTTPacket_getName(...)``
     - 报文类型转名字
   * - ``char *MQTTFormat_toClientString(...)``
     - 客户端视角的报文描述，需 ``MQTT_CLIENT``
   * - ``char *MQTTFormat_toServerString(...)``
     - 服务端视角的报文描述，需 ``MQTT_SERVER``
   * - ``int MQTTStringFormat_connect(...)``
     - 按字段拼 CONNECT 描述
   * - ``int MQTTStringFormat_publish(...)``
     - 按字段拼 PUBLISH 描述

客户端层
--------

.. list-table::
   :header-rows: 1
   :widths: 56 44

   * - 接口
     - 说明
   * - ``void MQTTClientInit(...)``
     - 绑定传输层与缓冲区，初始化状态
   * - ``int MQTTConnect(...)``
     - 连接，返回服务端返回码
   * - ``int MQTTConnectWithResults(...)``
     - 连接，额外输出 ``sessionPresent``
   * - ``int MQTTSubscribe(...)``
     - 订阅并登记回调
   * - ``int MQTTSubscribeWithResults(...)``
     - 订阅，额外输出授予 QoS
   * - ``int MQTTUnsubscribe(...)``
     - 取消订阅并移除回调
   * - ``int MQTTPublish(...)``
     - 发布，按 QoS 完成确认
   * - ``int MQTTSetMessageHandler(...)``
     - 单独设置或移除主题回调
   * - ``int MQTTYield(...)``
     - 在给定时间内驱动收包与保活
   * - ``int MQTTIsConnected(...)``
     - 查询逻辑连接状态
   * - ``int MQTTDisconnect(...)``
     - 发 DISCONNECT 并关闭会话
   * - ``int MQTTStartTask(...)``
     - 启动后台任务，需 ``MQTT_TASK``

客户端层内部函数
----------------

.. list-table::
   :header-rows: 1
   :widths: 54 46

   * - 接口
     - 说明
   * - ``int cycle(...)``
     - 单步协议引擎，读一包并处理
   * - ``int waitfor(...)``
     - 循环 ``cycle`` 直到等到指定报文
   * - ``int keepalive(...)``
     - 保活检查，必要时发 PINGREQ
   * - ``int deliverMessage(...)``
     - 按主题把消息派发给回调
   * - ``int sendPacket(...)``
     - 循环写直到写完或超时
   * - ``int readPacket(...)``
     - 读一整包到 ``readbuf``
   * - ``void MQTTCloseSession(...)``
     - 清连接标志，按需清订阅表
   * - ``void MQTTCleanSession(...)``
     - 清空全部主题回调槽位

平台层
------

.. list-table::
   :header-rows: 1
   :widths: 56 44

   * - 接口
     - 说明
   * - ``void TimerInit(Timer *)``
     - 初始化定时器
   * - ``void TimerCountdownMS(...)``
     - 设定毫秒超时
   * - ``void TimerCountdown(...)``
     - 设定秒超时
   * - ``char TimerIsExpired(Timer *)``
     - 是否到期
   * - ``int TimerLeftMS(Timer *)``
     - 剩余毫秒，已到期返回 0
   * - ``void NetworkInit(Network *)``
     - 初始化传输对象
   * - ``int NetworkConnect(...)``
     - 建立连接，0 表示成功
   * - ``void NetworkDisconnect(...)``
     - 关闭连接
   * - ``int linux_read(...)`` / ``linux_write(...)``
     - Linux 收发实现
   * - ``int FreeRTOS_read(...)`` / ``FreeRTOS_write(...)``
     - FreeRTOS 收发实现
   * - ``void MutexInit(Mutex *)``
     - 创建互斥量，需 ``MQTT_TASK``
   * - ``int MutexLock(...)`` / ``MutexUnlock(...)``
     - 加锁与解锁
   * - ``int ThreadStart(...)``
     - 创建后台任务
