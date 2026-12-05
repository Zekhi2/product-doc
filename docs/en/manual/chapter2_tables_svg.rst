.. _sec-tables:

Vector Diagrams & Complex Table Stress Test
============================================

This chapter verifies: **multi-page register tables with automatic header repetition**, SVG vector diagram lossless conversion to PDF, modern booktabs styling with zebra stripes, and merged-cell grid tables.

SVG Vector Diagram Insertion Test
---------------------------------

.. _fig-arch-diagram:

.. figure:: ../../_static/arch_diagram.svg
   :width: 92%
   :align: center

   System hardware architecture and bus interconnect diagram (SVG vector source automatically converted to PDF vector graphics)

Merged-Cell Pin Mux Table (Grid Table)
---------------------------------------

The following table verifies precise alignment of row-merged cells (``VDDA`` power domain and analog characteristics merged) in both web and PDF output:

.. _tab-pin-mux:

.. table:: Typical Pin Multiplexing & Electrical Characteristics

   +----------+----------+------------------+----------------------------+
   | Pin      | Domain   | Alternate Func   | Electrical Notes           |
   +==========+==========+==================+============================+
   | GPIO0    | VDD_IO   | UART0_TX / PWM0  | 3.3V CMOS, 20 mA max       |
   +----------+----------+------------------+----------------------------+
   | GPIO1    | VDD_IO   | UART0_RX / PWM1  | Pull-up/down configurable  |
   +----------+----------+------------------+----------------------------+
   | GPIO2    | VDDA     | SPI1_MOSI / ADC0 | Shared analog rail         |
   +----------+          +------------------+                            +
   | GPIO3    | (Analog) | SPI1_MISO / ADC1 | 3.0V - 3.6V low-noise      |
   +----------+----------+------------------+----------------------------+

Multi-Page Register Map Stress Test (``longtable``)
----------------------------------------------------

Hardware reference manuals frequently contain register lists spanning multiple pages. By adding ``:class: longtable``, PDF output automatically redraws the table header on each new page:

.. _tab-reg-map:

.. list-table:: Peripheral Controller Register Address Map (Multi-Page Test)
   :class: longtable
   :widths: 22 14 14 12 38
   :header-rows: 1

   * - Register Name
     - Offset
     - Reset Value
     - Access
     - Description
   * - ``SYS_CTRL_REG``
     - ``0x0000``
     - ``0x00000001``
     - R/W
     - System global control register, reset and low-power mode control
   * - ``SYS_CLK_CONF``
     - ``0x0004``
     - ``0x00000010``
     - R/W
     - Main clock source selection and APB divider configuration
   * - ``SYS_PLL_CTRL``
     - ``0x0008``
     - ``0x00000000``
     - R/W
     - PLL multiplier parameters and enable bits
   * - ``SYS_INT_RAW``
     - ``0x000C``
     - ``0x00000000``
     - RO
     - Raw interrupt status register
   * - ``SYS_INT_ST``
     - ``0x0010``
     - ``0x00000000``
     - RO
     - Masked effective interrupt status register
   * - ``SYS_INT_ENA``
     - ``0x0014``
     - ``0x00000000``
     - R/W
     - Interrupt enable control bitmask
   * - ``SYS_INT_CLR``
     - ``0x0018``
     - ``0x00000000``
     - WO
     - Write 1 to clear corresponding interrupt flag
   * - ``UART0_FIFO``
     - ``0x0100``
     - ``0x00000000``
     - R/W
     - UART0 TX/RX data FIFO access port
   * - ``UART0_CLKDIV``
     - ``0x0104``
     - ``0x000002B6``
     - R/W
     - UART0 integer and fractional baud rate dividers
   * - ``UART0_CONF0``
     - ``0x0108``
     - ``0x0000001C``
     - R/W
     - Data bits, parity bits, and stop bits configuration
   * - ``UART0_CONF1``
     - ``0x010C``
     - ``0x00006060``
     - R/W
     - RX/TX FIFO threshold and timeout interrupt settings
   * - ``UART0_STATUS``
     - ``0x0110``
     - ``0x00000000``
     - RO
     - Current TX/RX FIFO byte count and line status
   * - ``SPI1_CMD``
     - ``0x0200``
     - ``0x00000000``
     - R/W
     - SPI1 user transaction start control bits
   * - ``SPI1_ADDR``
     - ``0x0204``
     - ``0x00000000``
     - R/W
     - Transaction address phase 32-bit register
   * - ``SPI1_CTRL``
     - ``0x0208``
     - ``0x00000000``
     - R/W
     - QIO/DIO line width mode and endianness control
   * - ``SPI1_CLOCK``
     - ``0x020C``
     - ``0x00003043``
     - R/W
     - SPI master clock divider and duty cycle configuration
   * - ``SPI1_USER``
     - ``0x0210``
     - ``0x80000040``
     - R/W
     - Instruction, address, dummy, and data phase enables
   * - ``SPI1_DMA_CONF``
     - ``0x0214``
     - ``0x00000000``
     - R/W
     - SPI DMA channel burst length and linked list control
   * - ``I2C0_CTR``
     - ``0x0300``
     - ``0x00000003``
     - R/W
     - I2C master/slave mode switch and bus start control
   * - ``I2C0_SR``
     - ``0x0304``
     - ``0x00000000``
     - RO
     - Bus busy status, arbitration lost, and ACK response bits
   * - ``I2C0_TO``
     - ``0x0308``
     - ``0x00000010``
     - R/W
     - SCL stretch timeout threshold configuration
   * - ``I2C0_SCL_LOW``
     - ``0x030C``
     - ``0x00000190``
     - R/W
     - SCL low-level duration in clock cycles
   * - ``I2C0_SCL_HIGH``
     - ``0x0310``
     - ``0x00000190``
     - R/W
     - SCL high-level duration in clock cycles
   * - ``DMA_CH0_IN_LINK``
     - ``0x0400``
     - ``0x00000000``
     - R/W
     - DMA channel 0 receive descriptor list head address
   * - ``DMA_CH0_OUT_LINK``
     - ``0x0404``
     - ``0x00000000``
     - R/W
     - DMA channel 0 transmit descriptor list head address
   * - ``DMA_CH0_STATUS``
     - ``0x0408``
     - ``0x00000000``
     - RO
     - DMA channel 0 transfer byte count and error flags
   * - ``ADC_CTRL``
     - ``0x0500``
     - ``0x00000000``
     - R/W
     - ADC enable, channel selection, and start conversion
   * - ``ADC_DATA``
     - ``0x0504``
     - ``0x00000000``
     - RO
     - ADC conversion result 12-bit data register
   * - ``PWM_CH0_CFG``
     - ``0x0600``
     - ``0x00000000``
     - R/W
     - PWM timer 0 prescaler and period reload value
   * - ``PWM_CH0_DUTY``
     - ``0x0604``
     - ``0x00000000``
     - R/W
     - PWM channel 0 duty cycle compare register
   * - ``WDT_CONFIG0``
     - ``0x0700``
     - ``0x00000000``
     - R/W
     - Watchdog timeout action (interrupt / system reset)
   * - ``WDT_FEED``
     - ``0x0704``
     - ``0x00000000``
     - WO
     - Watchdog feed trigger register
