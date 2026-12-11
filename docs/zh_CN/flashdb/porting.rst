.. _sec-porting:

移植与配置
==========

FlashDB 的移植工作集中在一份配置文件 ``fdb_cfg.h`` 和底层存储对接上。本章说明配置项含义、两种存储模式的接入方式、锁与读缓存的取舍，以及源码中文注释对编译器编码的要求。

配置文件
--------

仓库提供模板 ``inc/fdb_cfg_template.h``。使用前把它复制为 ``fdb_cfg.h``，放到编译器能找到的包含路径里，再按目标平台修改。所有头文件都 ``#include <fdb_cfg.h>``，缺少它无法编译。

.. list-table:: 常用配置项
   :header-rows: 1
   :widths: 32 68

   * - 宏
     - 作用与取值
   * - ``FDB_USING_KVDB``
     - 启用 KVDB 特性；不定义则该引擎的代码不参与编译。
   * - ``FDB_USING_TSDB``
     - 启用 TSDB 特性。
   * - ``FDB_KV_AUTO_UPDATE``
     - 版本号变化时自动补写新增的默认键（配合 :c:member:`fdb_kvdb.ver_num`）。
   * - ``FDB_USING_FAL_MODE``
     - 使用 FAL 抽象层访问 Flash；与文件模式互斥，二选一。
   * - ``FDB_WRITE_GRAN``
     - 写粒度（bit）：1/8/32/64/128/256，必须按芯片填写，见下节。
   * - ``FDB_USING_FILE_LIBC_MODE``
     - 用 ``fopen/fread/fwrite/fclose`` 的文件模式。
   * - ``FDB_USING_FILE_POSIX_MODE``
     - 用 ``open/read/write/close`` 的文件模式。
   * - ``FDB_BIG_ENDIAN``
     - 大端平台定义它；默认按小端解析 Flash 数据。
   * - ``FDB_DEBUG_ENABLE``
     - 打开调试日志（``FDB_DEBUG``）。
   * - ``FDB_PRINT(...)``
     - 重定义日志输出函数，默认是 ``printf``。
   * - ``FDB_TSDB_FIXED_BLOB_SIZE``
     - 固定长度日志模式，值为字节数；所有 TSL 长度必须一致。
   * - ``FDB_USING_TIMESTAMP_64BIT``
     - 时间戳改为 64 位（:c:type:`fdb_time_t` 由 int32_t 变 int64_t）。

写粒度
------

:c:macro:`FDB_WRITE_GRAN` 是移植时最容易填错、后果最严重的一项。它表示 Flash **一次最小编程操作能写的 bit 数**，且要求该单元在擦除前不可重复写。

.. list-table:: 常见芯片的写粒度
   :header-rows: 1
   :widths: 40 60

   * - 平台
     - 建议值
   * - 外挂 NOR Flash（如 W25Q）
     - 1
   * - STM32F2 / F4 片内 Flash
     - 8
   * - STM32F1 片内 Flash
     - 32
   * - STM32F7 片内 Flash
     - 64
   * - STM32H5 片内 Flash
     - 128
   * - STM32H7 片内 Flash
     - 256

填错会直接破坏数据：填得过大，状态表编码与实际写入单元不匹配；填得过小，会违反芯片「不可重复写」的约束。库在 ``fdb_kvdb.c`` 里有编译期检查，只接受上表六个值。所有长度经 :c:macro:`FDB_WG_ALIGN` 对齐到该粒度。

FAL 模式
--------

FAL（Flash Abstraction Layer）是 RT-Thread 生态常用的 Flash 抽象层。接入步骤：

1. 在工程中准备 FAL 分区表，声明 KVDB 与 TSDB 各占一个分区。
2. 定义 ``FDB_USING_FAL_MODE`` 与正确的 :c:macro:`FDB_WRITE_GRAN`。
3. 调用 :c:func:`fdb_kvdb_init` / :c:func:`fdb_tsdb_init` 时，``path`` 传分区名。

初始化时库会调 ``fal_init()``、按分区名查找分区、并把扇区大小按 Flash 块大小对齐（用户设置的 ``sec_size`` 必须是块大小的整数倍，否则返回 ``FDB_INIT_FAILED``）。数据库容量取分区长度。

文件模式
--------

没有 FAL 时可用文件模式，每个扇区对应一个文件，文件名形如 ``db_name.fdb.0``、``db_name.fdb.1``。两种后端二选一：

