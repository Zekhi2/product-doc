.. _sec-host:

主机栈
======

主机栈比设备栈多三件事：要自己发起枚举、要排队使用唯一的总线、要管理一棵可能挂在 hub 后面的设备树。``host/usbh.c`` 的代码量几乎是设备栈的一倍半，多出来的部分主要就是这三件事。

与设备栈的差异
--------------

.. list-table:: 两侧的对照
   :header-rows: 1
   :widths: 26 37 37

   * - 维度
     - 设备栈
     - 主机栈
   * - 谁发起
     - 主机发请求，设备被动响应
     - 设备只能上报插拔，其余全靠主机主动发
   * - 身份标识
     - 只有一条总线，无需地址
     - 用 1~127 的地址区分设备，地址由主机分配
   * - 传输单位
     - 端点 + 方向
     - 地址 + 端点 + 方向
   * - 状态机重心
     - 响应 SETUP、管理 EP0 三段式
     - 枚举流程、控制传输排队、设备树增删
   * - 资源上限
     - 接口数与端点数由 ``CFG_TUD_*`` 定
     - 设备数由 ``CFG_TUH_DEVICE_MAX`` 与 ``CFG_TUH_HUB`` 定

事件与任务
----------

主机侧的事件来自 HCD：设备插入、设备拔出、传输完成。处理方式与设备侧一样——中断里只更新状态并入队，协议逻辑在 ``tuh_task()`` 里跑。

.. code-block:: none
   :caption: 主机侧的事件通路

   hcd_int_handler()
     └─ hcd_event_handler()        更新设备状态位
          ├─ 主事件队列 _usbh_q     常规事件
          └─ 挂接队列 _usbh_daq     attach 事件（仅 CFG_TUH_HUB 时存在）
               └─ tuh_task_ext()  -> usbh_process_event()
                    ├─ DEVICE_ATTACH -> enum_new_device()
                    ├─ XFER_COMPLETE -> 控制传输回调 / 类驱动
                    └─ DEVICE_REMOVE -> remove_device_tree()

为什么 attach 要单独一条队列？因为主机同一时刻只能枚举一个设备。如果新设备插入时前一个还在枚举，直接处理会打乱状态机；放进挂接队列里等当前枚举结束后再取，既不会丢事件，也不会互相干扰。

控制传输的串行化
----------------

多数控制器只有一套 SETUP 通道，因此 TinyUSB 规定：**同一时刻总线上只能有一个控制传输**。所有请求先进 ``_usbh_pending_ctrl_q`` 排队，队首的请求被放上总线，完成后才放下一个。

.. list-table:: 控制传输的几个关键约束
   :header-rows: 1
   :widths: 40 60

   * - 机制
     - 说明
   * - 待处理队列
     - 深度由 ``CFG_TUH_CONTROL_PENDING_QUEUE_SZ`` 决定，默认 4（有 hub）或 2
   * - 超时保护
     - ``CFG_TUH_CONTROL_TIMEOUT_MS`` 到期后传输被判为 TIMEOUT，避免设备无响应占死总线
   * - 同步调用
     - ``complete_cb`` 为 ``NULL`` 时阻塞等待，``user_data`` 必须指向一个 ``xfer_result_t``
   * - 设备移除
     - 队列里属于被移除设备的请求全部作废，并以 FAILED 回调通知调用者
   * - 返回值
     - ``tuh_control_xfer()`` 返回 ``false`` 只表示「没提交成功」，与传输结果无关

同步形态的实现很轻：内部把一个栈上的 ``xfer_result_t`` 地址塞进 ``user_data``，提交后原地等待回调把它写掉。因此同步 API 只能在任务上下文使用，不能在中断里调用。

枚举状态机
----------

枚举是主机栈的核心。整份流程由 ``process_enumeration()`` 一个函数驱动，靠 ``user_data`` 里的状态号决定下一步；需要等待硬件时序时，用 ``usbh_defer_func_ms_async()`` 排一个延时回调再回到同一个函数。

.. list-table:: 枚举的主要步骤
   :header-rows: 1
   :widths: 40 60

   * - 状态
     - 动作
   * - 去抖等待
     - 插入后等 150ms，让触点电平稳定
   * - 端口复位
     - 拉复位 60ms 再释放，随后读回端口速度
   * - ``ENUM_SET_ADDR``
     - 读设备描述符前 8 字节，只为拿到 ``bMaxPacketSize0``
   * - ``ENUM_GET_DEVICE_DESC``
     - 分配新地址并 SET_ADDRESS，等 10ms 后读完整 18 字节设备描述符
   * - 字符串读取
     - 依次取语言 ID、厂商、产品、序列号，失败可跳过，不影响枚举
   * - ``ENUM_GET_9BYTE_CONFIG_DESC``
     - 先读 9 字节拿到 ``wTotalLength``，再按这个长度读整棵配置树
   * - ``ENUM_SET_CONFIG``
     - 发 SET_CONFIGURATION，设备正式进入配置态
   * - ``ENUM_CONFIG_DRIVER``
     - 逐个类驱动 ``set_config()``，全部完成后回调 ``tuh_mount_cb()``

