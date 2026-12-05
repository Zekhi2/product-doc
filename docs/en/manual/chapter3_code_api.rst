.. _sec-code-api:

C API Reference & Code Block Stress Test
=========================================

This chapter verifies: Sphinx native C domain API documentation style (previewing the final visual output for future Doxygen/Breathe integration), and line-wrapping robustness for ultra-long code lines and file paths in PDF output.

Peripheral Driver API Example
-----------------------------

.. index::
   single: API; drv_uart_init
   single: UART

.. c:macro:: DRV_UART_MAX_BAUDRATE_HZ

   Maximum supported UART baud rate macro definition, default is ``5000000`` (5 Mbps).

.. c:struct:: drv_uart_config_t

   UART controller initialization parameter structure.

   .. c:member:: uint32_t baudrate

      Target communication baud rate (unit: bps), must not exceed :c:macro:`DRV_UART_MAX_BAUDRATE_HZ`.

   .. c:member:: uint8_t data_bits

      Data bit length, valid options are ``5`` / ``6`` / ``7`` / ``8``.

   .. c:member:: bool enable_dma

      Whether to enable :term:`DMA` zero-copy transfer mode.

.. c:function:: int drv_uart_init(uint8_t port_num, const drv_uart_config_t *config)

   Initialize the specified UART controller and allocate underlying TX/RX buffers.

   :param port_num: UART port number (0 ~ 2).
   :param config: Read-only pointer to :c:struct:`drv_uart_config_t` configuration structure.
   :return: Returns ``0`` on success; negative error code for invalid parameters or hardware busy.

Ultra-Long Code Line Wrapping Stress Test
-----------------------------------------

The following code deliberately constructs extremely long C macro names, nested paths, and command lines to verify that ``verbatimforcewraps=true`` gracefully wraps them without overflowing the PDF right margin:

.. _code-init-sample:

.. code-block:: c
   :caption: UART initialization and ultra-long identifier wrapping stress test (board_uart_demo.c)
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
       /* Deliberately construct ultra-long path string for PDF line-wrapping stress test */
       const char *firmware_manifest_path = "/opt/embedded/sdk/releases/v1.0.0/targets/generic_mcu_rev2/drivers/peripheral/uart/config/default_dma_channel_mapping_table.json";
       (void)firmware_manifest_path;
       return drv_uart_init(0, &cfg);
   }

Command Line Build Example
--------------------------

.. code-block:: bash

   # Strict mode: one-command output of bilingual industrial-grade PDF
   python build.py pdf --all --strict
