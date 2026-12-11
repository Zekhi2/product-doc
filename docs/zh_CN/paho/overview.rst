.. _sec-overview:

分层与数据模型
==============

这套代码的设计目标只有两条：把 MQTT 协议讲到「字节级可验证」，同时把「怎么发字节」完全推给调用者。围绕这两条目标，它切出了三层，每层只依赖下一层的少数几个符号。

三层职责
--------

.. list-table:: 目录与职责
   :header-rows: 1
   :widths: 30 17 53

   * - 目录
     - 内容
     - 职责
   * - ``MQTTPacket``
     - 报文编解码
     - 提供 ``MQTTSerialize_*`` 与 ``MQTTDeserialize_*``，只与内存缓冲区打交道：不打开 socket、不分配内存、不保存状态
   * - ``MQTTClient-C``
     - C 客户端
     - 在报文层之上实现连接、订阅、发布、保活与消息分发，全部接口同步阻塞
   * - ``MQTTClient``
     - C++ 客户端
     - 与 C 版功能等价，用类封装；只适合能用 C++ 的平台，本手册不展开
   * - ``MQTTClient-C/src/<平台>``
     - 平台适配
     - 实现 ``Timer`` 与 ``Network`` 两组符号；仓库自带 Linux 与 FreeRTOS 两份

依赖方向是单向的：客户端层包含报文层的头文件，报文层完全不知道客户端的存在。所以只做「发一包、收一包」的场合，可以只用报文层，把几百 KB 的客户端逻辑整个省掉。

报文骨架
--------

所有 MQTT 报文都是同一套三段式结构，读懂一次即可套用到 14 种报文：

.. code-block:: none
   :caption: 通用报文骨架

   固定头   1 字节   高 4 位 = 报文类型，低 4 位 = 标志（retain / qos / dup）
             1~4 字节 剩余长度（变长整数，表示「可变头 + 载荷」的字节数）
   可变头   随类型而定，例如 CONNECT 的协议名与版本、PUBLISH 的主题名
   有效载荷 随类型而定，例如 PUBLISH 的消息体、SUBSCRIBE 的过滤器列表

「剩余长度」不包含固定头自身的字节，这一点是算错缓冲区大小的头号原因。:c:func:`MQTTPacket_len` 负责把剩余长度换算成整包长度，序列化函数都先用它做容量校验。

首字节的位域
------------

.. c:union:: MQTTHeader

   首字节的两种访问视角。``byte`` 用于整体读写，``bits`` 用于逐字段访问。

   .. c:member:: unsigned char byte

      首字节整体值。

   .. c:member:: unsigned int type : 4

      报文类型，取值 1~14，与 ``enum msgTypes`` 对应。

   .. c:member:: unsigned int dup : 1

      重发标志。只在重发同一报文时置 1，首次发送必须为 0。

   .. c:member:: unsigned int qos : 2

      QoS 等级，仅 PUBLISH 使用；SUBSCRIBE 与 UNSUBSCRIBE 固定为 1。

   .. c:member:: unsigned int retain : 1

      保留标志，仅 PUBLISH 使用：为 1 时服务端把该消息保存为对应主题的最新值。

位域的排列顺序依赖编译器的大小端与位序，源码用 ``REVERSED`` 宏在两种常见布局之间切换。交叉编译到不常见的目标平台时，第一个要实测的就是「首字节读出来类型对不对」。

字符串的两种表示
----------------

MQTT 的字符串在线上是「2 字节长度 + 内容」，内容里允许出现 ``'\0'``，因此不能用 C 字符串表示。

.. c:struct:: MQTTString

   一个 MQTT 字符串，两种表示只会有其一有效。

   .. c:member:: char *cstring

     发送方向使用。长度由 ``strlen`` 得出，所以内容里不能有 ``'\0'``。

   .. c:member:: MQTTLenString lenstring

     接收方向使用。``data`` 指向缓冲区内部，``len`` 是长度，内容可以包含 ``'\0'``。

:c:func:`MQTTstrlen` 与 :c:func:`writeMQTTString` 必须遵循同一套优先级（``cstring`` 优先），否则「按 cstring 算的长度」会配上「按 lenstring 写的内容」，报文直接错位。源码里两者都写成「``lenstring.len > 0`` 先用长度限定，否则用 ``cstring``」，是一致的。

所有权与生命周期
----------------

这是使用这套代码时最容易出错的地方，记住三条即可。

