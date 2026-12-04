.. _sec-code-api:

C 语言 API 参考与代码块压测
===========================

本章重点验证：Sphinx 原生 C 域 API 排版风格（提前模拟未来对接 Doxygen/Breathe 的最终视觉效果），以及超长单行代码与长路径在 PDF 中的强制折行防爆版能力。

外设驱动 API 描述示例
---------------------

.. index::
   single: API; drv_uart_init
   single: UART

.. c:macro:: DRV_UART_MAX_BAUDRATE_HZ

   支持的最大串口波特率宏定义，默认为 ``5000000`` (5 Mbps)。

.. c:struct:: drv_uart_config_t

   串口控制器初始化参数结构体。

   .. c:member:: uint32_t baudrate

      目标通信波特率（单位：bps），不得超过 :c:macro:`DRV_UART_MAX_BAUDRATE_HZ`。

   .. c:member:: uint8_t data_bits

      数据位长度，可选 ``5`` / ``6`` / ``7`` / ``8``。

   .. c:member:: bool enable_dma

      是否启用 :term:`DMA` 零拷贝传输模式。

.. c:function:: int drv_uart_init(uint8_t port_num, const drv_uart_config_t *config)

   初始化指定编号的串口控制器并分配底层收发缓冲。

   :param port_num: 串口通道号（0 ~ 2）。
   :param config: 指向 :c:struct:`drv_uart_config_t` 配置结构体的只读指针。
   :return: 成功返回 ``0``；参数非法或硬件忙时返回负错误码。

超长代码行防爆版压测
--------------------

下面这段代码故意构造了极长的 C 宏名、嵌套路径和编译命令行，用来验证 ``verbatimforcewraps=true`` 是否能将它们优雅折行而不冲出 PDF 右边界：

.. _code-init-sample:

.. code-block:: c
   :caption: 串口初始化与超长标识符折行压测示例 (board_uart_demo.c)
   :linenos:

   #include <stdint.h>
   #include <stdbool.h>

   #define SYSTEM_PERIPHERAL_HIGH_SPEED_DMA_UART_CONTROLLER_DEFAULT_TIMEOUT_MILLISECONDS_VALUE (5000U)

   int board_initialize_communication_subsystem(void) {
       const drv_uart_config_t cfg = {
           .baudrate = 115200,
           .data_bits = 8,
           .enable_dma = true,
       };
       /* 故意构造超长路径字符串压测 PDF 强制折行效果 */
       const char *firmware_manifest_path = "/opt/embedded/sdk/releases/v1.0.0/targets/generic_mcu_rev2/drivers/peripheral/uart/config/default_dma_channel_mapping_table.json";
       (void)firmware_manifest_path;
       return drv_uart_init(0, &cfg);
   }

命令行构建示例
--------------

.. code-block:: bash

   # 严格模式一键输出中英文双语工业级 PDF
   python build.py pdf --all --strict