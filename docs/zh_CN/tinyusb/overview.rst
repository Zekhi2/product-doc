.. _sec-overview:

架构与设计
==========

TinyUSB 把「USB 协议」和「USB 控制器」彻底分开：协议部分只写一次，控制器部分按芯片各写一份。这条分界线保证了同一份 CDC 类驱动可以在 STM32 的 DWC2、RP2040 的 USBCTRL、nRF52 的 USBD 上原样运行。本章先立住分层、配置与事件模型这三件事，后面两章的所有细节都挂在这三个概念上。

分层结构
--------

自下而上共五层，每一层只认下一层的接口：

.. code-block:: none
   :caption: TinyUSB 的分层

   ┌──────────────────────────────────────────────┐
   │ 应用代码（main / 业务任务）                   │
   ├──────────────────────────────────────────────┤
   │ 类驱动  class/cdc、class/hid、class/msc …     │
   ├──────────────────────────────────────────────┤
   │ 公共 API   tusb.h  ->  tud_* / tuh_*          │
   ├───────────────────────┬──────────────────────┤
   │ 设备栈 device/usbd.c   │ 主机栈 host/usbh.c    │
   ├───────────────────────┴──────────────────────┤
   │ 端点流 tu_edpt_stream_t + 环形缓冲 tu_fifo_t   │
   ├───────────────────────┬──────────────────────┤
   │ DCD  device/dcd.h      │ HCD  host/hcd.h       │
   ├───────────────────────┴──────────────────────┤
   │ 端口驱动 portable/<厂商>/<控制器>/            │
   ├──────────────────────────────────────────────┤
   │ MCU 寄存器                                     │
   └──────────────────────────────────────────────┘

对应用来说只存在一个入口 ``tusb_init()``；对类驱动来说只存在一组端点原语 ``usbd_edpt_*`` 或 ``usbh_edpt_*``；对芯片来说只存在 ``dcd_*`` 或 ``hcd_*`` 这一组函数。**换芯片只改最下面一层，换功能只改最上面一层**，中间三层保持不动，这是这套代码能长期维护的根本原因。

设计取舍
--------

.. list-table:: 四个关键取舍及其后果
   :header-rows: 1
   :widths: 22 34 44

   * - 取舍
     - 做法
     - 使用者需要承担的后果
   * - 不用动态内存
     - 所有缓冲都是静态数组，容量由 ``CFG_TUD_*`` 宏给定
     - 内存可预测、无碎片；但配置写小了会编译期或运行期报错，不会自动扩容
   * - 中断只入队
     - ISR 里只更新标志位并把事件压入队列，协议解析全在任务里做
     - 关中断时间极短；但主循环必须足够快地调用 ``tud_task()``，否则事件会积压
   * - 函数表 + 编译期裁剪
     - 每个类驱动是一张回调表，未启用的用 ``CFG_TUD_*`` 整段裁掉
     - 未用功能零开销；但不能在运行时加载一个新的类驱动
   * - 控制传输串行化
     - 主机侧同一时刻只允许一个控制传输在总线上，其余排队
     - 时序简单、可预测；但多个类驱动同时发请求时延迟会叠加

目录地图
--------

.. list-table:: 源码目录与职责
   :header-rows: 1
   :widths: 30 70

   * - 路径
     - 职责
   * - ``src/tusb.c`` ``src/tusb.h``
     - 栈顶公共层：初始化分派、中断分派、描述符查找、端点与流的公共实现
   * - ``src/tusb_option.h``
     - 所有编译期配置的收口，把 ``CFG_*`` 推导成 ``CFG_TUD_ENABLED`` 等派生宏
   * - ``src/common/``
     - 与硬件无关的基础设施：类型与描述符定义、安全内存操作、环形缓冲、断言与日志
   * - ``src/device/``
     - 设备栈 ``usbd.c``、类驱动接口 ``usbd_pvt.h``、控制器接口 ``dcd.h``
   * - ``src/host/``
     - 主机栈 ``usbh.c``、hub 支持 ``hub.c``、类驱动接口 ``usbh_pvt.h``、控制器接口 ``hcd.h``
   * - ``src/class/``
     - 13 个 USB 类的设备侧与主机侧驱动，每个类一个子目录
   * - ``src/portable/``
     - 按芯片厂商划分的端口驱动，编译时只选一个
   * - ``src/osal/``
     - 操作系统抽象层：队列、互斥量、临界区，裸机与 10 种 RTOS 各一份

