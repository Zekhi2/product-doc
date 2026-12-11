.. _sec-client:

客户端流程
==========

报文层解决「字节怎么拼」，客户端层解决「什么时候拼、拼完等什么」。这一层的全部逻辑可以压缩成一句话：每个接口发一个请求，然后在同一个函数里等它的应答；等待由 ``waitfor`` 驱动 ``cycle``，而 ``cycle`` 每转一圈处理一个报文。理解了这个循环，剩下的都是细节。

客户端对象
----------

.. c:struct:: MQTTClient

   客户端的全部状态。没有全局变量，所以多个实例可以共存，前提是各自拥有独立的缓冲区与传输对象。

   .. c:member:: unsigned int next_packetid

      下一个报文标识符，在 1 ~ 65535 之间循环，跳过 0。

   .. c:member:: unsigned int command_timeout_ms

      每个同步命令的总超时（毫秒）。连接、订阅、发布都用它做上限。

   .. c:member:: size_t buf_size

      发送缓冲区容量，由调用者提供。

   .. c:member:: size_t readbuf_size

      接收缓冲区容量。小于最大报文时，收包会返回 ``BUFFER_OVERFLOW``。

   .. c:member:: unsigned char *buf

      发送缓冲区，序列化结果写在这里。

   .. c:member:: unsigned char *readbuf

      接收缓冲区。解析出的主题与载荷都指向它内部，因此它的生命周期决定了这些指针的有效期。

   .. c:member:: unsigned int keepAliveInterval

      保活周期（秒），0 表示关闭保活。连接时从 ``options`` 抄入。

   .. c:member:: char ping_outstanding

      已发 PINGREQ 但未收到 PINGRESP。为 1 时再次到期即判定链路失效。

   .. c:member:: int isconnected

      逻辑连接状态，不等于底层 TCP 状态。

   .. c:member:: int cleansession

      清会话标志。为 1 时关闭会话会顺带清空订阅表。

   .. c:member:: struct MessageHandlers messageHandlers[MAX_MESSAGE_HANDLERS]

      主题与回调的定长表。槽位用完后再订阅会失败。

   .. c:member:: void (*defaultMessageHandler)(MessageData *)

      没有命中任何槽位时的兜底回调，可为 ``NULL``。

   .. c:member:: Network *ipstack

      传输对象，提供 ``mqttread`` 与 ``mqttwrite`` 两个函数指针。

   .. c:member:: Timer last_sent

      最近一次成功发送的时刻，用于保活判断。

   .. c:member:: Timer last_received

      最近一次成功接收的时刻，同样用于保活判断。

   .. c:member:: Mutex mutex

      仅 ``MQTT_TASK`` 模式存在，保护「发送缓冲区 + 在途请求」这组共享状态。

   .. c:member:: Thread thread

      仅 ``MQTT_TASK`` 模式存在，后台收包任务的句柄。

两个缓冲区都由调用者提供，库不分配。这是一个刻意的设计：嵌入式上缓冲区大小往往要按最坏报文精算，交给库去猜不如让使用者直接给。

初始化与连接
------------

.. c:function:: void MQTTClientInit(MQTTClient *client, Network *network, unsigned int command_timeout_ms, unsigned char *sendbuf, size_t sendbuf_size, unsigned char *readbuf, size_t readbuf_size)

   初始化客户端对象。

   :param client: 待初始化的对象。
   :param network: 已完成 ``NetworkInit`` 的传输对象。
   :param command_timeout_ms: 同步命令超时。
   :param sendbuf: 发送缓冲区，容量建议不小于「最大待发报文」。
   :param readbuf: 接收缓冲区，容量建议不小于「最大待收报文」。
   :return: 无。

   它把全部槽位置空、状态清零、定时器初始化。注意 ``DefaultClient`` 那个初始化宏只覆盖前 9 个字段，不能替代本函数。

