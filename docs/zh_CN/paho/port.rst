.. _sec-port:

移植与构建
==========

客户端层不认识任何操作系统 API，它只依赖两组符号：一组定时器函数，一个带两个函数指针的传输对象。移植的本质就是「把这两组符号实现对」，客户端代码一行都不用改。仓库自带 Linux 与 FreeRTOS 两份实现，可以作为模板。

需要实现的符号
--------------

.. list-table:: 平台适配层的完整接口
   :header-rows: 1
   :widths: 43 13 44

   * - 符号
     - 类型
     - 语义要求
   * - ``TimerInit``
     - 函数
     - 初始化定时器。约定「刚初始化即已到期」
   * - ``TimerCountdownMS``
     - 函数
     - 设定毫秒级超时
   * - ``TimerCountdown``
     - 函数
     - 设定秒级超时
   * - ``TimerIsExpired``
     - 函数
     - 查询是否到期，返回非 0 表示已到期
   * - ``TimerLeftMS``
     - 函数
     - 剩余毫秒；已到期返回 0，不返回负数
   * - ``struct Timer``
     - 类型
     - 定时器结构体，字段由平台自定
   * - ``struct Network``
     - 类型
     - 传输对象，至少含 ``mqttread`` 与 ``mqttwrite`` 两个函数指针
   * - ``NetworkInit``
     - 函数
     - 初始化传输对象，把函数指针指向具体实现
   * - ``NetworkConnect``
     - 函数
     - 建立连接，返回 0 表示成功
   * - ``NetworkDisconnect``
     - 函数
     - 关闭连接

若启用 ``MQTT_TASK``，还要额外提供 ``Mutex`` （``MutexInit`` / ``MutexLock`` / ``MutexUnlock``）与 ``Thread`` （``ThreadStart``）。

两个函数指针的语义必须严格遵守，否则上层无法正确判断：

.. code-block:: none
   :caption: mqttread / mqttwrite 的返回值约定

   mqttread(net, buf, len, timeout_ms)
       > 0   实际读到的字节数，可以小于 len（超时）
       = 0   对端正常关闭
       < 0   真错误

   mqttwrite(net, buf, len, timeout_ms)
       > 0   实际写入的字节数，可以小于 len（发送缓冲满）
       < 0   真错误

「部分读」与「部分写」是常态而不是异常，上层会自己循环补足。把「超时」当成「错误」返回负值，会让客户端误判链路已断而频繁重连。

Linux 实现要点
--------------

.. code-block:: none
   :caption: MQTTLinux.c 的关键选择

   定时器   用 gettimeofday 记录「绝对到期时刻」，每次查询现算差值
   读超时   setsockopt(SO_RCVTIMEO) + 循环 recv，读到 len 或超时
   写超时   setsockopt(SO_SNDTIMEO) + 单次 write，剩余部分由上层补发
   信号     初始化时 signal(SIGPIPE, SIG_IGN)
   建连     getaddrinfo 后优先取 IPv4 结果，再 socket + connect

三个容易被忽略的细节：

**绝对时刻而非剩余时长。** 定时器存的是到期时刻，因此查询频率不影响准确性，也不会因为循环里多做几件事而漂移。

**必须先忽略 SIGPIPE。** 对端关闭后继续写会触发该信号，默认动作是杀死进程。在守护进程或设备固件里，这表现为「拔网线后程序直接消失」，很难查。

**只支持 IPv4。** ``NetworkConnect`` 在解析结果里优先挑 ``AF_INET``，纯 IPv6 环境会返回失败。要支持 IPv6，需把 ``sockaddr_in`` 换成 ``sockaddr_storage`` 并同时处理两种族。

FreeRTOS 实现要点
-----------------

.. code-block:: none
   :caption: MQTTFreeRTOS.c 的关键选择

   定时器   TimeOut_t + xTicksToWait，靠 xTaskCheckForTimeOut 就地更新
   精度     tick，1 ms 以下的超时会被截断成 0
   网络     FreeRTOS_socket / FreeRTOS_connect / FreeRTOS_recv / FreeRTOS_send
   互斥     xSemaphoreCreateMutex，带优先级继承
   线程     xTaskCreate，栈取 configMINIMAL_STACK_SIZE * 5

与 Linux 版的差别有三处：定时器精度受 ``configTICK_RATE_HZ`` 限制；传输对象多一个 ``disconnect`` 函数指针，因为 FreeRTOS 的 socket 必须显式关闭；读写函数各自使用局部 ``TimeOut_t``，所以每次调用都重新计时。

.. note::

   ``FreeRTOS_write`` 里设置的 socket 选项是 ``FREERTOS_SO_RCVTIMEO``，严格说应为 ``FREERTOS_SO_SNDTIMEO``，属原实现的复制痕迹。由于每次 ``send`` 都是非阻塞尝试、循环由函数自己控制，实际影响很小。移植到自己的平台时顺手改对即可。

