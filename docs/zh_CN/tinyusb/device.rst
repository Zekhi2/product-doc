.. _sec-device:

设备栈
======

设备栈要解决的问题只有一个：**让主机认为这是一个合规的 USB 设备**。主机通过一系列标准请求完成枚举，枚举成功后由类驱动接管各自接口上的数据。整个 ``device/usbd.c`` 就是围绕这条主线组织的状态机。

设备状态
--------

设备栈把所有运行状态放在一个静态结构体 ``_usbd_dev`` 里，其中四个标志位决定了「能不能收发包」：

.. list-table:: 设备状态字段
   :header-rows: 1
   :widths: 26 74

   * - 字段
     - 含义
   * - ``connected``
     - 收到主机发来的第一个 SETUP 包后置位。它表示「总线上有人跟我说话」，此时还没分配地址
   * - ``addressed``
     - 处理完 SET_ADDRESS 后置位。注意有些控制器要等状态阶段结束才真正切换地址，所以它只是软件记录
   * - ``cfg_num``
     - 当前配置号，0 表示未配置。``tud_mounted()`` 就是判断它是否非 0
   * - ``suspended``
     - 总线挂起。``tud_ready()`` 要求「已配置且未挂起」，类驱动发数据前通常先判断它
   * - ``remote_wakeup_en``
     - 主机是否允许远端唤醒，由 SET_FEATURE 打开、CLEAR_FEATURE 关闭
   * - ``sof_consumer``
     - SOF 中断的消费者位图，应用与类驱动各占一位，避免互相关掉对方要用的中断

这些字段的更新点分布得很散：一部分在中断里（``dcd_event_handler()`` 直接改 ``connected``/``suspended``），一部分在任务里（SET_CONFIGURATION 改 ``cfg_num``）。之所以敢这么做，是因为每位只有一个写者，且都是「置位/清位」这类原子操作。

事件模型
--------

控制器驱动把硬件事件翻译成 ``dcd_event_t`` 后交给栈，栈在任务里逐个处理。事件种类不多，但处理逻辑差别很大：

.. list-table:: DCD 事件与栈内处理
   :header-rows: 1
   :widths: 30 70

   * - 事件
     - 处理
   * - ``BUS_RESET_START`` / ``END``
     - 调用 ``usbd_reset()``：复位所有类驱动、清空配置、把接口/端点映射表填成无效值
   * - ``UNPLUGGED``
     - 先复位再回调 ``tud_umount_cb()``。同时把 SETUP 序号加一，让队列里残留的 SETUP 全部作废
   * - ``SETUP_RECEIVED``
     - 只处理序号最新的那个；先 ``dcd_edpt0_setup_begin()`` 占住 EP0，再进请求解析
   * - ``XFER_COMPLETE``
     - 端点 0 走控制传输状态机，其它端点交给 ``ep2drv`` 查到的类驱动
   * - ``SUSPEND`` / ``RESUME``
     - 只在 ``connected`` 为真时处理，否则忽略——插拔瞬间 D+/D- 抖动会误触发挂起
   * - ``SOF``
     - 在 ISR 里直接分发给需要它的类驱动，并按需给任务投递一份
   * - ``FUNC_CALL``
     - 内部事件：把一段函数推迟到任务上下文执行，``usbd_defer_func()`` 用它

SETUP 的「只处理最新一个」值得单独说明。主机发出 SETUP 后必须等到响应才会继续，如果队列里积压了两个 SETUP（例如前一个处理太慢），处理旧的那个只会让控制传输错位。因此每个 SETUP 事件带一个递增序号，任务只执行序号等于最新值的那个。

控制传输
--------

一次控制传输分三段：SETUP（8 字节，总是主机发起）、DATA（可选，方向由 ``bmRequestType.bit7`` 决定）、STATUS（方向与 DATA 相反，无数据阶段时固定为 IN）。栈把这三段拆成三个函数，由完成回调串起来：

.. code-block:: none
   :caption: 控制传输的推进方式

   process_setup_received()      解析请求，决定谁来回
     └─ tud_control_xfer()       发起数据阶段（或直接状态阶段）
          └─ data_stage_xact()    每次最多一个 EP0 缓冲
               └─ usbd_control_xfer_cb()   完成中断里累计字节
                    ├─ 未传完 -> data_stage_xact()  继续
                    └─ 传完   -> status_stage_xact() 状态阶段
                         └─ usbd_control_xfer_cb()  状态完成 -> complete_cb