配置宏体系
----------

TinyUSB 没有「运行时配置」，一切都在编译期决定。应用只需要提供一份 ``tusb_config.h``，其中必填的只有三项：芯片型号、操作系统、端口模式。

.. code-block:: c
   :caption: 一份最小的 tusb_config.h

   // 1) 用哪颗芯片：决定选哪个 port
   #define CFG_TUSB_MCU          OPT_MCU_STM32F4

   // 2) 有没有 RTOS：决定队列与临界区怎么实现
   #define CFG_TUSB_OS           OPT_OS_NONE

   // 3) 端口角色与速度：低 8 位角色，高 8 位速度
   #define CFG_TUSB_RHPORT0_MODE (OPT_MODE_DEVICE | OPT_MODE_FULL_SPEED)

   // 4) 要哪些类驱动（不写即为 0）
   #define CFG_TUD_CDC           1
   #define CFG_TUD_CDC_RX_BUFSIZE 256
   #define CFG_TUD_CDC_TX_BUFSIZE 256

.. list-table:: 最常改的配置项
   :header-rows: 1
   :widths: 38 20 42

   * - 宏
     - 默认值
     - 作用
   * - ``CFG_TUSB_MCU``
     - 无（必填）
     - 选端口驱动，取值见 ``tusb_option.h`` 的 ``OPT_MCU_*``
   * - ``CFG_TUSB_OS``
     - ``OPT_OS_NONE``
     - 选 OSAL 实现：NONE、FREERTOS、RTTHREAD、ZEPHYR、THREADX、PICO 等
   * - ``CFG_TUSB_RHPORTx_MODE``
     - 无
     - 端口角色与最高速度；由它派生出 ``CFG_TUD_ENABLED`` / ``CFG_TUH_ENABLED``
   * - ``CFG_TUD_ENDPOINT0_SIZE``
     - 64
     - EP0 包长；设备描述符里的 ``bMaxPacketSize0`` 必须与它一致
   * - ``CFG_TUD_INTERFACE_MAX``
     - 16
     - 设备侧接口映射表大小，复合设备的接口总数不能超过它
   * - ``CFG_TUH_DEVICE_MAX``
     - 1
     - 主机侧可同时管理的设备数（不含 hub 自身）
   * - ``CFG_TUH_HUB``
     - 0
     - 允许挂几个 hub；每个 hub 会额外占用一个设备槽位
   * - ``CFG_TUD_TASK_QUEUE_SZ``
     - 16
     - 设备事件队列深度，事件产生速度超过处理速度时会丢事件
   * - ``CFG_TUSB_DEBUG``
     - 0
     - 日志级别，0 关闭；大于 0 时 ``TU_LOG*`` 才会展开

派生关系值得单独说明：``CFG_TUD_ENABLED`` 并不是让用户手写的，而是 ``tusb_option.h`` 从 ``CFG_TUSB_RHPORTx_MODE`` 的角色位里推出来的。这样「端口 0 做设备、端口 1 做主机」这种双角色板卡只写两行宏就够了，设备栈与主机栈各自独立裁剪。

生命周期
--------

初始化、跑任务、反初始化，三步构成固定骨架。裸机与 RTOS 的区别只在「任务在哪跑」。

.. code-block:: c
   :caption: 裸机主循环

   int main(void) {
     board_init();
     tusb_init(0, TUSB_ROLE_DEVICE);       // 或 tusb_init()，角色由宏决定

     while (1) {
       app_poll();                          // 业务代码，不能长时间阻塞
       if (tud_task()) {                    // 处理 USB 事件，true 表示该退出
         break;
       }
     }
     tusb_deinit(0);                        // 与 tud_task 同一上下文
   }

.. code-block:: c
   :caption: RTOS 任务

   static void usb_task(void *arg) {
     tusb_init(0, TUSB_ROLE_DEVICE);
     while (1) {
       tud_task();                          // 内部阻塞在事件队列上，不占 CPU
     }
   }

``tud_task()`` 等价于 ``tud_task_ext(UINT32_MAX, false)``：一直等到有事件为止。裸机上没有队列阻塞能力，``tud_task_ext()`` 会先检查队列是否为空再决定要不要进入临界区，因此主循环里反复调用也不会带来明显开销。三个返回值语义必须记住：

