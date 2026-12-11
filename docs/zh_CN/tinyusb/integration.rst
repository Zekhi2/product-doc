.. _sec-integration:

移植与集成
==========

TinyUSB 的移植工作量取决于两件事：这颗芯片是否已有现成的端口驱动，以及工程使用什么构建系统。已有驱动的芯片，移植基本等于写一份 ``tusb_config.h`` 加一个中断向量。

一份可用的配置
--------------

配置文件的命名与位置没有硬性要求，惯例是放在工程根目录，通过编译选项 ``-I`` 引入。``src/tusb_option.h`` 会在最前面包含它（如果存在），因此所有 ``CFG_*`` 都在任何源码之前生效。

.. code-block:: c
   :caption: tusb_config.h 的最小可用版本（STM32F407 设备模式）

   #ifndef _TUSB_CONFIG_H_
   #define _TUSB_CONFIG_H_

   #ifdef __cplusplus
   extern "C" {
   #endif

   // ---- MCU 与 OS ----
   #define CFG_TUSB_MCU          OPT_MCU_STM32F4
   #define CFG_TUSB_OS           OPT_OS_NONE
   #define CFG_TUSB_DEBUG        0

   // ---- 端口角色：端口 0 做设备，全速 ----
   #define CFG_TUSB_RHPORT0_MODE (OPT_MODE_DEVICE | OPT_MODE_FULL_SPEED)

   // ---- 设备栈内存 ----
   #define CFG_TUD_ENDPOINT0_SIZE 64

   // ---- 启用的类驱动 ----
   #define CFG_TUD_CDC            1
   #define CFG_TUD_CDC_RX_BUFSIZE 256
   #define CFG_TUD_CDC_TX_BUFSIZE 256
   #define CFG_TUD_CDC_EP_BUFSIZE 64

   #ifdef __cplusplus
   }
   #endif

   #endif

三个必填项是 ``CFG_TUSB_MCU``、``CFG_TUSB_OS``、``CFG_TUSB_RHPORT0_MODE``。其余全部有默认值，不写就是关闭。想做双角色板卡就再加一行 ``CFG_TUSB_RHPORT1_MODE``，栈会自动把设备侧与主机侧分别裁剪出来。

选择端口驱动
------------

``src/portable/`` 按厂商分目录，厂商下再按控制器分。选错目录会出现「编译通过但枚举失败」这类最难查的问题，因此对照下表确认：

.. list-table:: 常见芯片与控制器
   :header-rows: 1
   :widths: 30 34 36

   * - 芯片系列
     - 控制器
     - 目录
   * - STM32F0/F1/F3/L0/L4
     - FSDEV（全速专用）
     - ``st/stm32_fsdev``
   * - STM32F4/F7/H7
     - DWC2（Synopsys）
     - ``synopsys/dwc2``
   * - ESP32-S2/S3/P4
     - DWC2
     - ``synopsys/dwc2``
   * - RP2040
     - USBCTRL
     - ``raspberrypi/rp2040``
   * - nRF52 / nRF53
     - USBD
     - ``nordic/nrf5x``
   * - SAMD21/SAMD51
     - SAMD USB
     - ``microchip/samd``
   * - LPC17xx/40xx
     - LPC USB
     - ``nxp/lpc17_40``
   * - i.MX RT
     - ChipIdea
     - ``chipidea/ci_hs``
   * - MAX3421E
     - 外置 SPI 主机控制器
     - ``analog/max3421``

同一个控制器目录里通常同时有 ``dcd_*.c`` 与 ``hcd_*.c``，只做设备就只编译 ``dcd``。注意 ``src/CMakeLists.txt`` 的 ``tinyusb_sources_get()`` **不包含** 端口驱动，需要自己把对应目录下的 ``.c`` 加进工程；``examples/`` 里的 ``family_support.cmake`` 已经按 ``CFG_TUSB_MCU`` 自动做完这一步，可以照抄。

操作系统抽象层
--------------

``src/osal/`` 提供队列、互斥量、临界区、延时四类原语，由 ``CFG_TUSB_OS`` 选择实现：