.. c:function:: int MQTTConnect(MQTTClient *client, MQTTPacket_connectData *options)

   完成 MQTT 层的连接握手。

   :param options: 连接参数；传 ``NULL`` 使用默认值（3.1.1、保活 60 秒、清会话）。
   :return: 服务端的 ``connack_rc``：0 表示接受，非 0 是拒绝原因；``FAILURE`` 表示超时或协议错误。

   调用前传输层必须已经连上（``NetworkConnect`` 成功）。本函数只负责 CONNECT / CONNACK 这一来一回，不碰 socket 的建立。

.. c:function:: int MQTTConnectWithResults(MQTTClient *client, MQTTPacket_connectData *options, MQTTConnackData *data)

   与 :c:func:`MQTTConnect` 相同，额外输出 ``sessionPresent``，用来判断服务端是否恢复了上次的会话。

同步等待模型
------------

所有接口的内部结构都是「发 → 等」。等待的核心是这两个函数：

.. c:function:: int waitfor(MQTTClient *c, int packet_type, Timer *timer)

   反复调用 ``cycle`` 直到收到指定类型的报文。

   :param packet_type: 期望的报文类型，如 ``CONNACK``、``PUBACK``。
   :param timer: 超时定时器，到期即退出。
   :return: ``cycle`` 的返回值；等于 ``packet_type`` 表示等到，负数表示出错。

   它并不「只处理期望的报文」：等待期间收到的 PUBLISH 会被正常分发、收到 PINGRESP 会清标志。这正是同步客户端能工作的原因，也是「回调可能在意想不到的时机触发」的根源。

.. c:function:: int cycle(MQTTClient *c, Timer *timer)

   单步协议引擎：读一个报文并按类型处理，最后跑一次保活检查。

   :return: 报文类型；0 表示这次没读到东西；负数表示出错。

   分派规则如下。

   .. list-table:: cycle 的报文分派
      :header-rows: 1
      :widths: 27 40 33

      * - 报文
        - 处理
        - 说明
      * - CONNACK / PUBACK / SUBACK / UNSUBACK
        - 直接返回类型
        - 纯确认，由 ``waitfor`` 判断是否就是它在等的那一个
      * - PUBLISH
        - 分发回调，按 QoS 回 PUBACK 或 PUBREC
        - QoS 0 不回；QoS 1 回 PUBACK；QoS 2 回 PUBREC
      * - PUBREC
        - 回 PUBREL
        - QoS 2 的第二步，自动完成
      * - PUBREL
        - 回 PUBCOMP
        - QoS 2 收尾，自动完成
      * - PUBCOMP
        - 直接返回类型
        - 发送方等的最后一个包
      * - PINGRESP
        - 清 ``ping_outstanding``
        - 保活闭环
      * - 其它 / 读失败
        - 返回错误并关闭会话
        - 不可恢复，交给上层重连

由此可以推出一个实用结论：**QoS 2 的四个报文往返，在上层看来只有两次调用** —— 发送方调 :c:func:`MQTTPublish` 等 PUBCOMP，中间的 PUBREC/PUBREL 由 ``cycle`` 自动应答；接收方只在回调里看到消息，PUBREC/PUBCOMP 也是自动发的。

.. c:function:: int MQTTYield(MQTTClient *client, int time)

   在 ``time`` 毫秒内反复调用 ``cycle``。

   :param time: 让出时长（毫秒）。
   :return: ``SUCCESS`` 或 ``FAILURE``。

   单线程模型下这是「让协议跑起来」的唯一方式：不调用它就收不到下行报文，保活也不会发，服务端会在 1.5 倍保活时间后断开。

保活
----

.. c:function:: int keepalive(MQTTClient *c)

   检查并发送 PINGREQ。

   :return: ``SUCCESS``；``FAILURE`` 表示链路已死。

   判断依据是 ``last_sent`` 与 ``last_received`` 两个定时器：任一到期就要发 PINGREQ，并置 ``ping_outstanding``；如果到期时它已经是 1，说明上一轮 PINGREQ 没有回应，直接判死。发 PINGREQ 时给了 1 秒局部超时，避免在保活里卡住整个循环。