* ``false``：正常处理完一轮事件，继续调用；
* ``true``：栈未初始化，或已收到 ``tud_task_stop()``，应当跳出循环再 ``tusb_deinit()``；
* 单次调用处理的事件数受 ``CFG_TUD_TASK_EVENTS_PER_RUN`` 限制（默认不限），这是给「事件风暴」留的保险。

事件驱动模型
------------

USB 是异步总线：主机随时可能发 SETUP、随时可能复位、随时可能拔线。TinyUSB 用一条统一的事件队列把这些都变成「任务里按顺序处理的消息」。

.. code-block:: none
   :caption: 一次控制传输的事件流（设备侧）

   USB 中断
     └─ dcd_int_handler()          读控制器标志
          └─ dcd_event_handler()   更新 connected/suspended 等标志
               └─ osal_queue_send(_usbd_q, event)
                    ┊（中断与任务的分界）
                    └─ tud_task_ext()  出队
                         └─ usbd_process_event()
                              ├─ SETUP      -> process_setup_received()
                              ├─ XFER_COMPLETE -> 类驱动 xfer_cb / EP0 状态机
                              └─ BUS_RESET  -> 关端点、复位所有类驱动

这样做有三个直接好处：中断服务程序只有几十条指令；协议解析可以安全地调用可能阻塞的 OSAL 接口；事件天然串行，不需要为「同时来两个 SETUP」加锁。代价是队列深度必须够——默认 16 条，主机在枚举期间可能连续产生复位、SETUP、传输完成三类事件，正常情况不会溢出。

内存模型
--------

整套代码没有 ``malloc``。所有缓冲都在编译期确定，分为三类：

#. **类驱动缓冲**：如 ``CFG_TUD_CDC_RX_BUFSIZE`` 指定的 FIFO，位于类驱动自己的静态结构体里；
#. **端点缓冲**：由 ``TUD_EPBUF_DEF`` / ``TUH_EPBUF_DEF`` 声明，除了对齐之外还要考虑数据缓存（DCache）行大小，DMA 控制器要求缓冲不与其他变量共享 cache line；
#. **控制传输缓冲**：设备侧 ``CFG_TUD_ENDPOINT0_BUFSIZE`` （默认等于 EP0 包长），主机侧 ``CFG_TUH_ENUMERATION_BUFSIZE``。

几个静态断言会把「配置写错」提前到编译期，例如 ``CFG_TUD_ENDPOINT0_BUFSIZE`` 必须是 EP0 包长的整数倍、``CFG_TUH_ENUMERATION_BUFSIZE`` 在整包接收的控制器上必须是 64 的倍数。看到 ``TU_VERIFY_STATIC`` 报错时，按提示改对应宏即可。

端点与流
--------

USB 端点只能按「包」收发，应用却习惯按「字节流」读写。两者之间的桥就是 ``tu_edpt_stream_t``：

.. code-block:: c

   typedef struct {
     uint8_t  hwid;      // 设备侧: rhport；主机侧: 设备地址
     bool     is_host;   // 同一份代码服务两侧
     uint8_t  ep_addr;   // 端点地址，bit7 为方向
     uint16_t mps;       // 端点包长，必须是 2 的幂
     uint16_t xfer_len;  // 单次提交的最大字节数
     uint16_t tx_pending;// 被控制器拒绝、等待重发的字节数
     uint8_t *ep_buf;    // NULL 表示零拷贝模式，直接从 FIFO 搬到硬件
     tu_fifo_t ff;       // 环形缓冲
     OSAL_MUTEX_DEF(ff_mutexdef);
   } tu_edpt_stream_t;

写方向：应用 ``tu_edpt_stream_write()`` 把数据放进 FIFO，攒够一个包长就尝试提交；控制器忙则保留在 FIFO 里等下一次。读方向：只有 FIFO 剩余空间足够一个整包时才预备接收，收到后由完成回调把数据搬进 FIFO。

包长必须是 2 的幂这一条不是洁癖：整包计数靠位掩码 ``len & ~(mps - 1)`` 实现，非 2 的幂会让边界算错。因此 ``tu_edpt_validate()`` 会对 bulk 端点严格校验，只对少数不合规设备（例如某些 MIDI 设备的 4 字节 bulk）放行并打警告。
