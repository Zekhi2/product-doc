.. _sec-class:

类驱动模型
==========

USB 规范把「设备能干什么」划分成类（Class）：CDC 是串口，MSC 是存储，HID 是键鼠。TinyUSB 的每个类驱动都是 **一张函数表 + 一份静态状态**，栈在固定时机回调它，驱动在回调里完成协议细节。理解这张表，就理解了整个框架的扩展方式。

两类驱动
--------

设备侧与主机侧的驱动表结构相似但语义不同，因为它们面对的问题不一样。

.. list-table:: 设备类驱动与主机类驱动
   :header-rows: 1
   :widths: 18 34 48

   * - 维度
     - ``usbd_class_driver_t``
     - ``usbh_class_driver_t``
   * - 发现方式
     - 栈解析配置描述符，逐个询问 ``open()``
     - 同左，但多了 ``close()`` 用于设备移除
   * - 配置动作
     - 无需额外动作，``open()`` 打开端点即生效
     - 必须在自己发 ``SET_CONFIGURATION`` 后回报完成
   * - 完成信号
     - 返回消耗的字节数即表示接管成功
     - 必须调用 ``usbh_driver_set_config_complete()``
   * - 数据方向
     - 设备被动收发，主机来取
     - 主机主动发起，需要设备地址
   * - 生命周期
     - init → reset → open → 传输 → 总线复位
     - init → open → set_config → 传输 → close

主机侧那张表里最容易出错的是 ``set_config()``：它的返回值被忽略，成功与失败都只能通过 ``usbh_driver_set_config_complete()`` 报告。忘了调用，设备就会永远停在「已配置未挂载」，而且后续设备也无法枚举——因为主机一次只能枚举一个设备。函数名里的 `complete` 不是「配置已完成」的意思，而是「本次配置动作我处理完了」。

描述符模板
----------

每个类需要一串固定格式的描述符。手写很容易漏字段、算错 ``bLength``，所以头文件里提供了 ``TUD_*_DESCRIPTOR`` 宏，把整串描述符写成逗号分隔的字节序列。

.. code-block:: c
   :caption: 用模板拼一个 CDC 配置描述符

   static const uint8_t desc_config[] = {
     TUD_CONFIG_DESCRIPTOR(1, 2, 0, TUD_CDC_DESC_LEN + TUD_CONFIG_DESC_LEN, 0, 100),
     TUD_CDC_DESCRIPTOR(0, 4, 0x81, 8, 0x02, 0x82, 64),
   };

宏的展开结果是一串整数，因此它只能出现在数组初始化位置，不能当表达式使用。两个附带好处：长度常量（如 ``TUD_CDC_DESC_LEN``）与宏本身来自同一处，改一个不会忘另一个；多字节字段通过 ``U16_TO_U8S_LE()`` 展开成小端字节，不必关心主机字节序。

.. list-table:: 常用描述符模板
   :header-rows: 1
   :widths: 40 16 44

   * - 宏
     - 长度
     - 说明
   * - ``TUD_CONFIG_DESCRIPTOR``
     - 9
     - 配置描述符，自动置 bmAttributes 的保留位并折算电流
   * - ``TUD_CDC_DESCRIPTOR``
     - 66
     - 双接口 + 通知端点，含 IAD
   * - ``TUD_MSC_DESCRIPTOR``
     - 23
     - 单接口 + 两个 bulk 端点
   * - ``TUD_HID_DESCRIPTOR``
     - 25
     - 单接口 + 一个中断 IN 端点
   * - ``TUD_HID_INOUT_DESCRIPTOR``
     - 32
     - 带 OUT 端点，用于自定义双向 HID
   * - ``TUD_MIDI_DESCRIPTOR``
     - 88
     - 基于 Audio 1.0 的双接口结构

表中「长度」为字节数。对应的宏名是把 ``_DESCRIPTOR`` 换成 ``_DESC_LEN`` ，例如 ``TUD_CDC_DESC_LEN`` ，拼配置描述符时用它计算 ``wTotalLength``。

以 CDC 为例走一遍
-----------------

``class/cdc/cdc_device.c`` 是最适合当模板的类驱动，因为它同时具备控制请求与双向数据。它只做四件事：