.. list-table:: 谁分配、谁释放
   :header-rows: 1
   :widths: 30 40 30

   * - 对象
     - 来源
     - 生命周期
   * - 发送缓冲区
     - 调用者提供（``MQTTClientInit`` 的 ``sendbuf``）
     - 覆盖整个连接过程，库只借用不释放
   * - 接收缓冲区
     - 调用者提供（``readbuf``）
     - 同上；解析出的字符串与载荷都指向它内部
   * - 解析出的字符串 / 载荷
     - ``MQTTDeserialize_*`` 输出
     - 随 ``readbuf`` 一起失效，下一包覆盖后指针即作废
   * - 订阅回调里的 ``MessageData``
     - 库内部栈上构造
     - 仅在回调执行期间有效，需要留存必须自己拷贝

.. warning::

   报文层与客户端层都不做任何内存分配，全库没有一次 ``malloc``。这既是它能进极小 Flash 的原因，也意味着 **没有任何接口会把数据「拷一份给你」**。需要跨包保存主题或载荷时，调用者必须自己拷贝，并且注意长度不是以 ``'\0'`` 结尾的。

连接与会话语义
--------------

MQTT 是长连接协议，连接一旦建立，双方靠三样东西维持状态。

.. list-table:: 三个与会话相关的参数
   :header-rows: 1
   :widths: 34 25 41

   * - 参数
     - 含义
     - 在源码中的落点
   * - ``keepAliveInterval``
     - 保活周期（秒）。客户端在此周期内无报文可发时必须发 PINGREQ；服务端在 1.5 倍周期内收不到任何报文就断开
     - 连接时从 ``options`` 抄进 ``MQTTClient``，由 :c:func:`keepalive` 与两个 Timer 维护
   * - ``cleansession``
     - 为 1 表示不保留会话：重连后服务端丢弃订阅与未完成消息
     - 同样抄进客户端对象，由 :c:func:`MQTTCloseSession` 决定是否清空订阅表
   * - ``willFlag`` 与遗嘱
     - 客户端异常掉线时由服务端代发的最后一条消息
     - 只在 CONNECT 报文的编解码里出现，客户端层不参与

保活的实现细节值得单独一提：源码维护 ``last_sent`` 与 ``last_received`` 两个定时器，只要其中任一到期就发 PINGREQ，并把 ``ping_outstanding`` 置 1；收到 PINGRESP 才清零。如果下一次到期时 ``ping_outstanding`` 仍为 1，说明链路已死，:c:func:`keepalive` 直接返回失败，上层随即关闭会话。

线程模型
--------

客户端默认是「一个线程 + 一个同步调用栈」的模型，全部状态放在 ``MQTTClient`` 结构体里，没有全局变量。由此得出两条硬约束：

**同一时刻只能有一个在途请求。** 每个接口都是「发一个请求，然后在本函数里等它的应答」，等的过程由 ``waitfor`` 驱动 ``cycle``。因此不支持流水线，也不允许在两个线程里同时调用同一客户端的接口。

**回调可能在意想不到的时机触发。** ``cycle`` 在等待期间会处理收到的其它报文，包括 PUBLISH。所以你的消息回调可能是在 :c:func:`MQTTPublish` 的调用栈里被调用的。回调里不要再调用本客户端的同步接口（会重入同一份缓冲区），也不要做长耗时操作（会拖住保活）。

若确实需要后台收包，定义 ``MQTT_TASK`` 后客户端会提供互斥量与 :c:func:`MQTTStartTask`，由一个独立任务循环调用 ``cycle``。此时不应再调用 :c:func:`MQTTYield`，两者只能选一个。

已知边界与瑕疵
--------------

源码里有几处值得在读之前就知道的行为，本手册在相应章节会再提一次，这里先集中列出。

.. list-table:: 读源码时容易踩到的边界
   :header-rows: 1
   :widths: 46 25 29

   * - 位置
     - 现象
     - 影响
   * - ``MQTTPacket_decodeBuf``
     - 用文件级静态指针 ``bufptr`` 做游标
     - 不可重入、不可并发；多任务下需自行加锁
   * - ``MQTTDeserialize_suback``
     - 边界判断写作 ``count > maxcount``
     - 授予数量等于 ``maxcount`` 时会多写一个元素，数组应留一个余量
   * - ``MQTTDeserialize_unsubscribe``
     - 形参 ``maxcount`` 未被使用
     - 过滤器数量只受报文长度约束，数组容量需按最大报文预留
   * - ``MQTTFormat_toServerString``
     - 末尾 ``strbuf[strbuflen] = '\0'``
     - 越界写一个字节，缓冲区应多留 1 字节
   * - ``readPacket``
     - ``(rc = mqttread(...) != rem_len)`` 运算符优先级
     - 仍能判出「没读满」，但错误码退化为 0/1
   * - ``MQTTPacket_len``
     - 第三个分段边界写作 ``< 2097151``
     - 恰好 2097151 时多算 1 字节，只会让缓冲区偏大，不会溢出