.. list-table:: 保活相关的三个时间点
   :header-rows: 1
   :widths: 39 37 24

   * - 时间点
     - 由谁维护
     - 作用
   * - ``last_sent``
     - 每次 ``sendPacket`` 成功后重置
     - 判断「我多久没发了」
   * - ``last_received``
     - 每读到一包后重置
     - 判断「我多久没收到了」
   * - ``ping_outstanding``
     - 发 PINGREQ 置 1，收 PINGRESP 清 0
     - 区分「刚到期」与「到期了还没回应」

消息分发
--------

.. c:function:: int deliverMessage(MQTTClient *c, MQTTString *topicName, MQTTMessage *message)

   把一条消息派发给匹配的回调。

   :return: ``SUCCESS`` 表示至少命中一个回调；``FAILURE`` 表示没有命中且没有兜底回调。

   匹配规则是「先精确、再通配」：遍历所有槽位，``MQTTPacket_equals`` 完全相等或 ``isTopicMatched`` 通配匹配都算命中。一个主题可以同时命中多个槽位（例如 ``sensor/#`` 与 ``sensor/+`` 并存），它们都会被调用。

.. c:function:: char isTopicMatched(char *topicFilter, MQTTString *topicName)

   主题过滤器的通配匹配。

   :param topicFilter: 订阅时给出的过滤器，必须以 ``'\0'`` 结尾。
   :param topicName: 收到的主题，长度限定形式。
   :return: 1 表示匹配，0 表示不匹配。

   两个通配符的语义是：

   .. list-table:: 通配符
      :header-rows: 1
      :widths: 13 20 67

      * - 符号
        - 匹配范围
        - 约束
      * - ``+``
        - 恰好一层
        - 必须独占一层，``sensor/+/temp`` 匹配 ``sensor/1/temp``，不匹配 ``sensor/1/2/temp``
      * - ``#``
        - 剩余所有层
        - 只能出现在末尾，``sensor/#`` 匹配 ``sensor`` 本身与它的所有子层

   函数本身不做过滤器语法校验，``#`` 出现在中间这类非法写法不会被拦下。过滤器来自你的代码，保证合法即可。

.. c:function:: int MQTTSetMessageHandler(MQTTClient *c, const char *topicFilter, messageHandler messageHandler)

   设置或移除某个主题的处理器。

   :param topicFilter: 主题过滤器。**只保存指针，不拷贝字符串**，所以必须是长生命周期的常量或静态字符串。
   :param messageHandler: 回调；传 ``NULL`` 表示移除。
   :return: ``SUCCESS`` 或 ``FAILURE`` （没有空槽）。

订阅、取消与发布
----------------

.. c:function:: int MQTTSubscribe(MQTTClient *client, const char *topicFilter, enum QoS qos, messageHandler handler)

   订阅一个主题过滤器，并在授予成功后登记回调。

   :param topicFilter: 过滤器，可含 ``+`` 与 ``#``。
   :param qos: 请求的 QoS，服务端可能降级。
   :param handler: 收到消息时的回调。
   :return: ``SUCCESS`` 或 ``FAILURE``。

   流程是 SUBSCRIBE → 等 SUBACK → 授予值不是 ``0x80`` 才登记。失败时会关闭会话，因为此时协议状态已不可信。

.. c:function:: int MQTTSubscribeWithResults(MQTTClient *client, const char *topicFilter, enum QoS qos, messageHandler handler, MQTTSubackData *data)

   与 :c:func:`MQTTSubscribe` 相同，额外输出服务端实际授予的 QoS。

.. c:function:: int MQTTUnsubscribe(MQTTClient *client, const char *topicFilter)

   取消订阅，并在收到 UNSUBACK 后清掉本地回调。服务端对未订阅过的主题同样回 UNSUBACK，所以本地清理总能完成。

.. c:function:: int MQTTPublish(MQTTClient *client, const char *topicName, MQTTMessage *message)

   发布一条消息，按 QoS 完成对应的确认流程。

   :param topicName: 主题，不能含通配符。
   :param message: 消息。QoS 1/2 时 ``id`` 会被分配并回写。
   :return: ``SUCCESS`` 或 ``FAILURE``。

   三种 QoS 的差异在调用层面只体现为「等哪个包」：QoS 0 不等，QoS 1 等 PUBACK，QoS 2 等 PUBCOMP。