几个容易踩坑的细节：

* **状态阶段方向**：``wLength == 0`` 时方向位被忽略，状态阶段一律是 IN；否则与数据阶段相反。这个规则写在 ``status_stage_ep()`` 里，只有三行，但它是 USB 2.0 §9.3.1 的硬性要求。
* **EP0 缓冲是栈的，不是调用者的**：IN 方向先把数据拷进 ``_ctrl_epbuf``，OUT 方向先收到那里再拷回调用者缓冲区。这样调用者的缓冲区不需要满足 DMA 对齐要求，代价是多一次内存拷贝。
* **缓冲区尺寸必须是整包**：``CFG_TUD_ENDPOINT0_BUFSIZE`` 必须能被 ``CFG_TUD_ENDPOINT0_SIZE`` 整除，否则某些控制器会写越界。
* **类驱动可以「反悔」**：在 DATA 阶段的回调里返回 ``false``，栈会把 EP0 双向 stall，等价于告诉主机「这个请求我拒绝」。

标准请求的处理
--------------

设备接收者（recipient = device）的标准请求由 ``process_std_device_request()`` 处理，下表列出实际支持的分支。所有请求名在源码中都带 ``TUSB_REQ_`` 前缀。

.. list-table:: 设备接收者的标准请求
   :header-rows: 1
   :widths: 34 66

   * - 请求
     - 处理要点
   * - ``SET_ADDRESS``
     - 完全交给 ``dcd_set_address()``：状态阶段可能在改地址前、改地址后，甚至由硬件自动完成
   * - ``GET_CONFIGURATION``
     - 回一个字节的 ``cfg_num``
   * - ``SET_CONFIGURATION``
     - 枚举的终点，细节见下一节
   * - ``GET_DESCRIPTOR``
     - 按描述符类型分派到应用的 ``tud_descriptor_*_cb()``
   * - ``GET_STATUS``
     - 回两字节设备状态：bit0 自供电、bit1 远端唤醒使能
   * - ``SET_FEATURE``
     - 只认 ``REMOTE_WAKEUP``；若开启 ``CFG_TUD_TEST_MODE`` 还支持 TEST_MODE
   * - ``CLEAR_FEATURE``
     - 只认 ``REMOTE_WAKEUP``，其余一律 stall

接口接收者（recipient = interface）的请求一律先转给该接口的类驱动，包括标准请求 ``GET_INTERFACE`` / ``SET_INTERFACE``。如果类驱动不处理，栈会兜底：``GET_INTERFACE`` 回 0，``SET_INTERFACE`` 只在 alt=0 时回状态阶段，``GET_STATUS`` 回两个保留字节。这样即使类驱动没实现可选请求，设备也不会在枚举时被主机判为不合规。

端点接收者（recipient = endpoint）的请求主要是 ``ENDPOINT_HALT`` 的置位与清除，对应 ``usbd_edpt_stall()`` 与 ``usbd_edpt_clear_stall()``。清零之后栈还会再通知一次类驱动，因为有些类（如 USBTMC）需要在清 halt 时重置自己的缓冲。

配置与描述符
------------

``SET_CONFIGURATION`` 是整份代码里最复杂的一段流程，因为它要完成「拆旧、装新、通知应用」三件事：

.. code-block:: none
   :caption: SET_CONFIGURATION 的处理顺序

   若已有配置且 cfg_num 改变：
       关 SOF 中断 -> 关闭所有端点 -> configuration_reset()
       （复位所有类驱动、清 itf2drv/ep2drv 映射）
   cfg_num = 0：
       回调 tud_umount_cb()
   cfg_num != 0：
       process_set_config(cfg_num)  按描述符逐个 open 类驱动
       失败则 cfg_num 回 0 并断言
       成功则回调 tud_mount_cb()
   最后回状态阶段

``process_set_config()`` 的解析策略是「按接口找驱动」：从配置描述符之后开始遍历，遇到 Interface Association 就跳过（它只是把多个接口打包给操作系统看），遇到 Interface 就依次询问每个类驱动的 ``open()``。驱动若返回自己消耗的字节数，栈就把这段区间内的所有接口号与端点号登记到 ``ep2drv``/``itf2drv``，然后直接跳到下一个接口。

