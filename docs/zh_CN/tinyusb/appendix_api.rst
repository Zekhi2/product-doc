.. _sec-appendix-api:

附录 A　API 速查表
==================

本附录按功能分组列出常用接口，与 ``tusb.h``、``usbd.h``、``usbh.h`` 对应。完整签名与参数语义见正文各章，这里只做速查；签名中的省略号表示其余参数见正文。

生命周期与任务
--------------

.. list-table::
   :header-rows: 1
   :widths: 42 58

   * - 接口
     - 说明
   * - ``tusb_init(rhport, &init)``
     - 按端口与角色初始化，省略参数时用编译期配置
   * - ``tusb_int_handler(rhport, isr)``
     - USB 中断总入口，按端口角色分派给 DCD 或 HCD
   * - ``tusb_inited()``
     - 设备栈或主机栈任一已初始化即为真
   * - ``tusb_deinit(rhport)``
     - 反初始化该端口，清空端口角色
   * - ``tud_task()`` / ``tud_task_ext()``
     - 设备任务，处理事件队列；返回 ``true`` 表示应退出循环
   * - ``tuh_task()`` / ``tuh_task_ext()``
     - 主机任务，语义同上
   * - ``tud_task_event_ready()``
     - 队列里还有待处理事件
   * - ``tud_task_stop()``
     - 请求任务在处理完已排队事件后返回

设备栈
------

.. list-table::
   :header-rows: 1
   :widths: 56 44

   * - 接口
     - 说明
   * - ``tud_mounted()``
     - 已配置（``cfg_num`` 非 0）
   * - ``tud_connected()``
     - 已收到主机第一个 SETUP，未必已配置
   * - ``tud_suspended()``
     - 总线处于挂起状态
   * - ``tud_ready()``
     - ``mounted && !suspended``，发数据前的通用判据
   * - ``tud_speed_get()``
     - 当前总线速度
   * - ``tud_remote_wakeup()``
     - 在挂起且主机允许时发起远端唤醒
   * - ``tud_connect()`` / ``tud_disconnect()``
     - 软件控制 D+ 上拉，模拟插拔
   * - ``tud_control_xfer(...)``
     - 在 SETUP 回调里发起数据阶段与状态阶段
   * - ``tud_control_status(...)``
     - 只发状态阶段（无数据阶段）
   * - ``tud_sof_cb_enable(en)``
     - 打开或关闭 SOF 回调，建议在挂载回调里调用

主机栈
------

.. list-table::
   :header-rows: 1
   :widths: 56 44

   * - 接口
     - 说明
   * - ``tuh_mounted(daddr)``
     - 设备已枚举完成并挂载
   * - ``tuh_connected(daddr)``
     - 至少完成过一次成功传输
   * - ``tuh_vid_pid_get(daddr, ...)``
     - 取厂商号与产品号
   * - ``tuh_speed_get(daddr)``
     - 设备当前速度
   * - ``tuh_bus_info_get(daddr, ...)``
     - 取端口号、上级 hub 地址与端口号
   * - ``tuh_control_xfer(xfer)``
     - 提交控制传输，回调为空则阻塞
   * - ``tuh_edpt_xfer(xfer)``
     - 提交批量或中断传输
   * - ``tuh_edpt_open(daddr, ep)``
     - 打开非控制端点并校验包长
   * - ``tuh_edpt_close(daddr, ep)``
     - 关闭端点并中止在途传输
   * - ``tuh_address_set(...)``
     - SET_ADDRESS 控制请求
   * - ``tuh_configuration_set(...)``
     - SET_CONFIGURATION，0 表示取消配置
   * - ``tuh_interface_set(...)``
     - SET_INTERFACE，切换备用设置

描述符读取
----------

.. list-table::
   :header-rows: 1
   :widths: 56 44

   * - 接口
     - 说明
   * - ``tuh_descriptor_get(...)``
     - 按类型与索引读任意描述符
   * - ``tuh_descriptor_get_device(...)``
     - 读设备描述符
   * - ``tuh_descriptor_get_configuration(...)``
     - 读配置描述符（含整棵子树）
   * - ``tuh_descriptor_get_string(...)``
     - 读字符串描述符，需给语言 ID
   * - ``tuh_descriptor_get_hid_report(...)``
     - 读 HID 报告描述符
   * - ``tuh_descriptor_get_*_sync(...)``
     - 上述接口的阻塞版本，直接返回 ``xfer_result_t``

端点与字节流
------------

.. list-table::
   :header-rows: 1
   :widths: 56 44

   * - 接口
     - 说明
   * - ``tu_edpt_stream_init(...)``
     - 绑定 FIFO 缓冲与端点缓冲，按方向建互斥量
   * - ``tu_edpt_stream_open(...)``
     - 记录端点地址、包长与单次提交长度
   * - ``tu_edpt_stream_write(...)``
     - 写数据进 FIFO，凑够一包自动尝试发送
   * - ``tu_edpt_stream_write_xfer(...)``
     - 立即尝试把 FIFO 里的数据发出去
   * - ``tu_edpt_stream_write_available()``
     - FIFO 还能放多少字节
   * - ``tu_edpt_stream_read(...)``
     - 从 FIFO 取数据，并继续预备接收
   * - ``tu_edpt_stream_read_xfer(...)``
     - 在 FIFO 空间足够时提交一次接收
   * - ``tu_edpt_stream_read_available()``
     - FIFO 里已有多少字节可读
   * - ``tu_edpt_stream_write_zlp(...)``
     - 上次刚好发满整包时补一个零长包

配置宏
------

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - 宏
     - 说明
   * - ``CFG_TUSB_MCU``
     - 芯片型号，决定端口驱动
   * - ``CFG_TUSB_OS``
     - OSAL 实现，默认 ``OPT_OS_NONE``
   * - ``CFG_TUSB_RHPORTx_MODE``
     - 端口角色与速度，派生 ``CFG_TUD_ENABLED`` / ``CFG_TUH_ENABLED``
   * - ``CFG_TUSB_DEBUG``
     - 日志级别，0 关闭
   * - ``CFG_TUD_ENDPOINT0_SIZE``
     - EP0 包长，默认 64
   * - ``CFG_TUD_TASK_QUEUE_SZ``
     - 设备事件队列深度，默认 16
   * - ``CFG_TUD_INTERFACE_MAX``
     - 接口映射表大小，默认 16
   * - ``CFG_TUH_DEVICE_MAX``
     - 主机可管理设备数，默认 1
   * - ``CFG_TUH_HUB``
     - 允许的 hub 数量，默认 0
   * - ``CFG_TUH_CONTROL_TIMEOUT_MS``
     - 单次控制传输的超时时间，到期判为 TIMEOUT
   * - ``CFG_TUH_ENUMERATION_BUFSIZE``
     - 主机枚举缓冲大小，整包接收的控制器要求为 64 的倍数