.. code-block:: c
   :caption: CDC 类驱动的骨架（省略错误处理）

   // 1) 每个实例的状态：接口号、端点号、线路编码、两条字节流
   static cdcd_interface_t _cdcd_itf[CFG_TUD_CDC];

   // 2) 初始化：绑定 FIFO 与端点缓冲，此时端点还没打开
   void cdcd_init(void) {
     for (uint8_t i = 0; i < CFG_TUD_CDC; i++) {
       tu_edpt_stream_init(&p_itf->tx_stream, false, true, false,
                           p_itf->tx_ff_buf, sizeof(p_itf->tx_ff_buf), NULL);
     }
   }

   // 3) 接管接口：校验类代码，打开三个端点，返回消耗的字节数
   uint16_t cdcd_open(uint8_t rhport, const tusb_desc_interface_t *itf_desc, uint16_t max_len) {
     if (itf_desc->bInterfaceClass != TUSB_CLASS_CDC) return 0;
     // 顺序打开通知端点(中断 IN)、数据端点(bulk OUT/IN)
     return TUD_CDC_DESC_LEN;
   }

   // 4) 控制请求：SET_LINE_CODING / GET_LINE_CODING / SET_CONTROL_LINE_STATE
   bool cdcd_control_xfer_cb(uint8_t rhport, uint8_t stage,
                             const tusb_control_request_t *request) {
     if (stage != CONTROL_STAGE_SETUP) return true;   // 数据阶段无需处理
     switch (request->bRequest) {
       case CDC_REQUEST_SET_LINE_CODING:
         return tud_control_xfer(rhport, request, &p_itf->line_coding, 7);
       default:
         return false;                                 // 交给栈 stall
     }
   }

数据路径落在 ``cdcd_xfer_cb()``：OUT 完成时把端点缓冲里的字节推进 RX FIFO 并立刻重新武装；IN 完成时从 TX FIFO 继续取下一包；如果上次刚好发满整包，还要补一个零长包告诉主机「这批数据结束了」。应用侧看到的就是 ``tud_cdc_n_available()`` 与 ``tud_cdc_n_read()`` 这类简单接口。

.. list-table:: 手册覆盖的类驱动
   :header-rows: 1
   :widths: 14 28 26 32

   * - 目录
     - 设备宏
     - 主机宏
     - 用途
   * - ``cdc``
     - ``CFG_TUD_CDC``
     - ``CFG_TUH_CDC``
     - 虚拟串口、ECM/RNDIS/NCM 网卡
   * - ``msc``
     - ``CFG_TUD_MSC``
     - ``CFG_TUH_MSC``
     - U 盘、SD 读卡器
   * - ``hid``
     - ``CFG_TUD_HID``
     - ``CFG_TUH_HID``
     - 键鼠、自定义报告
   * - ``audio``
     - ``CFG_TUD_AUDIO``
     - ``CFG_TUH_AUDIO``
     - UAC1/UAC2 声卡
   * - ``midi``
     - ``CFG_TUD_MIDI``
     - ``CFG_TUH_MIDI``
     - MIDI 1.0，另有 MIDI 2.0 变体
   * - ``video``
     - ``CFG_TUD_VIDEO``
     - —
     - UVC 摄像头
   * - ``dfu``
     - ``CFG_TUD_DFU``
     - —
     - 固件升级，另有 runtime 变体
   * - ``net``
     - ``CFG_TUD_ECM_RNDIS``
     - —
     - CDC-ECM / RNDIS / NCM
   * - ``vendor``
     - ``CFG_TUD_VENDOR``
     - —
     - 自定义厂商协议

自己写一个类驱动
----------------

设备侧最小实现只有五步：

#. 定义实例结构体，把接口号、端点号、FIFO 缓冲与 ``tu_edpt_stream_t`` 放进去；
#. 写 ``init()``：调用 ``tu_edpt_stream_init()`` 绑定缓冲；
#. 写 ``open()``：先校验 ``bInterfaceClass``/``SubClass``/``Protocol``，再用 ``usbd_edpt_open()`` 开端点，最后返回自己消耗的描述符字节数；
#. 写 ``control_xfer_cb()``：只处理 ``CONTROL_STAGE_SETUP``，数据阶段直接返回 ``true``；
#. 写 ``xfer_cb()``：收包入 FIFO 并重新武装，发包时继续从 FIFO 取。

然后把这张表注册进去：要么改 ``_usbd_driver[]`` （需要改源码），要么实现 ``usbd_app_driver_get_cb()`` 返回自己的表（推荐，不动源码且可以覆盖内置实现）。主机侧多一步 ``set_config()``，且必须调用 ``usbh_driver_set_config_complete()``。

.. note::

   类驱动里不要做阻塞操作。``open()`` 与 ``xfer_cb()`` 都在栈的任务上下文里执行，一旦阻塞，整个 USB 栈都会停摆。需要等待硬件时，用 ``usbd_defer_func()`` 把后续动作排到下一轮任务里。