这种设计让复合设备天然成立：一个配置里有 CDC、MSC、HID 三段接口，就分别由三个驱动的 ``open()`` 各吃掉一段，谁也不用知道别人的存在。

描述符本身由应用提供。设备描述符、配置描述符、字符串描述符分别对应 ``tud_descriptor_device_cb()``、``tud_descriptor_configuration_cb()``、``tud_descriptor_string_cb()``；BOS 与 Device Qualifier 是弱符号默认返回 ``NULL``，不支持时主机自然不会读到。

``process_get_descriptor()`` 里有一段特例值得记住：EP0 包长小于 18 字节时（8 或 16），第一次读设备描述符只能回一个包。栈会临时把 ``wLength`` 改成包长，避免后续自动补 ZLP 让主机多读一包。这是枚举兼容性里最常见的一处补丁。

类驱动接口
----------

设备侧类驱动是一张 ``usbd_class_driver_t`` 函数表，栈在固定时机回调它：

.. list-table:: 设备类驱动的回调时机
   :header-rows: 1
   :widths: 30 70

   * - 回调
     - 何时被调用
   * - ``init`` / ``deinit``
     - ``tud_init()`` / ``tud_deinit()`` 时各一次，做静态资源初始化与释放
   * - ``reset``
     - 每次总线复位后调用，驱动应回到「未配置」状态并清空 FIFO
   * - ``open``
     - 解析到本类接口时调用，参数是本接口描述符与剩余长度，返回消耗的字节数
   * - ``control_xfer_cb``
     - 本接口上的类请求；SETUP/DATA/ACK 三阶段都会进来，用 ``stage`` 区分
   * - ``xfer_cb``
     - 非 EP0 端点传输完成，参数含端点地址、结果与字节数
   * - ``xfer_isr``
     - 可选，在中断里先跑一遍；返回 ``false`` 表示交给任务里的 ``xfer_cb``
   * - ``sof``
     - 可选，每个 SOF 一次，仅等时类（如音频）需要

驱动顺序上，应用自定义的驱动排在前面（``usbd_app_driver_get_cb()`` 提供），因此可以用同样的序号覆盖内置实现。

端点管理
--------

设备侧每个端点每个方向有四个状态位，全部操作都在这一个字节上做位运算：

.. list-table:: 端点状态位
   :header-rows: 1
   :widths: 40 60

   * - 位
     - 含义
   * - ``TU_EDPT_STATE_BUSY``
     - 已提交传输，尚未收到完成事件
   * - ``TU_EDPT_STATE_CLAIMED``
     - 被某个任务独占，其他任务 claim 会失败
   * - ``TU_EDPT_STATE_STALLED``
     - 已 stall，主机看到的是 STALL 握手
   * - ``TU_EDPT_STATE_RX_PENDING``
     - OUT 传输已完成，但缓冲区里的数据还没被类驱动取走

``RX_PENDING`` 是最容易被忽略的一位。如果没有它，OUT 完成事件刚发出、类驱动还没处理，另一个任务就能 claim 端点并重新武装，新收到的数据会直接覆盖尚未读取的旧数据。加上这一位之后，claim 会一直失败，直到类驱动调用 ``usbd_edpt_rx_consume()``。

一个完整的发送流程是：``usbd_edpt_claim()`` 抢端点 → ``usbd_edpt_xfer()`` 提交（内部置 BUSY）→ 完成事件里栈清 BUSY 并回调 ``xfer_cb`` → 回调里继续发下一包或停止。若最终没发，必须 ``usbd_edpt_release()`` 归还，否则端点会一直停在 CLAIMED。

挂起、恢复与远端唤醒
--------------------

总线空闲 3ms 后主机发出 SUSPEND，设备必须在 7ms 内把平均电流降到 2.5mA 以下，这部分只能由应用在 ``tud_suspend_cb()`` 里完成（关外设、降频）。若主机在 SET_FEATURE 里打开了远端唤醒，设备可以在需要时调用 ``tud_remote_wakeup()`` 主动唤醒总线。

有一个实现细节：部分 MCU 执行远端唤醒后无法检测唤醒何时结束，栈于是把「收到 SOF」当作总线恢复正常的标志，在 ``sof_event_handler()`` 里清除 ``suspended`` 并补发一个 RESUME 事件。这样上层看到的事件序列始终是完整的。