.. c:function:: int MQTTDisconnect(MQTTClient *client)

   发 DISCONNECT 并关闭会话。即使发送失败也会关会话，保证本地状态不会卡在「已连接」。它不关闭 socket，那是 ``NetworkDisconnect`` 的职责。

两种运行方式
------------

.. list-table:: 单线程与后台任务
   :header-rows: 1
   :widths: 26 45 29

   * - 方式
     - 用法
     - 代价
   * - 单线程
     - 主循环里反复调 :c:func:`MQTTYield`
     - 没有额外任务与栈，但收包时机取决于调用频率
   * - ``MQTT_TASK``
     - 调一次 :c:func:`MQTTStartTask`，之后不再调 ``MQTTYield``
     - 多一个任务与互斥量，各接口自动加锁

.. c:function:: void MQTTRun(void *parm)

   后台任务的主循环：每 500 ms 跑一次 ``cycle``，没有数据也不会长时间阻塞。

.. c:function:: int MQTTStartTask(MQTTClient *client)

   启动后台任务，入口是 :c:func:`MQTTRun`。返回 ``ThreadStart`` 的结果。

.. warning::

   两种方式不能混用。``MQTT_TASK`` 打开后若仍调用 ``MQTTYield``，会有两个执行流同时操作同一份 ``buf`` 与 ``readbuf``，表现为随机的解析错误。

失败处理
--------

客户端层的失败分三级，处理方式不同：

.. list-table:: 三级失败
   :header-rows: 1
   :widths: 32 29 39

   * - 现象
     - 原因
     - 处理
   * - 返回 ``FAILURE``
     - 超时、对端拒绝、或本地缓冲区不足
     - 会话已被关闭，重连后重做订阅
   * - 收包返回 ``BUFFER_OVERFLOW``
     - 收到的报文大于 ``readbuf_size``
     - 加大接收缓冲区，重连
   * - 回调没有触发
     - 主题不匹配，或槽位已满
     - 检查过滤器语法与 ``MAX_MESSAGE_HANDLERS``

关闭会话的行为值得记住：:c:func:`MQTTCloseSession` 清 ``ping_outstanding`` 与 ``isconnected``，并且 **仅在 cleansession 为 1 时** 清空订阅表。所以「清会话」这个连接参数的真正作用点是这里 —— 它决定了重连后要不要重新订阅。

.. code-block:: c
   :caption: 一个完整的最小客户端

   #include "MQTTClient.h"
   #include "MQTTLinux.h"

   static Network net;
   static MQTTClient client;
   static unsigned char sendbuf[256], readbuf[256];

   static void on_msg(MessageData *md)
   {
       MQTTMessage *m = md->message;
       /* 内容只在回调内有效，需要留存请自行拷贝 */
       printf("payload %d bytes\n", (int)m->payloadlen);
   }

   int main(void)
   {
       MQTTPacket_connectData opts = MQTTPacket_connectData_initializer;
       MQTTMessage msg = {0};

       NetworkInit(&net);
       if (NetworkConnect(&net, "broker.example.com", 1883) != 0)
           return -1;

       MQTTClientInit(&client, &net, 30000, sendbuf, sizeof(sendbuf),
                      readbuf, sizeof(readbuf));

       opts.MQTTVersion = 4;
       opts.clientID.cstring = "dev-01";
       opts.keepAliveInterval = 60;
       if (MQTTConnect(&client, &opts) != 0)
           return -1;

       MQTTSubscribe(&client, "cmd/#", QOS1, on_msg);

       msg.qos = QOS0;
       msg.payload = "hello";
       msg.payloadlen = 5;
       MQTTPublish(&client, "status", &msg);

       for (;;)
           MQTTYield(&client, 1000);   /* 驱动收包与保活 */
   }
