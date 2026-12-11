.. _sec-overview:

架构与核心对象
==============

FlashDB 是一套面向单片机的超轻量嵌入式数据库：纯 C99 实现，不依赖操作系统，通过 FAL（Flash Abstraction Layer）访问 Flash，也可以退回到 libc/POSIX 文件接口。它在同一套底层机制之上提供两种数据库：KVDB 存键值对，TSDB 存带时间戳的日志。本章先建立整体架构与对象模型的概念，后面各章都建立在这些概念之上。

分层架构
--------

源码分成四层，上层依赖下层，应用只直接接触最上层的公共 API。

.. code-block:: none
   :caption: FlashDB 的分层结构

   应用代码
      |
      v
   flashdb.h            公共 API 声明（唯一入口头文件）
      |
      +-- KVDB 实现       src/fdb_kvdb.c     键值对：查找、写入、GC、恢复
      +-- TSDB 实现       src/fdb_tsdb.c     时序日志：追加、迭代、滚动覆盖
      |
      v
   公共层                src/fdb.c           初始化/反初始化公共逻辑
                         src/fdb_utils.c     CRC32、状态表编码、底层读写分派
                         src/fdb_read_cache.c 可选的扇区读缓存
      |
      v
   存储抽象              _fdb_flash_read / write / erase（见 fdb_low_lvl.h）
      |
      +-- FAL 模式        fal_partition_read/write/erase  操作 Flash 分区
      +-- 文件模式        fopen/fread/fwrite 或 open/read/write  每个扇区一个文件

分层的关键收益是**存储后端可替换**：上层完全不知道数据落在 Flash 分区还是文件系统里，因为所有读写都收敛到 ``_fdb_flash_*`` 三个函数。这层还挂接了可选的读缓存，开启后对上层透明。

两种数据库
----------

KVDB 与 TSDB 共享底层（扇区状态、写粒度、CRC、锁、初始化），但数据组织方式完全不同。

.. list-table:: KVDB 与 TSDB 对比
   :header-rows: 1
   :widths: 20 40 40

   * - 维度
     - KVDB
     - TSDB
   * - 数据模型
     - 键（字符串）到值（任意二进制）的映射
     - 按时间戳排列的日志序列
   * - 典型操作
     - 按名查、改、删；遍历全部键
     - 追加日志；按时间区间或顺序迭代
   * - 更新语义
     - 同名覆盖，旧记录标记删除
     - 只追加，不修改历史记录
   * - 空间回收
     - GC：把有效键搬到新扇区，格式化脏扇区
     - 滚动覆盖（rollover）：写满后从最旧扇区重新开始
   * - 顺序约束
     - 无
     - 时间戳必须严格递增（由 :c:func:`fdb_tsl_append` 检查）
   * - 入口函数
     - :c:func:`fdb_kvdb_init`
     - :c:func:`fdb_tsdb_init`

对象模型
--------

库用「公共基类 + 特性扩展」的方式组织对象。所有数据库对象都以 :c:struct:`fdb_db` 作为第一个成员，通过指针强转实现 C 语言里的继承。

.. c:struct:: fdb_db

   数据库公共基类，保存后端、扇区大小、容量、锁等所有数据库共享的状态。KVDB 与 TSDB 结构体的第一个成员都是它。

   .. c:member:: const char *name

      数据库名称，仅用于日志。

   .. c:member:: fdb_db_type type

      数据库类型，取 ``FDB_DB_TYPE_KV`` 或 ``FDB_DB_TYPE_TS``。

   存储位置（源码中是一个联合体成员 ``storage``）：FAL 模式下是 Flash 分区指针，文件模式下是目录路径字符串，二者互斥。

   .. c:member:: uint32_t sec_size

      扇区大小，必须是块大小的整数倍且为 2 的幂；默认取 Flash 块大小。

   .. c:member:: uint32_t max_size

      数据库总容量，必须是扇区大小的整数倍，且至少包含两个扇区。

   .. c:member:: uint32_t oldest_addr

      最旧扇区的起始地址。遍历、GC、滚动覆盖都从这里开始。

   .. c:member:: bool init_ok

      初始化成功标志。多数接口在入口检查它，未初始化时直接返回错误。

   .. c:member:: bool file_mode

      是否为文件模式，默认 false（即 FAL 模式）。

   .. c:member:: bool not_formatable

      置位后，若检测到数据损坏不允许自动格式化，初始化直接失败。适合「数据丢失宁可报错也不静默重置」的场合。

   .. c:member:: void (*lock)(fdb_db_t db)

      用户提供的加锁回调，包住一次完整操作；不加锁则库本身不保证线程安全。

   .. c:member:: void (*unlock)(fdb_db_t db)

      与 ``lock`` 配对的解锁回调。