- ``FDB_USING_FILE_LIBC_MODE``：适合带标准 C 库的平台（如 Linux）。
- ``FDB_USING_FILE_POSIX_MODE``：适合 POSIX 系统。

文件模式下库会用 :c:func:`fdb_kvdb_control` 的 ``SET_SEC_SIZE`` 与 ``SET_MAX_SIZE`` 命令（初始化前）确定扇区大小与总容量，因为文件没有「块大小」概念，这两个值必须显式给出。擦除操作以 0xFF 覆写整个扇区文件来模拟。

锁函数
------

库本身不提供锁，只通过回调调用。多任务环境应通过控制命令注入：

.. code-block:: c
   :caption: 注入互斥锁（以 RT-Thread 为例）

   static rt_mutex_t db_lock = RT_NULL;

   static void lock_cb(fdb_db_t db)   { rt_mutex_take(db_lock, RT_WAITING_FOREVER); }
   static void unlock_cb(fdb_db_t db) { rt_mutex_release(db_lock); }

   fdb_kvdb_control(&kvdb, FDB_KVDB_CTRL_SET_LOCK,   (void *)lock_cb);
   fdb_kvdb_control(&kvdb, FDB_KVDB_CTRL_SET_UNLOCK, (void *)unlock_cb);

锁的粒度是一次完整的读或写操作；回调在锁内执行，不要在回调里再次获取同一把锁。

读缓存
------

读缓存（``FDB_USING_READ_CACHE``）用一次性内存换取更快的扇区扫描，适合扇区大、擦除态占比高的场景。相关配置：

- ``FDB_USING_READ_CACHE``：设为 1 开启；默认 0。它是一个「有值」的宏，便于构建系统用 ``-D`` 覆盖。
- ``FDB_READ_CACHE_WINDOW``：一次性拷入内存的字节数。默认 0 表示整个扇区；仅在需要限制单次分配时调小。不小于扇区大小的值无意义。
- ``FDB_READ_CACHE_MALLOC`` / ``FDB_READ_CACHE_FREE``：分配/释放函数，默认 ``malloc`` / ``free``，可替换为平台内存池。

缓存只在初始化与迭代两个阶段分配，阶段结束即归还；运行期单次读写不持有扇区大小的缓冲。分配失败会打印警告并退回直读。详见「存储布局与掉电安全」一章的读缓存小节。

编码注意事项
------------

本仓库源码中的中文注释为 UTF-8 无 BOM、LF 行尾。原有英文注释与所有代码均未改动。

- **GCC / Clang**：默认按 UTF-8 读取源文件，无需额外参数。
- **MSVC**：简体中文 Windows 下编译器可能按 GBK 解释源文件，对中文注释报 ``C4819`` 警告（只影响注释、不影响语义）。加 ``/utf-8`` 可消除：

.. code-block:: bat
   :caption: 让 MSVC 按 UTF-8 读取源码

   cl /utf-8 /O2 /c fdb_kvdb.c

使用 CMake 时可统一给 MSVC 目标加 ``/utf-8``：

.. code-block:: cmake
   :caption: CMake 中为 MSVC 打开 UTF-8 源码解析

   if(MSVC)
       add_compile_options(/utf-8)
   endif()

.. note::

   ``C99`` 是库的硬约束：不要引入 C++ 特性、C11 原子或编译器内建函数。库也不在堆上分配内存（唯一例外是可选的读缓存，且可通过 ``FDB_READ_CACHE_MALLOC`` 替换）。

本书结构
--------

本书遵循本仓库的多书多语言约定，源码位于 ``docs/zh_CN/flashdb/``，用仓库根目录的 ``build.py`` 构建。

.. code-block:: bash
   :caption: 构建本书的 PDF 与网页

   # 只编中文的 flashdb 书（PDF 走 XeLaTeX）
   python build.py pdf -l zh_CN -b flashdb

   # 发布前用严格模式：任何 Sphinx 警告视为错误
   python build.py pdf -l zh_CN -b flashdb --strict

   # 网页版（Furo 主题），便于快速预览
   python build.py html -l zh_CN -b flashdb

产物位置为 ``docs/_build/zh_CN/flashdb/pdf/flashdb_zh.pdf``，LaTeX 中间文件集中在同目录的 ``_aux/`` 下。PDF 需要 XeLaTeX 与 ``latexmk``，以及 ``preamble.tex`` 引用的 ``fncychap``、``titlesec``、Fandol 中文字体等宏包，安装方式见仓库 README。
