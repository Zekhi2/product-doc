Paho MQTT 嵌入式 C 客户端源码手册
=================================

Eclipse Paho 的 embedded-c 是 MQTT 协议在资源受限设备上的一份参考实现。它刻意分成三层：最底层的 ``MQTTPacket`` 只做报文的序列化与反序列化，不碰网络、不分配内存；中间层 ``MQTTClient-C`` 在它之上实现连接、订阅、发布、保活与消息分发，是一个同步阻塞的客户端；最外层只提供定时器与传输对象两个抽象，因此同一份客户端代码可以跑在 Linux、FreeRTOS、mbed 或裸机上。

这种「把协议与平台彻底切开」的做法，使它成为阅读 MQTT 3.1.1 报文格式的最佳样本：每个字段的写入顺序、每个长度字段的来源、每种 QoS 的确认链条，都能在几百行 C 代码里一一对上。本手册面向需要移植、裁剪或二次开发这套源码的嵌入式工程师，先讲清分层与数据模型，再按报文类型逐个说明编解码，最后讲客户端的流程与移植要点。

手册内容对应的源码版本为 ``1.0.0`` （即 ``CMakeLists.txt`` 中的 ``PAHO_VERSION``），书中函数签名、行为细节与注释均以该版本源码为准。仓库内的源码已补充中文注释，原有英文注释与代码保持不动，因此可以把本手册与源码对照阅读。

.. list-table:: 本手册覆盖的能力
   :header-rows: 1
   :widths: 13 45 42

   * - 能力
     - 入口
     - 说明
   * - 报文编解码
     - ``MQTTSerialize_*`` / ``MQTTDeserialize_*``
     - 把 C 结构体与线上字节流互转，覆盖 CONNECT、PUBLISH、SUBSCRIBE 等全部 14 种报文
   * - 整包读取
     - ``MQTTPacket_read`` / ``MQTTPacket_readnb``
     - 从任意字节源读出一个完整报文，提供阻塞与非阻塞两种形态
   * - 连接管理
     - ``MQTTConnect`` / ``MQTTDisconnect``
     - 完成 CONNECT/CONNACK 握手，维护保活与清会话语义
   * - 订阅与发布
     - ``MQTTSubscribe`` / ``MQTTPublish``
     - 同步完成 SUBSCRIBE/SUBACK 往返，以及三级 QoS 各自的确认流程
   * - 消息分发
     - ``MQTTSetMessageHandler``
     - 按主题（含 ``+`` 与 ``#`` 通配）把收到的 PUBLISH 派发给回调
   * - 平台移植
     - ``Timer`` / ``Network``
     - 只需实现定时器与收发两组函数，即可接入新的 RTOS 或裸机环境

.. note::

   **阅读约定**：带 ``MQTTPacket_`` 前缀的函数属于报文层，带 ``MQTT`` 前缀的属于客户端层；标记为「内部」的函数是源文件里的 ``static`` 函数，不能直接调用，但理解它们才能判断边界行为。示例代码默认已包含 ``#include "MQTTClient.h"`` 或 ``#include "MQTTPacket.h"``。长度单位除特别说明外均为字节。

全书结构如下：「分层与数据模型」建立三层职责、报文骨架与所有权规则；「固定头与整包读取」讲变长整数编码与两种读取方式；「连接报文」「发布报文」「订阅报文」三章按报文族逐个说明字段与顺序；「客户端流程」讲状态机、同步等待与消息分发；「移植与构建」给出平台适配清单与编译选项；附录 A 是分组 API 速查表，附录 B 汇总术语。

.. toctree::
   :maxdepth: 2

   overview
   packet
   connect
   publish
   subscribe
   client
   port
   appendix_api
   appendix_glossary