几个数值不是随手写的，都对应规范或「Linux 也这么干」的工程经验：去抖 150ms、根端口复位 60ms、hub 端口复位 20ms、复位后恢复 50ms、SET_ADDRESS 后恢复 10ms、单条请求失败重试间隔 100ms。改小可能让某些慢设备枚举失败，改大只是多花时间。

失败处理分两层：单条请求失败先重发（最多 3 次），仍失败则整轮重来（最多 ``CFG_TUH_ENUM_ATTEMPT_MAX`` 次）。根端口还有额外一层 ``USBH_ENUM_ROOT_RETRY_MAX`` （3 次）的重复位逻辑，用于对付上电瞬间状态不干净的设备。

值得一提的是 ``SET_CONFIGURATION`` 被 stall 的处理：说明设备拒绝了这个配置，此时它的端点都不存在，任何类驱动都会失败。栈不会带着半个设备继续跑，而是整轮重新枚举。

地址分配与设备树
----------------

设备地址空间被切成两段：普通设备用 1 到 ``CFG_TUH_DEVICE_MAX`` ，hub 从 ``CFG_TUH_DEVICE_MAX + 1`` 开始。因此 `地址大于 DEVICE_MAX 即为 hub` 是一个 O(1) 判断，不必额外维护类型表。

.. code-block:: c
   :caption: 地址分配（enum_get_new_address）

   start = is_hub ? CFG_TUH_DEVICE_MAX : 0;
   end   = start + (is_hub ? CFG_TUH_HUB : CFG_TUH_DEVICE_MAX);
   for (idx = start; idx < end; idx++) {
     if (!_usbh_devices[idx].connected) return idx + 1;   // 地址 = 下标 + 1
   }
   return 0;   // 没有空位

移除设备时必须 **由叶子向根** 拆：先递归拆掉挂在该端口下的所有子设备，再关自己的端点、释放地址、回调 ``tuh_umount_cb()``。顺序反了会留下指向已释放端点的回调，那类崩溃很难查。

hub 支持
--------

``CFG_TUH_HUB`` 打开后，``hub.c`` 作为第 8 个类驱动接入。它做三件事：读 hub 描述符拿到端口数、给每个端口开一条中断 IN 端点收状态变化、在端口有变化时通知 usbh 去枚举或移除。

hub 本身也是一个设备，要走完整的枚举流程；区别只在于它的设备描述符里 ``bDeviceClass = 9``，因此 ``enum_get_new_address(true)`` 会从 hub 地址段分配地址。

数据传输
--------

非控制传输的入口是 ``tuh_edpt_xfer()``，同样是同步/异步双形态。使用前必须先 ``tuh_edpt_open()`` 打开端点，这一步会做包长校验并按需修正全速 bulk 的包长。

有一个与控制器相关的坑：部分控制器（dwc2 DMA、SAMD）在做 IN 传输时 **无论请求多少都会写满一个包**。因此接收缓冲必须按整包准备，控制传输要用 ``TUH_CTRL_BUFSIZE(wLength)`` 计算实际需要的缓冲大小（wLength 向上取整到 64），否则设备多发一点就会踩坏相邻内存。

.. code-block:: c
   :caption: 一次异步批量传输

   static void on_xfer(tuh_xfer_t *xfer) {
     if (xfer->result == XFER_RESULT_SUCCESS) {
       // 只应使用 daddr / ep_addr / actual_len / user_data
       // buffer 与 buflen 在回调时可能已不可用
     }
   }

   tuh_xfer_t xfer = {
     .daddr       = dev_addr,
     .ep_addr     = 0x81,
     .buffer      = buf,
     .buflen      = sizeof(buf),
     .complete_cb = on_xfer,
     .user_data   = (uintptr_t) my_ctx,
   };
   tuh_edpt_xfer(&xfer);

回调里能安全依赖的字段只有 ``daddr``、``ep_addr``、``result``、``actual_len`` 与 ``user_data``。``buffer`` 与 ``buflen`` 为了省 SRAM 并不保存，控制传输除外——它的 SETUP 指针始终有效。
