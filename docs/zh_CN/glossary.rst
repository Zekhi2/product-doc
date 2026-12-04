.. _sec-glossary:

专业术语表
==========

.. 注意：不要在这里另加 ``.. index::`` 手工索引条目。
   glossary 指令会为每个术语自动生成索引项（封装为 spxpagem），
   手工再加一条（封装为 hyperpage）会让 makeindex 认为是两条不同记录，
   索引页就会出现 "I2C, 9, 9" 这种同页重复页码。

.. glossary::
   :sorted:

   DMA
      Direct Memory Access（直接内存访问）。允许外设与内存之间直接高速搬运数据而无需 CPU 逐字节干预。

   I2C
      Inter-Integrated Circuit。两线制同步半双工串行总线，常用于连接传感器与低速控制芯片。

   PLL
      Phase-Locked Loop（锁相环）。用于将外部低频晶振倍频至数百 MHz 供 CPU 和高速外设使用。

   SPI
      Serial Peripheral Interface。全双工高速同步串行总线，常用于驱动外部 Flash 与显示屏。