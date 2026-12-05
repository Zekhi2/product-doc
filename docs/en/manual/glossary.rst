.. _sec-glossary:

Glossary
========

.. note:: Do not add manual ``.. index::`` entries here.
   The glossary directive automatically generates index entries (wrapped as spxpage),
   and manually adding another (wrapped as hyperpage) will cause makeindex to treat
   them as two different records, resulting in duplicate page numbers like "I2C, 9, 9"
   in the index.

.. glossary::
   :sorted:

   DMA
      Direct Memory Access. Allows high-speed data transfer between peripherals and memory without byte-by-byte CPU intervention.

   I2C
      Inter-Integrated Circuit. Two-wire synchronous half-duplex serial bus, commonly used to connect sensors and low-speed control chips.

   PLL
      Phase-Locked Loop. Used to multiply an external low-frequency crystal oscillator to hundreds of MHz for CPU and high-speed peripherals.

   SPI
      Serial Peripheral Interface. Full-duplex high-speed synchronous serial bus, commonly used to drive external Flash and displays.

   UART
      Universal Asynchronous Receiver-Transmitter. Asynchronous serial communication interface, widely used for debug consoles and sensor data transmission.

   ADC
      Analog-to-Digital Converter. Converts continuous analog signals to discrete digital values for processing by digital systems.

   GPIO
      General-Purpose Input/Output. Configurable pins that can be set as digital inputs or outputs for interfacing with external circuits.

   PWM
      Pulse-Width Modulation. Technique for encoding analog signal levels using digital pulses with variable duty cycles.

   ISR
      Interrupt Service Routine. Special function executed in response to hardware interrupts, typically with minimal latency requirements.

   FIFO
      First-In-First-Out. Queue data structure where the first element added is the first one removed; commonly used in UART and DMA buffers.
