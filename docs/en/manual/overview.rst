:orphan:

Architecture & Verification Overview
====================================

This chapter verifies vector SVG embedding, modern booktabs styling, and long-line wrapping under the English build.

.. figure:: ../../_static/arch_diagram.svg
   :width: 90%
   :align: center

   System Hardware Architecture Overview

.. note::

   When compiling the English edition, the style package automatically detects that CJK mode is inactive and switches headers, footers, and cover labels cleanly into English.

.. list-table:: Quick Interface Summary
   :widths: 25 25 50
   :header-rows: 1

   * - Peripheral
     - Count
     - Highlights
   * - UART
     - 3
     - Hardware flow control, up to 5 Mbps
   * - SPI / QSPI
     - 2
     - DMA scatter-gather, up to 80 MHz
