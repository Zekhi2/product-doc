FatFs 通用 FAT 文件系统源码手册
================================

FatFs 是 ChaN 维护的通用 FAT 文件系统模块，用 ANSI C 写成，不依赖任何操作系统与硬件。它把"文件系统"这一层单独抽出来：向上提供 ``f_open`` / ``f_read`` / ``f_write`` 这类与 libc 风格相近的接口，向下只要求移植者实现五个磁盘读写函数。因此同一份 ``ff.c`` 既能跑在 8 位单片机的 SD 卡上，也能跑在 Linux 的 U 盘镜像上。

本手册面向两类读者：需要在 MCU 工程里正确使用 FatFs 的固件工程师，以及需要阅读或裁剪 ``ff.c`` 的移植者。内容以 FatFs R0.16（``ff.c`` 为 R0.16 w/patch 2）的源码为准，源码中的函数注释与本书章节一一对应。

.. list-table:: 本手册覆盖的内容
   :header-rows: 1
   :widths: 24 30 46

   * - 主题
     - 入口
     - 说明
   * - 架构
     - FATFS / FIL / DIR / FILINFO
     - 三类工作对象与一个信息结构，全部由调用者分配，不占堆
   * - 数据组织
     - BPB / FAT / 目录项
     - 卷的物理布局、簇链、8.3 名与长名、exFAT 的差异
   * - 挂载
     - ``f_mount`` / ``f_mkfs``
     - 分区识别（SFD/MBR/GPT）、BPB 解析、格式化
   * - 文件
     - ``f_open`` 系列
     - 打开模式组合、读写缓存、定位与扩展、同步与关闭
   * - 目录
     - ``f_opendir`` 系列
     - 遍历、通配查找、路径解析、当前目录
   * - 移植
     - ``diskio.c`` / ``ffconf.h``
     - 五个磁盘接口、编译期裁剪、RTOS 互斥与内存钩子

.. note::

   **阅读约定**：文中 ``f_xxx()`` 表示公共 API，``dir_xxx()`` / ``get_fat()`` 这类小写名字是 ``ff.c`` 内部的 static 函数，不能直接调用，但理解它们是读懂行为边界的前提。示例默认已包含 ``#include "ff.h"``，并且已经挂载好卷 ``fs``。所有 FAT 相关的多字节字段都是小端。

全书顺序是：先看「架构与工作对象」建立整体印象，再看「卷的数据组织」理解磁盘上到底存了什么，然后按「挂载」「文件」「目录」三章逐个过 API，最后是「配置与移植」和两张附录。

.. toctree::
   :maxdepth: 2

   overview
   structure
   mount
   file
   dir
   config
   appendix_api
   appendix_glossary