.. list-table:: OSAL 实现
   :header-rows: 1
   :widths: 34 24 42

   * - 取值
     - 文件
     - 特点
   * - ``OPT_OS_NONE``
     - ``osal_none.h``
     - 裸机：队列退化成环形缓冲，临界区靠关中断
   * - ``OPT_OS_FREERTOS``
     - ``osal_freertos.h``
     - 最常用，队列/互斥量直接映射到 FreeRTOS 对象
   * - ``OPT_OS_RTTHREAD``
     - ``osal_rtthread.h``
     - RT-Thread 的队列与互斥量
   * - ``OPT_OS_ZEPHYR``
     - ``osal_zephyr.h``
     - 使用 k_msgq / k_mutex
   * - ``OPT_OS_THREADX``
     - ``osal_threadx.h``
     - ThreadX 的 TX_QUEUE / TX_MUTEX
   * - ``OPT_OS_PICO``
     - ``osal_pico.h``
     - Pico SDK，无双核抢占
   * - ``OPT_OS_CUSTOM``
     - 自备
     - 只需实现 ``osal.h`` 里用到的那些宏与函数

裸机下没有真正的队列阻塞，``tud_task_ext()`` 会先查队列是否为空再决定要不要进临界区，避免为了读一个空队列而关中断。这一点决定了裸机主循环必须足够快地轮询——如果应用里有长时间忙等，USB 事件就会积压。

中断接入
--------

多数 BSP 直接把向量表指向 ``tud_int_handler()`` / ``tuh_int_handler()``，它们是 ``dcd_int_handler()`` / ``hcd_int_handler()`` 的别名，额外做了 SystemView 的 ISR 计时。也可以统一走 ``tusb_int_handler(rhport, true)``，由它按端口角色分派。

.. code-block:: c
   :caption: STM32 上的中断向量（设备模式）

   void OTG_FS_IRQHandler(void) {
     tud_int_handler(0);          // 等价于 dcd_int_handler(0)
   }

   // 主机模式下改为：
   // void OTG_FS_IRQHandler(void) { tuh_int_handler(0); }

若使用双角色板卡（同一端口先做设备、再做主机），中断里必须调用 ``tusb_int_handler()``，否则栈不知道该把中断交给哪一侧。角色切换用 ``tusb_deinit()`` 之后重新 ``tusb_init(rhport, 新角色)`` 完成。

构建
----

CMake 工程只需要两步：把 ``src`` 加进包含路径，把核心源文件加进目标。

.. code-block:: cmake
   :caption: CMake 集成

   add_subdirectory(${TINYUSB_PATH}/src ${CMAKE_BINARY_DIR}/tinyusb)
   target_link_libraries(app PRIVATE tinyusb)

   # 或者不建库，直接往已有目标里加源文件：
   # tinyusb_target_add(app)

端口驱动与板级支持仍需自己加入：``add_subdirectory(src/portable/<family>/<controller>)``，或直接把对应 ``.c`` 列进 ``target_sources``。Makefile 工程可以用 ``src/tinyusb.mk``，它按 ``CFG_TUSB_MCU`` 自动挑选端口源文件。

调试
----

``CFG_TUSB_DEBUG`` 是全局日志级别，0 关闭，1~3 递增详细程度；``CFG_TUD_LOG_LEVEL`` 与 ``CFG_TUH_LOG_LEVEL`` 可以单独覆盖某一侧。日志默认走 ``TU_LOG*`` 宏，底层是 ``tu_printf``，重定向到串口或 RTT 即可。

排查枚举问题时的常用顺序：

#. 打开 ``CFG_TUSB_DEBUG=2``，看是否收到 ``BUS_RESET`` 与 ``SETUP``；
#. 若连复位都没有，问题在端口驱动或中断向量，与协议栈无关；
#. 若收到 SETUP 但立即 stall，看栈打印的请求名，多半是描述符与配置不一致；
#. 用 ``tu_print_mem()`` 打印描述符原始字节，与 USB 规范逐字段核对。

常见问题
--------

* **枚举到一半失败**：先检查 ``CFG_TUD_ENDPOINT0_SIZE`` 与设备描述符里的 ``bMaxPacketSize0`` 是否一致；再检查配置描述符的 ``wTotalLength`` 是否与实际字节数相符。
* **主机读不到数据**：确认端点已 ``tuh_edpt_open()``，且接收缓冲按 ``TUH_CTRL_BUFSIZE()`` 或整包大小准备。
* **CDC 发不出数据**：``tud_cdc_n_write()`` 只是写进 FIFO，必须再 ``tud_cdc_n_write_flush()``；或者依赖 ``xfer_cb`` 自动续传，但要保证 FIFO 深度大于一个包长。
* **一插拔就误报挂起**：插拔瞬间 D+/D- 抖动会满足 3ms 空闲条件，栈已经用 ``connected`` 过滤，若仍异常说明端口驱动的连接检测不可靠，考虑启用 VBUS 检测。
* **RTOS 下偶发卡死**：检查 ``tud_task()`` 与 ``tusb_deinit()`` 是否在同一任务上下文调用，以及类驱动里是否在中断上下文中调用了阻塞 API。