移植清单
--------

按这个顺序做，每步都能单独验证：

#. 复制一份 ``MQTTLinux.c/.h``，改名成目标平台（例如 ``MQTTMyRTOS.c/.h``）。
#. 先只实现 ``Timer`` 那一组，写个测试：设定 100 ms，轮询 ``TimerIsExpired`` 应在 100 ms 后变真，``TimerLeftMS`` 单调递减到 0。
#. 再实现 ``Network``：先用回环地址连通，验证 ``mqttread`` 在超时时返回 0（而不是 -1）、对端关闭时返回 0、出错时返回负值。
#. 把 ``MQTTCLIENT_PLATFORM_HEADER`` 定义成新头文件名，编译时用 ``-DMQTTCLIENT_PLATFORM_HEADER=MQTTMyRTOS.h``，这样不必改 ``MQTTClient.h``。
#. 用仓库自带的 ``samples`` 做端到端验证：先跑 ``qos0pub``，再跑 ``pub0sub1``，最后跑 ``pub0sub1_nb`` 验证非阻塞路径。
#. 最后按实际报文大小调整两个缓冲区，并核对 ``MAX_MESSAGE_HANDLERS``。

.. warning::

   若目标平台的栈很小，注意 ``MQTTClient`` 结构体本身就不小：``messageHandlers`` 每槽两个指针，默认 5 槽；再加上两个缓冲区指针与两个 Timer。把客户端对象声明为 ``static`` 或全局，不要放在任务栈上。

构建与编译选项
--------------

仓库根目录的 ``CMakeLists.txt`` 会依次加入 ``MQTTPacket``、``MQTTClient``、``MQTTClient-C`` 三个子目录，版本号由 ``PAHO_VERSION_MAJOR/MINOR/PATCH`` 给出（当前 1.0.0）。

.. code-block:: bash
   :caption: 在 Linux 上构建

   mkdir build.paho && cd build.paho
   cmake ..
   make

.. code-block:: bash
   :caption: 直接编译 C 客户端与 Linux 适配层

   gcc -O2 -I MQTTPacket/src -I MQTTClient-C/src \
       MQTTPacket/src/*.c MQTTClient-C/src/MQTTClient.c \
       MQTTClient-C/src/linux/MQTTLinux.c \
       your_app.c -o your_app

与本次编译相关的宏：

.. list-table:: 编译期宏
   :header-rows: 1
   :widths: 45 11 44

   * - 宏
     - 默认
     - 作用
   * - ``MAX_MESSAGE_HANDLERS``
     - 5
     - 主题处理器槽位数，直接决定 RAM 占用
   * - ``MQTT_TASK``
     - 未定义
     - 启用互斥量与后台任务，提供 ``MQTTStartTask``
   * - ``MQTTCLIENT_PLATFORM_HEADER``
     - 未定义
     - 指定平台头文件名，避免改源码
   * - ``MQTT_CLIENT``
     - 未定义
     - 编译 ``MQTTFormat_toClientString``
   * - ``MQTT_SERVER``
     - 未定义
     - 编译 ``MQTTFormat_toServerString``
   * - ``WIN32_DLL`` / ``WIN64_DLL``
     - 未定义
     - 把 ``DLLExport`` 展开为 ``__declspec(dllexport)``
   * - ``LINUX_SO``
     - 未定义
     - 把 ``DLLExport`` 展开为 ``visibility("default")``
   * - ``REVERSED``
     - 未定义
     - 切换首字节位域的排列顺序

其中 ``REVERSED`` 值得特别留意：它只影响 ``MQTTHeader``、``MQTTConnectFlags``、``MQTTConnackFlags`` 三个位域联合体。换到不常见的目标平台后，第一个要验证的就是「收到的 PUBLISH 首字节解析出来的类型是不是 3」，若不是，就该考虑这个宏。

资源占用
--------

粗略的量级如下，实际取决于编译器与优化等级：

.. list-table:: 资源量级
   :header-rows: 1
   :widths: 25 36 39

   * - 项目
     - 量级
     - 说明
   * - 代码体积
     - 报文层约 4~6 KB
     - 只做编解码，不含客户端逻辑
   * - 代码体积
     - 客户端层再加约 6~8 KB
     - 含状态机、保活与分发
   * - RAM（静态）
     - 客户端对象约 100 字节
     - 含 5 个处理器槽
   * - RAM（缓冲区）
     - 两块各 256 字节起
     - 由最大报文决定，是主要开销
   * - 栈
     - 单线程 512 字节起
     - 回调里做的事越多，需要越多

如果只做「发一包、收一包」的极简设备，可以只用报文层，把客户端层的几 KB 全省下来 —— 代价是要自己写读取循环与确认逻辑。