:c:struct:`fdb_kvdb` 与 :c:struct:`fdb_tsdb` 在基类之上各加自己的字段：KVDB 增加默认键值表、GC 标志、当前 KV 与扇区信息、以及两级缓存表；TSDB 增加当前扇区信息、最后时间戳、取时间回调、单条日志最大长度与 rollover 开关。这些内部字段由库维护，应用只需把结构体实例交给初始化函数。

.. c:struct:: fdb_blob

   二进制大对象描述。因为 C 语言没有「变长值」类型，库用它统一表示任意长度的数据。

   .. c:member:: void *buf

      数据缓冲区，由调用者提供。

   .. c:member:: size_t size

      缓冲区长度；写入时是数据长度，读取时是缓冲区容量。

   库回填的落盘信息（源码中是匿名结构体成员 ``saved``）：``meta_addr`` 是 KV/TSL 索引地址，``addr`` 是数据地址，``len`` 是实际数据长度。

错误码
------

所有公共接口的返回值类型都是 :c:type:`fdb_err_t` ， ``FDB_NO_ERR`` 是 0，表示成功。

.. list-table:: 错误码含义
   :header-rows: 1
   :widths: 26 74

   * - 错误码
     - 含义与常见原因
   * - ``FDB_NO_ERR``
     - 成功
   * - ``FDB_ERASE_ERR``
     - 扇区擦除失败，通常是 Flash 驱动返回错误
   * - ``FDB_READ_ERR``
     - 读失败或 CRC 校验不通过，可能数据已损坏
   * - ``FDB_WRITE_ERR``
     - 写失败，常见于写粒度不对或超出长度约束（如 TSL 时间戳不递增）
   * - ``FDB_PART_NOT_FOUND``
     - FAL 模式下找不到指定分区名
   * - ``FDB_KV_NAME_ERR``
     - 键名非法（过长、未找到等）
   * - ``FDB_KV_NAME_EXIST``
     - 键已存在
   * - ``FDB_SAVED_FULL``
     - 空间不足，GC 之后仍无法容纳
   * - ``FDB_INIT_FAILED``
     - 初始化失败（未初始化、参数不合法、扇区布局错误等）

版本信息
--------

库版本定义在 ``fdb_def.h``：``FDB_SW_VERSION`` 是字符串（当前 ``"2.2.99"``），``FDB_SW_VERSION_NUM`` 是十六进制数值。初始化成功时库会通过 :c:func:`FDB_INFO` 打印一次版本号，可用于核对线上固件里的库版本。

线程安全与并发
--------------

库内部有两级保护：

- **锁回调**：通过 ``FDB_KVDB_CTRL_SET_LOCK`` / ``FDB_TSDB_CTRL_SET_LOCK`` 注入。库在一次完整读或写的外层调用它，保证该次操作原子；多个任务必须传入同一把锁，否则仍会互相干扰。
- **全局日志开关**：``log_is_show`` 等静态变量只影响日志打印，不影响数据。

.. warning::

   不注入锁时，库**不是线程安全的**。KVDB 的查找会更新缓存、写入会触发 GC，并发访问同一数据库实例可能导致数据错乱。多任务环境务必设置 ``lock`` / ``unlock`` 回调，或保证同一实例只被一个任务访问。

只读遍历（:c:func:`fdb_tsl_iter` 等）也在锁内执行，回调期间锁不会释放，因此回调里不要调用会再次获取同一把锁的接口，避免死锁。
